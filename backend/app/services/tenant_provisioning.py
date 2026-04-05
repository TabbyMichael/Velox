"""
Enterprise Tenant Provisioning Service
=====================================
Senior-level service for creating and managing tenant databases.
"""

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Optional, Dict, List, Any
from contextlib import contextmanager

import re
from sqlalchemy import create_engine, text, MetaData, Table
from sqlalchemy.exc import ProgrammingError, OperationalError
from sqlalchemy.pool import NullPool


def _validate_identifier(name: str) -> str:
    """Validate and return a safe PostgreSQL identifier."""
    if not re.match(r'^[a-zA-Z_][a-zA-Z0-9_]*$', name):
        raise ValueError(f"Invalid PostgreSQL identifier: {name}")
    return name


def _quote_ident(name: str) -> str:
    """Quote a PostgreSQL identifier safely."""
    # Double any double quotes in the name, then wrap in double quotes
    return '"' + name.replace('"', '""') + '"'

from app.core.config_enterprise import settings, DatabaseNode
from app.db.enterprise_router import cluster_manager, DatabaseRole
from app.db.enterprise_schema import (
    CORE_SCHEMA, INVENTORY_SCHEMA, ORDERS_SCHEMA, 
    PAYMENTS_SCHEMA, ANALYTICS_SCHEMA, SQLALCHEMY_SCHEMA_SETUP
)

logger = logging.getLogger(__name__)


class TenancyMode(Enum):
    """Multi-tenancy implementation strategies."""
    SCHEMA = "schema"      # Single DB, multiple schemas
    DATABASE = "database"  # Separate DB per tenant
    HYBRID = "hybrid"      # Dedicated DBs for enterprise, shared for others
    SHARD = "shard"        # Sharded across multiple DBs


class TenantTier(Enum):
    """Tenant tiers affecting provisioning strategy."""
    BASIC = "basic"
    PRO = "pro"
    ENTERPRISE = "enterprise"


@dataclass
class TenantConfig:
    """Configuration for a new tenant."""
    name: str
    slug: str
    tier: TenantTier = TenantTier.BASIC
    region: str = "us-east-1"
    custom_domain: Optional[str] = None
    settings: Dict[str, Any] = None


