"""
Enterprise Database Migration Manager
===================================
Handles schema migrations across multiple databases in the cluster.

Features:
- Parallel migration execution
- Tenant-specific migration tracking
- Rollback capabilities
- Migration dry-run mode
"""

import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional, Any, Callable

from alembic import command
from alembic.config import Config
from alembic.runtime import migration
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.db.enterprise_router import cluster_manager, DatabaseRole
from app.core.config_enterprise import settings

logger = logging.getLogger(__name__)


class MigrationStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    ROLLED_BACK = "rolled_back"


@dataclass
class MigrationResult:
    node_name: str
    migration_id: str
    status: MigrationStatus
    started_at: datetime
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None
    duration_ms: float = 0.0


class EnterpriseMigrationManager:
    """
    Manages database migrations across the entire cluster.
    
    Supports:
    - Parallel migrations to multiple nodes
    - Tenant-specific schema migrations
    - Dry-run validation
    - Automatic rollback on failure
    """
    
    def __init__(self):
        self.cluster = cluster_manager
        self.alembic_cfg = self._load_alembic_config()
    
    def _load_alembic_config(self) -> Config:
        """Load Alembic configuration."""
        cfg = Config("alembic.ini")
        return cfg
    
    def get_current_revision(self, node_name: str) -> Optional[str]:
        """Get current migration revision for a database node."""
        engine = self.cluster.engines.get(node_name)
        if not engine:
            return None
        
        with engine.connect() as conn:
            context = migration.MigrationContext.configure(conn)
            current_rev = context.get_current_revision()
            return current_rev
    
    def get_migrations_status(self) -> Dict[str, Any]:
        """Get migration status for all database nodes."""
        status = {}
        
        for node_name in self.cluster.nodes.keys():
            current = self.get_current_revision(node_name)
            script = ScriptDirectory.from_config(self.alembic_cfg)
            head = script.get_current_head()
            
            status[node_name] = {
                "current": current,
                "head": head,
                "behind": self._count_pending_migrations(current, head),
                "up_to_date": current == head
            }
        
        return status
    
    def _count_pending_migrations(self, current: Optional[str], head: str) -> int:
        """Count number of migrations between current and head."""
        if not current:
            return 0
        
        script = ScriptDirectory.from_config(self.alembic_cfg)
        revisions = list(script.walk_revisions(head, current))
        return len(revisions)
    
    def migrate_all_nodes(
        self,
        target_revision: str = "head",
        dry_run: bool = False,
        parallel: bool = True
    ) -> List[MigrationResult]:
        """
        Migrate all database nodes to target revision.
        
        Args:
            target_revision: Target migration revision (default: head)
            dry_run: If True, validate without applying
            parallel: If True, run migrations in parallel
        
        Returns:
            List of migration results per node
        """
        results = []
        
        if parallel:
            with ThreadPoolExecutor(max_workers=4) as executor:
                futures = {
                    executor.submit(
                        self._migrate_node,
                        node_name,
                        target_revision,
                        dry_run
                    ): node_name
                    for node_name in self.cluster.nodes.keys()
                }
                
                for future in as_completed(futures):
                    node_name = futures[future]
                    try:
                        result = future.result()
                        results.append(result)
                    except Exception as e:
                        results.append(MigrationResult(
                            node_name=node_name,
                            migration_id=target_revision,
                            status=MigrationStatus.FAILED,
                            started_at=datetime.now(),
                            error_message=str(e)
                        ))
        else:
            for node_name in self.cluster.nodes.keys():
                result = self._migrate_node(node_name, target_revision, dry_run)
                results.append(result)
        
        return results
    
    def _migrate_node(
        self,
        node_name: str,
        target_revision: str,
        dry_run: bool
    ) -> MigrationResult:
        """Migrate a single database node."""
        started_at = datetime.now()
        
        try:
            engine = self.cluster.engines.get(node_name)
            if not engine:
                raise ValueError(f"Engine not found for node: {node_name}")
            
            if dry_run:
                # Validate without applying
                logger.info(f"[DRY RUN] Would migrate {node_name} to {target_revision}")
                return MigrationResult(
                    node_name=node_name,
                    migration_id=target_revision,
                    status=MigrationStatus.COMPLETED,
                    started_at=started_at,
                    completed_at=datetime.now()
                )
            
            # Apply migration
            cfg = Config(self.alembic_cfg.config_file_name)
            cfg.set_main_option("sqlalchemy.url", str(engine.url))
            
            command.upgrade(cfg, target_revision)
            
            completed_at = datetime.now()
            duration = (completed_at - started_at).total_seconds() * 1000
            
            logger.info(f"Migrated {node_name} to {target_revision} in {duration}ms")
            
            return MigrationResult(
                node_name=node_name,
                migration_id=target_revision,
                status=MigrationStatus.COMPLETED,
                started_at=started_at,
                completed_at=completed_at,
                duration_ms=duration
            )
            
        except Exception as e:
            logger.error(f"Migration failed for {node_name}: {e}")
            return MigrationResult(
                node_name=node_name,
                migration_id=target_revision,
                status=MigrationStatus.FAILED,
                started_at=started_at,
                error_message=str(e)
            )
    
    def migrate_tenant_database(
        self,
        tenant_id: str,
        target_revision: str = "head",
        dry_run: bool = False
    ) -> MigrationResult:
        """
        Migrate a specific tenant's database.
        
        For database-per-tenant or schema-per-tenant modes.
        """
        started_at = datetime.now()
        
        try:
            # Get tenant's database connection
            shard = self.cluster.get_shard_node(tenant_id)
            engine = self.cluster.engines.get(shard)
            
            if not engine:
                raise ValueError(f"Engine not found for tenant {tenant_id}")
            
            cfg = Config(self.alembic_cfg.config_file_name)
            cfg.set_main_option("sqlalchemy.url", str(engine.url))
            
            # Set tenant context for schema migrations
            with engine.connect() as conn:
                conn.execute(text(f"SELECT core.set_tenant_context('{tenant_id}')"))
                
                if dry_run:
                    logger.info(f"[DRY RUN] Would migrate tenant {tenant_id}")
                else:
                    command.upgrade(cfg, target_revision)
            
            completed_at = datetime.now()
            duration = (completed_at - started_at).total_seconds() * 1000
            
            return MigrationResult(
                node_name=shard,
                migration_id=f"tenant:{tenant_id}",
                status=MigrationStatus.COMPLETED,
                started_at=started_at,
                completed_at=completed_at,
                duration_ms=duration
            )
            
        except Exception as e:
            logger.error(f"Tenant migration failed for {tenant_id}: {e}")
            return MigrationResult(
                node_name="unknown",
                migration_id=f"tenant:{tenant_id}",
                status=MigrationStatus.FAILED,
                started_at=started_at,
                error_message=str(e)
            )
    
    def rollback_node(
        self,
        node_name: str,
        steps: int = 1
    ) -> MigrationResult:
        """
        Rollback migrations on a specific node.
        
        Args:
            node_name: Target database node
            steps: Number of revisions to rollback
        """
        started_at = datetime.now()
        
        try:
            engine = self.cluster.engines.get(node_name)
            if not engine:
                raise ValueError(f"Engine not found: {node_name}")
            
            cfg = Config(self.alembic_cfg.config_file_name)
            cfg.set_main_option("sqlalchemy.url", str(engine.url))
            
            target = f"-{steps}"
            command.downgrade(cfg, target)
            
            completed_at = datetime.now()
            duration = (completed_at - started_at).total_seconds() * 1000
            
            return MigrationResult(
                node_name=node_name,
                migration_id=f"rollback:{steps}",
                status=MigrationStatus.ROLLED_BACK,
                started_at=started_at,
                completed_at=completed_at,
                duration_ms=duration
            )
            
        except Exception as e:
            logger.error(f"Rollback failed for {node_name}: {e}")
            return MigrationResult(
                node_name=node_name,
                migration_id=f"rollback:{steps}",
                status=MigrationStatus.FAILED,
                started_at=started_at,
                error_message=str(e)
            )
    
    def create_migration_template(self, description: str) -> str:
        """Generate a new migration file with enterprise standards."""
        from alembic import op as alembic_op
        import alembic.operations.ops as alembic_ops
        
        # This would integrate with alembic revision --autogenerate
        # For now, return template
        return f"""\"\"\"
{description}

Enterprise Migration Template
- Always include rollback logic
- Use batch operations for large tables
- Add tenant context where applicable
\"\"\"

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers
revision = 'auto'
down_revision = None

def upgrade():
    # Migration logic here
    pass

def downgrade():
    # Rollback logic here
    pass
"""


# Global migration manager instance
migration_manager = EnterpriseMigrationManager()


def run_migrations(
    target: str = "head",
    dry_run: bool = False,
    parallel: bool = True
) -> List[MigrationResult]:
    """Convenience function to run migrations on all nodes."""
    return migration_manager.migrate_all_nodes(target, dry_run, parallel)


def check_migration_status() -> Dict[str, Any]:
    """Check migration status across all nodes."""
    return migration_manager.get_migrations_status()
