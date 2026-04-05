"""
Enterprise Data Archival System
===============================
Automated archival of old data to cold storage.

Features:
- Configurable archival policies per table
- Compression and encryption
- S3/Glacier integration
- Automated restoration
"""

import logging
import gzip
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from enum import Enum

import boto3
from sqlalchemy import text

from app.db.enterprise_router import with_tenant_routing
from app.core.config_enterprise import settings

logger = logging.getLogger(__name__)


class StorageClass(Enum):
    """S3 storage classes."""
    STANDARD = "STANDARD"
    STANDARD_IA = "STANDARD_IA"
    GLACIER = "GLACIER"
    DEEP_ARCHIVE = "DEEP_ARCHIVE"


@dataclass
class ArchivalPolicy:
    """Data archival policy."""
    table_name: str
    date_column: str
    retention_days: int
    archive_after_days: int
    storage_class: StorageClass
    compress: bool = True
    encrypt: bool = True


class DataArchivalManager:
    """
    Manages archival of old data to cold storage.
    
    Features:
    - Automatic archival based on age
    - Compression and encryption
    - Configurable policies per table
    - Restoration capabilities
    """
    
    DEFAULT_POLICIES = [
        ArchivalPolicy(
            table_name="core.audit_logs",
            date_column="created_at",
            retention_days=365,
            archive_after_days=90,
            storage_class=StorageClass.GLACIER
        ),
        ArchivalPolicy(
            table_name="analytics.events",
            date_column="timestamp",
            retention_days=730,
            archive_after_days=30,
            storage_class=StorageClass.GLACIER
        ),
        ArchivalPolicy(
            table_name="orders.orders",
            date_column="created_at",
            retention_days=2555,  # 7 years
            archive_after_days=365,
            storage_class=StorageClass.STANDARD_IA
        ),
    ]
    
    def __init__(self):
        self.policies: Dict[str, ArchivalPolicy] = {}
        for policy in self.DEFAULT_POLICIES:
            self.policies[policy.table_name] = policy
        
        self.s3_client = None
        if settings.BACKUP_S3_BUCKET:
            self.s3_client = boto3.client('s3')
    
    def archive_old_data(
        self,
        tenant_id: Optional[str] = None,
        dry_run: bool = False
    ) -> Dict[str, Any]:
        """
        Archive old data according to policies.
        
        Args:
            tenant_id: Optional tenant filter
            dry_run: If True, only report what would be archived
        
        Returns:
            Archival statistics
        """
        results = {
            "archived_tables": [],
            "total_records_archived": 0,
            "total_size_bytes": 0,
            "errors": []
        }
        
        for table_name, policy in self.policies.items():
            try:
                result = self._archive_table(policy, tenant_id, dry_run)
                results["archived_tables"].append(result)
                results["total_records_archived"] += result.get("records", 0)
                results["total_size_bytes"] += result.get("size_bytes", 0)
            except Exception as e:
                logger.error(f"Archival failed for {table_name}: {e}")
                results["errors"].append({"table": table_name, "error": str(e)})
        
        return results
    
    def _archive_table(
        self,
        policy: ArchivalPolicy,
        tenant_id: Optional[str],
        dry_run: bool
    ) -> Dict[str, Any]:
        """Archive data for a single table."""
        cutoff_date = datetime.now() - timedelta(days=policy.archive_after_days)
        
        router = with_tenant_routing(tenant_id) if tenant_id else None
        
        if router:
            session_context = router.read()
        else:
            from app.db.session import SessionLocal
            session_context = SessionLocal()
        
        with session_context as session:
            # Query old records
            query = f"""
                SELECT * FROM {policy.table_name}
                WHERE {policy.date_column} < :cutoff_date
            """
            
            params = {"cutoff_date": cutoff_date}
            
            if tenant_id:
                query += " AND tenant_id = :tenant_id"
                params["tenant_id"] = tenant_id
            
            result = session.execute(text(query), params)
            records = [dict(row._mapping) for row in result.fetchall()]
            
            if not records:
                return {
                    "table": policy.table_name,
                    "records": 0,
                    "message": "No records to archive"
                }
            
            if dry_run:
                return {
                    "table": policy.table_name,
                    "records": len(records),
                    "would_archive": True,
                    "cutoff_date": cutoff_date.isoformat()
                }
            
            # Archive records
            archived = self._upload_to_archive(
                policy,
                records,
                cutoff_date,
                tenant_id
            )
            
            if archived:
                # Delete archived records from database
                delete_query = f"""
                    DELETE FROM {policy.table_name}
                    WHERE {policy.date_column} < :cutoff_date
                """
                
                if tenant_id:
                    delete_query += " AND tenant_id = :tenant_id"
                
                session.execute(text(delete_query), params)
                session.commit()
                
                logger.info(f"Archived {len(records)} records from {policy.table_name}")
            
            return {
                "table": policy.table_name,
                "records": len(records),
                "archived": archived,
                "size_bytes": self._estimate_size(records)
            }
    
    def _upload_to_archive(
        self,
        policy: ArchivalPolicy,
        records: List[Dict],
        archive_date: datetime,
        tenant_id: Optional[str]
    ) -> bool:
        """Upload records to archive storage."""
        if not self.s3_client:
            logger.warning("S3 not configured - skipping archive upload")
            return False
        
        # Serialize records
        data = json.dumps(records, default=str)
        
        # Compress if enabled
        if policy.compress:
            data = gzip.compress(data.encode())
        
        # Build archive key
        date_str = archive_date.strftime("%Y/%m/%d")
        tenant_part = f"tenant_{tenant_id}/" if tenant_id else ""
        key = f"archive/{policy.table_name}/{tenant_part}{date_str}_{len(records)}.json"
        
        if policy.compress:
            key += ".gz"
        
        try:
            extra_args = {
                'StorageClass': policy.storage_class.value,
            }
            
            if policy.encrypt:
                extra_args['ServerSideEncryption'] = 'AES256'
            
            self.s3_client.put_object(
                Bucket=settings.BACKUP_S3_BUCKET,
                Key=key,
                Body=data,
                **extra_args
            )
            
            return True
            
        except Exception as e:
            logger.error(f"Archive upload failed: {e}")
            return False
    
    def _estimate_size(self, records: List[Dict]) -> int:
        """Estimate size of records in bytes."""
        return len(json.dumps(records, default=str).encode())
    
    def restore_archived_data(
        self,
        table_name: str,
        start_date: datetime,
        end_date: datetime,
        tenant_id: Optional[str] = None
    ) -> List[Dict]:
        """
        Restore archived data for a date range.
        
        Returns:
            List of restored records
        """
        if not self.s3_client:
            raise ValueError("S3 not configured")
        
        restored_records = []
        
        # List archive files for date range
        prefix = f"archive/{table_name}/"
        if tenant_id:
            prefix += f"tenant_{tenant_id}/"
        
        try:
            response = self.s3_client.list_objects_v2(
                Bucket=settings.BACKUP_S3_BUCKET,
                Prefix=prefix
            )
            
            for obj in response.get('Contents', []):
                key = obj['Key']
                
                # Download and restore
                obj_response = self.s3_client.get_object(
                    Bucket=settings.BACKUP_S3_BUCKET,
                    Key=key
                )
                
                data = obj_response['Body'].read()
                
                # Decompress if needed
                if key.endswith('.gz'):
                    data = gzip.decompress(data)
                
                records = json.loads(data)
                restored_records.extend(records)
                
                logger.info(f"Restored {len(records)} records from {key}")
        
        except Exception as e:
            logger.error(f"Restore failed: {e}")
        
        return restored_records
    
    def get_archival_statistics(
        self,
        tenant_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get archival statistics."""
        if not self.s3_client:
            return {"error": "S3 not configured"}
        
        prefix = "archive/"
        if tenant_id:
            prefix += f"tenant_{tenant_id}/"
        
        try:
            response = self.s3_client.list_objects_v2(
                Bucket=settings.BACKUP_S3_BUCKET,
                Prefix=prefix
            )
            
            total_size = 0
            file_count = 0
            
            for obj in response.get('Contents', []):
                total_size += obj['Size']
                file_count += 1
            
            return {
                "archived_files": file_count,
                "total_size_bytes": total_size,
                "total_size_mb": round(total_size / 1024 / 1024, 2),
                "tables": list(self.policies.keys())
            }
            
        except Exception as e:
            return {"error": str(e)}
    
    def add_policy(self, policy: ArchivalPolicy):
        """Add custom archival policy."""
        self.policies[policy.table_name] = policy
        logger.info(f"Added archival policy for {policy.table_name}")


# Global archival manager
archival_manager = DataArchivalManager()


def archive_expired_data(tenant_id: str = None, dry_run: bool = False) -> Dict[str, Any]:
    """Convenience function to archive old data."""
    return archival_manager.archive_old_data(tenant_id, dry_run)


def restore_archived_records(
    table_name: str,
    days: int = 30,
    tenant_id: str = None
) -> List[Dict]:
    """Convenience function to restore archived records."""
    end_date = datetime.now()
    start_date = end_date - timedelta(days=days)
    
    return archival_manager.restore_archived_data(
        table_name, start_date, end_date, tenant_id
    )