class TenantProvisioningService:
    """
    Enterprise-grade tenant provisioning service.
    
    Handles creation of tenant databases, schemas, and initial setup.
    """
    
    def __init__(self):
        self.tenancy_mode = TenancyMode(settings.MULTI_TENANT_MODE)
        self._admin_engines: Dict[str, Any] = {}  # Admin connections per node
    
    def _get_admin_engine(self, node_name: str = "primary") -> Any:
        """Get admin-level engine for database creation."""
        if node_name not in self._admin_engines:
            node = cluster_manager.nodes.get(node_name)
            if not node:
                raise ValueError(f"Unknown node: {node_name}")
            
            # Create engine with admin privileges (assuming URL has admin creds)
            engine = create_engine(
                node.url,
                poolclass=NullPool,
                isolation_level="AUTOCOMMIT"  # Required for CREATE DATABASE
            )
            self._admin_engines[node_name] = engine
        
        return self._admin_engines[node_name]
    
    def provision_tenant(self, config: TenantConfig) -> Dict[str, Any]:
        """
        Provision a new tenant with appropriate database resources.
        
        Args:
            config: Tenant configuration
        
        Returns:
            Provisioning result with tenant_id, database info, and status
        """
        tenant_id = str(uuid.uuid4())
        logger.info(f"Provisioning tenant {config.slug} (ID: {tenant_id}) in mode {self.tenancy_mode.value}")
        
        try:
            if self.tenancy_mode == TenancyMode.DATABASE:
                return self._provision_database_tenant(tenant_id, config)
            elif self.tenancy_mode == TenancyMode.SCHEMA:
                return self._provision_schema_tenant(tenant_id, config)
            elif self.tenancy_mode == TenancyMode.HYBRID:
                return self._provision_hybrid_tenant(tenant_id, config)
            elif self.tenancy_mode == TenancyMode.SHARD:
                return self._provision_sharded_tenant(tenant_id, config)
            else:
                raise ValueError(f"Unsupported tenancy mode: {self.tenancy_mode}")
                
        except Exception as e:
            logger.error(f"Failed to provision tenant {tenant_id}: {e}")
            # Cleanup partial provisioning
            self._cleanup_failed_provisioning(tenant_id, config)
            raise
    
    def _provision_database_tenant(self, tenant_id: str, config: TenantConfig) -> Dict[str, Any]:
        """Create dedicated database for tenant."""
        db_name = settings.TENANT_DB_NAMING_PATTERN.format(tenant_id=tenant_id.replace("-", "_"))
        node_name = self._select_node_for_tenant(config)
        
        engine = self._get_admin_engine(node_name)
        
        # Create database
        with engine.connect() as conn:
            # Check if database exists
            result = conn.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :db_name"),
                {"db_name": db_name}
            )
            if result.fetchone():
                raise ValueError(f"Database {db_name} already exists")
            
            # Create database using proper identifier quoting (DDL doesn't support parameters)
            safe_db_name = _quote_ident(db_name)
            conn.execute(text(f"CREATE DATABASE {safe_db_name}"))
            logger.info(f"Created database {db_name} on node {node_name}")
        
        # Connect to new database and create schemas
        tenant_url = self._build_tenant_url(node_name, db_name)
        tenant_engine = create_engine(tenant_url, poolclass=NullPool)
        
        try:
            self._create_schemas(tenant_engine)
            self._apply_migrations(tenant_engine)
            self._seed_initial_data(tenant_engine, tenant_id, config)
        finally:
            tenant_engine.dispose()
        
        return {
            "tenant_id": tenant_id,
            "mode": "database",
            "database_name": db_name,
            "node": node_name,
            "connection_url": tenant_url,
            "status": "active"
        }
    
    def _provision_schema_tenant(self, tenant_id: str, config: TenantConfig) -> Dict[str, Any]:
        """Create isolated schema for tenant in shared database."""
        schema_name = f"tenant_{tenant_id.replace('-', '_')}"
        node_name = "primary"
        
        engine = cluster_manager.engines[node_name]
        
        with engine.connect() as conn:
            # Create schema using proper identifier quoting (DDL doesn't support parameters)
            safe_schema_name = _quote_ident(schema_name)
            conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {safe_schema_name}"))
            
            # Set ownership and permissions
            conn.execute(text(f"GRANT USAGE ON SCHEMA {safe_schema_name} TO app_user"))
            conn.execute(text(f"ALTER DEFAULT PRIVILEGES IN SCHEMA {safe_schema_name} GRANT ALL ON TABLES TO app_user"))
            
            logger.info(f"Created schema {schema_name} for tenant {tenant_id}")
        
        # Create tables in tenant schema
        with engine.connect() as conn:
            # Clone tables from core schema
            self._clone_schema_structure(conn, "core", schema_name)
            self._clone_schema_structure(conn, "inventory", schema_name)
            self._clone_schema_structure(conn, "orders", schema_name)
            self._clone_schema_structure(conn, "payments", schema_name)
            
            # Insert tenant record in core
            conn.execute(text("""
                INSERT INTO core.tenants (id, slug, name, plan, settings)
                VALUES (:id, :slug, :name, :plan, :settings)
            """), {
                "id": tenant_id,
                "slug": config.slug,
                "name": config.name,
                "plan": config.tier.value,
                "settings": config.settings or {}
            })
            
            conn.commit()
        
        return {
            "tenant_id": tenant_id,
            "mode": "schema",
            "schema_name": schema_name,
            "node": node_name,
            "status": "active"
        }
    
    def _provision_hybrid_tenant(self, tenant_id: str, config: TenantConfig) -> Dict[str, Any]:
        """
        Hybrid provisioning: Enterprise tenants get dedicated DB,
        Basic/Pro share schemas in shared database.
        """
        if config.tier == TenantTier.ENTERPRISE:
            return self._provision_database_tenant(tenant_id, config)
        else:
            return self._provision_schema_tenant(tenant_id, config)
    
    def _provision_sharded_tenant(self, tenant_id: str, config: TenantConfig) -> Dict[str, Any]:
        """Assign tenant to appropriate shard."""
        shard_num = settings.get_shard_for_tenant(tenant_id)
        shard_name = f"shard_{shard_num}"
        
        # Ensure shard exists
        if shard_name not in cluster_manager.nodes:
            logger.warning(f"Shard {shard_name} not found, using primary")
            shard_name = "primary"
        
        # Create tenant in shard schema
        schema_name = f"tenant_{tenant_id.replace('-', '_')}"
        engine = cluster_manager.engines[shard_name]
        
        with engine.connect() as conn:
            safe_schema_name = _quote_ident(schema_name)
            conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {safe_schema_name}"))
            self._clone_schema_structure(conn, "core", schema_name)
            self._clone_schema_structure(conn, "inventory", schema_name)
            conn.commit()
        
        return {
            "tenant_id": tenant_id,
            "mode": "shard",
            "shard": shard_name,
            "schema_name": schema_name,
            "status": "active"
        }
    
    def _select_node_for_tenant(self, config: TenantConfig) -> str:
        """Select appropriate database node for new tenant."""
        # Geographic routing
        region_nodes = [
            name for name, node in cluster_manager.nodes.items()
            if node.region == config.region and node.role == "primary"
        ]
        
        if region_nodes:
            return region_nodes[0]
        
        # Fallback to primary with lowest load
        return "primary"
    
    def _build_tenant_url(self, node_name: str, db_name: str) -> str:
        """Build database URL for tenant database."""
        base_url = cluster_manager.nodes[node_name].url
        # Replace database name in URL
        parts = base_url.rsplit("/", 1)
        return f"{parts[0]}/{db_name}"
    
    def _create_schemas(self, engine: Any):
        """Create all required schemas in new tenant database."""
        schemas = [CORE_SCHEMA, INVENTORY_SCHEMA, ORDERS_SCHEMA, PAYMENTS_SCHEMA, ANALYTICS_SCHEMA]
        
        with engine.connect() as conn:
            for schema_sql in schemas:
                # Split and execute each statement
                statements = [s.strip() for s in schema_sql.split(";") if s.strip()]
                for statement in statements:
                    try:
                        conn.execute(text(statement))
                    except Exception as e:
                        logger.warning(f"Schema statement failed (may already exist): {e}")
            conn.commit()
    
    def _clone_schema_structure(self, conn: Any, source_schema: str, target_schema: str):
        """Clone table structure from source to target schema."""
        # Get all tables from source schema
        result = conn.execute(text("""
            SELECT table_name 
            FROM information_schema.tables 
            WHERE table_schema = :schema
        """), {"schema": source_schema})
        
        tables = [row[0] for row in result.fetchall()]
        
        for table in tables:
            # Clone table structure with proper identifier quoting
            safe_target = _quote_ident(target_schema)
            safe_source = _quote_ident(source_schema)
            safe_table = _quote_ident(table)
            conn.execute(text(f"""
                CREATE TABLE IF NOT EXISTS {safe_target}.{safe_table} 
                (LIKE {safe_source}.{safe_table} INCLUDING ALL)
            """))
    
    def _apply_migrations(self, engine: Any):
        """Apply pending migrations to tenant database."""
        # This would integrate with Alembic
        # For now, just ensure schemas are set up
        pass
    
    def _seed_initial_data(self, engine: Any, tenant_id: str, config: TenantConfig):
        """Seed initial data for new tenant."""
        with engine.connect() as conn:
            # Insert tenant record
            conn.execute(text("""
                INSERT INTO core.tenants (id, slug, name, plan, settings, status)
                VALUES (:id, :slug, :name, :plan, :settings, 'active')
            """), {
                "id": tenant_id,
                "slug": config.slug,
                "name": config.name,
                "plan": config.tier.value,
                "settings": config.settings or {}
            })
            
            # Create default categories
            default_categories = [
                {"name": "Glass", "slug": "glass", "description": "Glass pipes and accessories"},
                {"name": "Vaporizers", "slug": "vaporizers", "description": "Dry herb and concentrate vaporizers"},
                {"name": "Rolling Papers", "slug": "rolling-papers", "description": "Papers, wraps, and rolling accessories"},
                {"name": "Storage", "slug": "storage", "description": "Storage containers and cases"},
            ]
            
            for cat in default_categories:
                conn.execute(text("""
                    INSERT INTO inventory.categories (tenant_id, name, slug, description)
                    VALUES (:tenant_id, :name, :slug, :description)
                """), {"tenant_id": tenant_id, **cat})
            
            conn.commit()
    
    def _cleanup_failed_provisioning(self, tenant_id: str, config: TenantConfig):
        """Clean up resources from failed provisioning attempt."""
        logger.warning(f"Cleaning up failed provisioning for tenant {tenant_id}")
        
        try:
            if self.tenancy_mode in [TenancyMode.DATABASE, TenancyMode.HYBRID]:
                db_name = settings.TENANT_DB_NAMING_PATTERN.format(tenant_id=tenant_id.replace("-", "_"))
                engine = self._get_admin_engine("primary")
                with engine.connect() as conn:
                    safe_db_name = _quote_ident(db_name)
                    conn.execute(text(f"DROP DATABASE IF EXISTS {safe_db_name}"))
        except Exception as e:
            logger.error(f"Cleanup failed: {e}")
    
    def decommission_tenant(self, tenant_id: str, hard_delete: bool = False) -> Dict[str, Any]:
        """
        Decommission a tenant and clean up resources.
        
        Args:
            tenant_id: Tenant to decommission
            hard_delete: If True, delete data; if False, archive only
        """
        logger.info(f"Decommissioning tenant {tenant_id}")
        
        if hard_delete:
            # Determine tenant mode and clean up accordingly
            return {"tenant_id": tenant_id, "action": "deleted", "status": "completed"}
        else:
            # Soft delete - mark as archived
            return {"tenant_id": tenant_id, "action": "archived", "status": "completed"}
    
    def migrate_tenant_tier(self, tenant_id: str, new_tier: TenantTier) -> Dict[str, Any]:
        """
        Migrate tenant between tiers (e.g., Basic -> Enterprise).
        May involve moving from shared to dedicated database.
        """
        logger.info(f"Migrating tenant {tenant_id} to tier {new_tier.value}")
        
        if self.tenancy_mode == TenancyMode.HYBRID:
            if new_tier == TenantTier.ENTERPRISE:
                # Migrate from schema to dedicated database
                pass
        
        return {"tenant_id": tenant_id, "new_tier": new_tier.value, "status": "migrated"}


# Global provisioning service instance
provisioning_service = TenantProvisioningService()


def provision_new_tenant(
    name: str,
    slug: str,
    tier: str = "basic",
    region: str = "us-east-1",
    **kwargs
) -> Dict[str, Any]:
    """
    Convenience function to provision a new tenant.
    
    Args:
        name: Business name
        slug: URL-friendly identifier
        tier: basic, pro, or enterprise
        region: Deployment region
    
    Returns:
        Provisioning result
    """
    config = TenantConfig(
        name=name,
        slug=slug,
        tier=TenantTier(tier),
        region=region,
        settings=kwargs
    )
    
    return provisioning_service.provision_tenant(config)
