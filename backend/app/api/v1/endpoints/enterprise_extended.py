"""
Extended Enterprise API Endpoints
================================
Additional API endpoints for cache, tasks, security, and monitoring.
"""

from typing import Dict, Any, List, Optional
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from pydantic import BaseModel, Field

from app.core.dependencies import get_current_admin_user
from app.services.cache_manager import cache_manager, invalidate_tenant_cache
from app.services.task_manager import task_manager, TaskPriority, submit_async_task
from app.services.query_monitor import query_monitor, get_query_performance_report
from app.services.pool_monitor import pool_monitor, get_pool_metrics, get_pool_recommendations
from app.services.security_manager import security_manager, get_compliance_report
from app.services.backup_manager import backup_manager

router = APIRouter(prefix="/admin/enterprise", tags=["enterprise-extended"])


# ============= Pydantic Models =============

class CacheStatsResponse(BaseModel):
    l1_size: int
    redis_connected: bool
    redis_used_memory: Optional[str] = None
    redis_key_count: Optional[int] = None


class CacheInvalidateRequest(BaseModel):
    key_pattern: str
    tenant_id: Optional[str] = None


class TaskSubmitRequest(BaseModel):
    task_name: str
    args: List[Any] = Field(default_factory=list)
    kwargs: Dict[str, Any] = Field(default_factory=dict)
    priority: str = "normal"
    countdown: int = 0


class TaskSubmitResponse(BaseModel):
    task_id: str
    status: str


class TaskStatusResponse(BaseModel):
    task_id: str
    status: str
    result: Optional[Any] = None
    error: Optional[str] = None


class QueryPerformanceResponse(BaseModel):
    summary: Dict[str, Any]
    slow_queries: List[Dict[str, Any]]
    index_recommendations: List[Dict[str, Any]]


class PoolMetricsResponse(BaseModel):
    total_pools: int
    active_connections: int
    available_connections: int
    overflow_connections: int
    avg_utilization: float
    nodes: Dict[str, Any]
    alerts: List[str]


class ComplianceReportRequest(BaseModel):
    report_type: str = Field(default="gdpr", pattern=r"^(gdpr|sox|pci)$")
    tenant_id: Optional[str] = None
    days: int = Field(default=30, ge=1, le=365)


class BackupListResponse(BaseModel):
    backups: List[Dict[str, Any]]
    count: int


# ============= Cache Endpoints =============

@router.get("/cache/stats", response_model=CacheStatsResponse)
async def get_cache_stats(
    admin=Depends(get_current_admin_user)
) -> CacheStatsResponse:
    """Get cache statistics."""
    stats = cache_manager.get_cache_stats()
    return CacheStatsResponse(**stats)


@router.post("/cache/invalidate")
async def invalidate_cache(
    request: CacheInvalidateRequest,
    admin=Depends(get_current_admin_user)
) -> Dict[str, Any]:
    """Invalidate cache entries matching pattern."""
    deleted = cache_manager.delete(
        request.key_pattern,
        request.tenant_id,
        pattern=True
    )
    return {"deleted_keys": deleted}


@router.post("/cache/invalidate-tenant/{tenant_id}")
async def invalidate_tenant(
    tenant_id: str,
    admin=Depends(get_current_admin_user)
) -> Dict[str, Any]:
    """Invalidate all cache for a tenant."""
    deleted = invalidate_tenant_cache(tenant_id)
    return {"tenant_id": tenant_id, "deleted_keys": deleted}


# ============= Task Endpoints =============

@router.post("/tasks/submit", response_model=TaskSubmitResponse)
async def submit_task(
    request: TaskSubmitRequest,
    background_tasks: BackgroundTasks,
    admin=Depends(get_current_admin_user)
) -> TaskSubmitResponse:
    """Submit a background task."""
    # Map task name to function
    task_functions = {
        "sync_cache": lambda *a, **kw: None,  # Would map to actual function
        "generate_report": lambda *a, **kw: None,
        "cleanup_old_data": lambda *a, **kw: None,
    }
    
    task_func = task_functions.get(request.task_name)
    if not task_func:
        raise HTTPException(status_code=400, detail=f"Unknown task: {request.task_name}")
    
    task_id = submit_async_task(
        task_func,
        *request.args,
        priority=request.priority,
        **request.kwargs
    )
    
    return TaskSubmitResponse(task_id=task_id, status="submitted")


@router.get("/tasks/{task_id}/status", response_model=TaskStatusResponse)
async def get_task_status(
    task_id: str,
    admin=Depends(get_current_admin_user)
) -> TaskStatusResponse:
    """Get status of a background task."""
    result = task_manager.get_task_status(task_id)
    
    if not result:
        raise HTTPException(status_code=404, detail="Task not found")
    
    return TaskStatusResponse(
        task_id=result.task_id,
        status=result.status.value,
        result=result.result,
        error=result.error
    )


@router.post("/tasks/{task_id}/revoke")
async def revoke_task(
    task_id: str,
    terminate: bool = False,
    admin=Depends(get_current_admin_user)
) -> Dict[str, Any]:
    """Cancel a running or pending task."""
    success = task_manager.revoke_task(task_id, terminate=terminate)
    return {"task_id": task_id, "revoked": success}


