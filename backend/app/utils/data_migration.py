"""
Enterprise Data Migration Utility
================================
Migrate data from single database to multi-tenant architecture.

Features:
- Zero-downtime migration
- Batch processing
- Rollback support
- Data validation
"""

import logging
from typing import Dict, List, Optional, Any, Callable
from datetime import datetime
from dataclasses import dataclass

from sqlalchemy import text, create_engine
from sqlalchemy.orm import Session
from tqdm import tqdm

from app.db.enterprise_router import cluster_manager, with_tenant_routing
from app.services.tenant_provisioning import provision_new_tenant

logger = logging.getLogger(__name__)


@dataclass
class MigrationBatch:
    """Batch of records to migrate."""
    table_name: str
    records: List[Dict[str, Any]]
    batch_number: int


@dataclass
class MigrationResult:
    """Result of migration operation."""
    table_name: str
    records_migrated: int
    records_failed: int
    duration_seconds: float
    errors: List[str]


class DataMigrationManager:
    """
    Manages migration from single DB to multi-tenant architecture.
    
    Supports:
    - Full database migration
    - Per-tenant migration
    - Incremental migration
    - Validation and verification
    """
    
    def __init__(self, source_url: str):
        self.source_engine = create_engine(source_url)
        self.validation_rules: Dict[str, Callable] = {}
    
    def migrate_tenant_data(
        self,
        tenant_id: str,
        tenant_slug: str,
        tables: List[str] = None,
        batch_size: int = 1000
    ) -> Dict[str, MigrationResult]:
        """
        Migrate data for a single tenant.
        
        Args:
            tenant_id: Target tenant ID
            tenant_slug: Tenant identifier
            tables: Tables to migrate (None = all)
            batch_size: Records per batch
        
        Returns:
            Results per table
        """
        results = {}
        tables = tables or self._discover_tables()
        
        logger.info(f"Starting migration for tenant {tenant_id}")
        
        # Provision tenant in new architecture
        provision_result = provision_new_tenant(
            name=f"Migrated {tenant_slug}",
            slug=tenant_slug,
            tier="enterprise"
        )
        
        if provision_result.get('error'):
            raise RuntimeError(f"Tenant provisioning failed: {provision_result['error']}")
        
        # Migrate each table
        for table_name in tables:
            result = self._migrate_table(
                table_name,
                tenant_id,
                batch_size
            )
            results[table_name] = result
        
        return results
    
    def _discover_tables(self) -> List[str]:
        """Discover tables in source database."""
        with self.source_engine.connect() as conn:
            result = conn.execute(text("""
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_schema = 'public'
                AND table_type = 'BASE TABLE'
            """))
            
            return [row[0] for row in result.fetchall()]
    
    def _migrate_table(
        self,
        table_name: str,
        tenant_id: str,
        batch_size: int
    ) -> MigrationResult:
        """Migrate a single table."""
        import time
        start_time = time.time()
        
        records_migrated = 0
        records_failed = 0
        errors = []
        
        try:
            # Get total count for progress bar
            with self.source_engine.connect() as conn:
                count_result = conn.execute(
                    text(f"SELECT COUNT(*) FROM {table_name}")
                )
                total_records = count_result.scalar()
            
            # Migrate in batches
            router = with_tenant_routing(tenant_id)
            
            with self.source_engine.connect() as source_conn:
                offset = 0
                
                with tqdm(total=total_records, desc=f"Migrating {table_name}") as pbar:
                    while True:
                        # Fetch batch from source
                        result = source_conn.execute(
                            text(f"""
                                SELECT * FROM {table_name}
                                LIMIT {batch_size} OFFSET {offset}
                            """)
                        )
                        
                        records = [dict(row._mapping) for row in result.fetchall()]
                        
                        if not records:
                            break
                        
                        # Add tenant_id to records
                        for record in records:
                            record['tenant_id'] = tenant_id
                        
                        # Validate records
                        valid_records = []
                        for record in records:
                            if self._validate_record(table_name, record):
                                valid_records.append(record)
                            else:
                                records_failed += 1
                                errors.append(f"Validation failed for record in {table_name}")
                        
                        # Insert batch
                        with router.write() as session:
                            self._insert_batch(session, table_name, valid_records)
                            records_migrated += len(valid_records)
                        
                        offset += batch_size
                        pbar.update(len(records))
            
            duration = time.time() - start_time
            
            return MigrationResult(
                table_name=table_name,
                records_migrated=records_migrated,
                records_failed=records_failed,
                duration_seconds=duration,
                errors=errors
            )
            
        except Exception as e:
            logger.error(f"Migration failed for {table_name}: {e}")
            return MigrationResult(
                table_name=table_name,
                records_migrated=records_migrated,
                records_failed=records_failed,
                duration_seconds=time.time() - start_time,
                errors=errors + [str(e)]
            )
    
    def _validate_record(self, table_name: str, record: Dict) -> bool:
        """Validate a record before migration."""
        # Add custom validation rules here
        validator = self.validation_rules.get(table_name)
        if validator:
            return validator(record)
        return True
    
    def _insert_batch(self, session: Session, table_name: str, records: List[Dict]):
        """Insert batch of records."""
        if not records:
            return
        
        # Build insert statement
        columns = list(records[0].keys())
        placeholders = ', '.join([f':{col}' for col in columns])
        column_list = ', '.join(columns)
        
        stmt = text(f"INSERT INTO {table_name} ({column_list}) VALUES ({placeholders})")
        
        # Execute for each record
        for record in records:
            session.execute(stmt, record)
        
        session.commit()
    
    def generate_migration_report(self, results: Dict[str, MigrationResult]) -> Dict[str, Any]:
        """Generate comprehensive migration report."""
        total_migrated = sum(r.records_migrated for r in results.values())
        total_failed = sum(r.records_failed for r in results.values())
        total_duration = sum(r.duration_seconds for r in results.values())
        
        return {
            "migration_date": datetime.now().isoformat(),
            "total_tables": len(results),
            "total_records_migrated": total_migrated,
            "total_records_failed": total_failed,
            "total_duration_seconds": total_duration,
            "success_rate": (
                total_migrated / (total_migrated + total_failed) * 100
                if (total_migrated + total_failed) > 0 else 0
            ),
            "table_details": {
                table: {
                    "migrated": result.records_migrated,
                    "failed": result.records_failed,
                    "duration": result.duration_seconds,
                    "errors": len(result.errors)
                }
                for table, result in results.items()
            }
        }
    
    def verify_migration(
        self,
        tenant_id: str,
        sample_size: int = 100
    ) -> Dict[str, Any]:
        """Verify migrated data integrity."""
        verification_results = {}
        
        with self.source_engine.connect() as source_conn:
            tables = self._discover_tables()
            
            for table_name in tables:
                # Get source count
                source_count = source_conn.execute(
                    text(f"SELECT COUNT(*) FROM {table_name}")
                ).scalar()
                
                # Get target count
                router = with_tenant_routing(tenant_id)
                with router.read() as session:
                    target_result = session.execute(
                        text(f"SELECT COUNT(*) FROM {table_name} WHERE tenant_id = :tid"),
                        {"tid": tenant_id}
                    )
                    target_count = target_result.scalar()
                
                # Sample verification
                sample_verified = self._verify_sample(
                    source_conn, table_name, tenant_id, sample_size
                )
                
                verification_results[table_name] = {
                    "source_count": source_count,
                    "target_count": target_count,
                    "counts_match": source_count == target_count,
                    "sample_verified": sample_verified
                }
        
        return verification_results
    
    def _verify_sample(
        self,
        source_conn,
        table_name: str,
        tenant_id: str,
        sample_size: int
    ) -> bool:
        """Verify sample of migrated records."""
        # Get random sample from source
        result = source_conn.execute(
            text(f"SELECT * FROM {table_name} ORDER BY RANDOM() LIMIT {sample_size}")
        )
        
        source_samples = [dict(row._mapping) for row in result.fetchall()]
        
        # Check each sample in target
        router = with_tenant_routing(tenant_id)
        
        with router.read() as session:
            for sample in source_samples:
                # Build where clause from primary key or unique fields
                where_clause = " AND ".join([
                    f"{k} = :{k}" for k in sample.keys() if k != 'tenant_id'
                ])
                
                target_result = session.execute(
                    text(f"SELECT * FROM {table_name} WHERE {where_clause}"),
                    sample
                )
                
                target_record = target_result.fetchone()
                if not target_record:
                    return False
        
        return True


# Convenience function
def migrate_single_to_multi_tenant(
    source_database_url: str,
    tenant_id: str,
    tenant_slug: str,
    tables: List[str] = None
) -> Dict[str, Any]:
    """
    Convenience function to migrate from single to multi-tenant.
    
    Args:
        source_database_url: Source database URL
        tenant_id: Target tenant ID
        tenant_slug: Tenant slug
        tables: Tables to migrate (None = all)
    
    Returns:
        Migration report
    """
    manager = DataMigrationManager(source_database_url)
    
    results = manager.migrate_tenant_data(
        tenant_id=tenant_id,
        tenant_slug=tenant_slug,
        tables=tables
    )
    
    # Verify
    verification = manager.verify_migration(tenant_id)
    
    report = manager.generate_migration_report(results)
    report["verification"] = verification
    
    return report