# ============= Query Monitor Endpoints =============

@router.get("/queries/performance", response_model=QueryPerformanceResponse)
async def get_query_performance(
    admin=Depends(get_current_admin_user)
) -> QueryPerformanceResponse:
    """Get query performance report."""
    report = get_query_performance_report()
    return QueryPerformanceResponse(**report)


@router.get("/queries/slow")
async def get_slow_queries(
    min_duration_ms: int = 1000,
    limit: int = 50,
    admin=Depends(get_current_admin_user)
) -> List[Dict[str, Any]]:
    """Get list of slow queries."""
    return query_monitor.get_slow_queries(min_duration_ms, limit)


@router.post("/queries/analyze/{node_name}")
async def analyze_query(
    node_name: str,
    query: Dict[str, str],
    admin=Depends(get_current_admin_user)
) -> Dict[str, Any]:
    """Analyze a query execution plan."""
    return query_monitor.analyze_query(query.get("sql", ""), node_name)


@router.get("/queries/index-recommendations")
async def get_index_recommendations(
    node_name: str = "primary",
    admin=Depends(get_current_admin_user)
) -> List[Dict[str, Any]]:
    """Get index recommendations."""
    return query_monitor.get_index_recommendations(node_name)


# ============= Pool Monitor Endpoints =============

@router.get("/pools/metrics", response_model=PoolMetricsResponse)
async def get_pool_monitor_metrics(
    admin=Depends(get_current_admin_user)
) -> PoolMetricsResponse:
    """Get connection pool metrics."""
    metrics = get_pool_metrics()
    return PoolMetricsResponse(**metrics)


@router.get("/pools/recommendations")
async def get_pool_sizing_recommendations(
    admin=Depends(get_current_admin_user)
) -> Dict[str, str]:
    """Get pool sizing recommendations."""
    return get_pool_recommendations()


@router.get("/pools/{node_name}/statistics")
async def get_node_pool_statistics(
    node_name: str,
    admin=Depends(get_current_admin_user)
) -> Dict[str, Any]:
    """Get detailed pool statistics for a node."""
    return pool_monitor.get_pool_statistics(node_name)


# ============= Security Endpoints =============

@router.post("/compliance/report")
async def generate_compliance_report(
    request: ComplianceReportRequest,
    admin=Depends(get_current_admin_user)
) -> Dict[str, Any]:
    """Generate compliance report."""
    from datetime import datetime, timedelta
    
    end_date = datetime.now()
    start_date = end_date - timedelta(days=request.days)
    
    report = security_manager.generate_compliance_report(
        tenant_id=request.tenant_id,
        start_date=start_date,
        end_date=end_date,
        report_type=request.report_type
    )
    
    return report


@router.get("/audit/{tenant_id}")
async def get_tenant_audit_log(
    tenant_id: str,
    days: int = 7,
    limit: int = 100,
    admin=Depends(get_current_admin_user)
) -> List[Dict[str, Any]]:
    """Get audit log for a tenant."""
    # Query audit logs
    from app.db.enterprise_router import cluster_manager
    
    with cluster_manager.routed_session("analytics") as session:
        result = session.execute("""
            SELECT 
                created_at,
                action,
                table_name,
                record_id,
                old_data,
                new_data
            FROM core.audit_logs
            WHERE tenant_id = :tenant_id
            AND created_at > NOW() - INTERVAL ':days days'
            ORDER BY created_at DESC
            LIMIT :limit
        """, {"tenant_id": tenant_id, "days": days, "limit": limit})
        
        logs = []
        for row in result.fetchall():
            logs.append({
                "timestamp": row[0].isoformat() if row[0] else None,
                "action": row[1],
                "table": row[2],
                "record_id": str(row[3]) if row[3] else None,
                "old_data": row[4],
                "new_data": row[5]
            })
        
        return logs


# ============= Backup Endpoints =============

@router.get("/backups", response_model=BackupListResponse)
async def list_backups(
    node: Optional[str] = None,
    limit: int = 100,
    admin=Depends(get_current_admin_user)
) -> BackupListResponse:
    """List available backups."""
    backups = backup_manager.get_backup_list(node_name=node, limit=limit)
    return BackupListResponse(backups=backups, count=len(backups))


@router.post("/backups/verify/{backup_id}")
async def verify_backup(
    backup_id: str,
    admin=Depends(get_current_admin_user)
) -> Dict[str, Any]:
    """Verify backup integrity."""
    success = backup_manager.restore_backup(backup_id, verify_only=True)
    return {"backup_id": backup_id, "verified": success}


@router.post("/backups/cleanup")
async def cleanup_backups(
    retention_days: int = 30,
    admin=Depends(get_current_admin_user)
) -> Dict[str, Any]:
    """Clean up old backups."""
    deleted = backup_manager.cleanup_old_backups(retention_days)
    return {"deleted": deleted, "total": sum(deleted.values())}
