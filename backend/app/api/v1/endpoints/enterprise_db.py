"""
Enterprise Database API Endpoints
================================
FastAPI endpoints for managing the multi-database cluster.

Features:
- Health monitoring
- Tenant provisioning
- Database routing diagnostics
- Failover management
"""

from typing import Dict, Any, List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from pydantic import BaseModel, Field

from app.core.dependencies import get_current_admin_user
from app.db.enterprise_router import cluster_manager, DatabaseRole, RoutingStrategy
from app.services.tenant_provisioning import (
    provisioning_service, TenantConfig, TenantTier, provision_new_tenant
)
from app.db.init_enterprise import db_initializer, onboard_store

router = APIRouter(prefix="/admin/enterprise", tags=["enterprise-db"])


# ============= Pydantic Schemas =============

class HealthResponse(BaseModel):
    status: str
    nodes: Dict[str, Any]
    routing_strategy: str
    failover_enabled: bool
    timestamp: float


class TenantProvisionRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    slug: str = Field(..., pattern=r"^[a-z0-9-]+$", min_length=3, max_length=50)
    tier: str = Field(default="basic", pattern=r"^(basic|pro|enterprise)$")
    region: str = Field(default="us-east-1")
    custom_domain: Optional[str] = None
    admin_email: str = Field(..., pattern=r"^[^@]+@[^@]+\.[^@]+$")


class TenantProvisionResponse(BaseModel):
    tenant_id: str
    mode: str
    database_name: Optional[str] = None
    schema_name: Optional[str] = None
    node: Optional[str] = None
    shard: Optional[str] = None
    status: str
    admin_panel: str


class StoreOnboardRequest(BaseModel):
    business_name: str = Field(..., min_length=1, max_length=200)
    subdomain: str = Field(..., pattern=r"^[a-z0-9-]+$", min_length=3, max_length=50)
    admin_email: str = Field(..., pattern=r"^[^@]+@[^@]+\.[^@]+$")
    tier: str = Field(default="basic", pattern=r"^(basic|pro|enterprise)$")


class StoreOnboardResponse(BaseModel):
    tenant_id: str
    subdomain: str
    status: str
    next_steps: List[str]
    api_endpoint: str
    admin_panel: str


class RoutingDiagnosticsRequest(BaseModel):
    tenant_id: Optional[str] = None
    operation: str = Field(default="read", pattern=r"^(read|write|analytics)$")
    strategy: str = Field(default="round_robin")


class RoutingDiagnosticsResponse(BaseModel):
    selected_node: Optional[str]
    available_nodes: Dict[str, Any]
    routing_decision: str
    latency_map: Dict[str, float]


class FailoverTriggerRequest(BaseModel):
    node_name: str
    action: str = Field(..., pattern=r"^(enable|disable|drain)$")


# ============= API Endpoints =============

@router.get("/health", response_model=HealthResponse)
async def get_cluster_health(
    admin=Depends(get_current_admin_user)
) -> HealthResponse:
    """
    Get comprehensive health status of the database cluster.
    
    Returns health metrics for all nodes including:
    - Connection status
    - Latency measurements
    - Circuit breaker states
    - Request statistics
    """
    health = cluster_manager.get_cluster_health()
    
    overall_status = "healthy" if all(
        n.get("healthy", False) for n in health["nodes"].values()
    ) else "degraded"
    
    return HealthResponse(
        status=overall_status,
        nodes=health["nodes"],
        routing_strategy=health["routing_strategy"],
        failover_enabled=health["failover_enabled"],
        timestamp=health["timestamp"]
    )


@router.post("/tenants", response_model=TenantProvisionResponse, status_code=status.HTTP_201_CREATED)
async def provision_tenant(
    request: TenantProvisionRequest,
    background_tasks: BackgroundTasks,
    admin=Depends(get_current_admin_user)
) -> TenantProvisionResponse:
    """
    Provision a new tenant with dedicated database resources.
    
    Creates appropriate database/schema based on tenant tier:
    - **basic**: Shared schema in primary database
    - **pro**: Shared schema with higher resource limits
    - **enterprise**: Dedicated database with full isolation
    """
    try:
        config = TenantConfig(
            name=request.name,
            slug=request.slug,
            tier=TenantTier(request.tier),
            region=request.region,
            custom_domain=request.custom_domain,
            settings={"admin_email": request.admin_email}
        )
        
        result = provisioning_service.provision_tenant(config)
        
        # Schedule post-provisioning tasks
        background_tasks.add_task(
            _send_welcome_email, request.admin_email, request.slug, result["tenant_id"]
        )
        
        return TenantProvisionResponse(
            tenant_id=result["tenant_id"],
            mode=result["mode"],
            database_name=result.get("database_name"),
            schema_name=result.get("schema_name"),
            node=result.get("node"),
            shard=result.get("shard"),
            status=result["status"],
            admin_panel=f"https://{request.slug}.velox.store/admin"
        )
        
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Provisioning failed: {str(e)}"
        )


@router.post("/stores/onboard", response_model=StoreOnboardResponse)
async def onboard_new_store(
    request: StoreOnboardRequest,
    admin=Depends(get_current_admin_user)
) -> StoreOnboardResponse:
    """
    Complete onboarding workflow for a new smokeshop store.
    
    This endpoint handles the entire setup:
    - Tenant provisioning
    - Database setup
    - Default category creation
    - Admin user setup
    """
    try:
        result = onboard_store(
            business_name=request.business_name,
            subdomain=request.subdomain,
            admin_email=request.admin_email,
            tier=request.tier
        )
        
        return StoreOnboardResponse(
            tenant_id=result["tenant_id"],
            subdomain=result["subdomain"],
            status=result["database_info"]["status"],
            next_steps=result["next_steps"],
            api_endpoint=result["api_endpoint"],
            admin_panel=result["admin_panel"]
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Onboarding failed: {str(e)}"
        )


@router.post("/routing/diagnostics", response_model=RoutingDiagnosticsResponse)
async def diagnose_routing(
    request: RoutingDiagnosticsRequest,
    admin=Depends(get_current_admin_user)
) -> RoutingDiagnosticsResponse:
    """
    Diagnostic endpoint for database routing decisions.
    
    Helps understand which node would be selected for given parameters.
    """
    role = DatabaseRole.REPLICA if request.operation == "read" else DatabaseRole.PRIMARY
    
    # Get routing decision
    selected_node = cluster_manager.get_node(
        role=role,
        tenant_id=request.tenant_id,
        strategy=RoutingStrategy(request.strategy)
    )
    
    # Build latency map
    latency_map = {
        name: health.latency_ms 
        for name, health in cluster_manager.health_status.items()
    }
    
    # Build available nodes info
    available_nodes = {
        name: {
            "role": cluster_manager.nodes[name].role,
            "healthy": health.is_healthy,
            "active": cluster_manager.nodes[name].is_active,
            "weight": cluster_manager.nodes[name].weight
        }
        for name, health in cluster_manager.health_status.items()
    }
    
    decision = f"Selected {selected_node} for {request.operation} operation"
    if request.tenant_id:
        shard = cluster_manager.get_shard_node(request.tenant_id)
        if shard != selected_node:
            decision += f" (preferred shard: {shard} unavailable)"
    
    return RoutingDiagnosticsResponse(
        selected_node=selected_node,
        available_nodes=available_nodes,
        routing_decision=decision,
        latency_map=latency_map
    )


@router.post("/failover/trigger")
async def trigger_failover(
    request: FailoverTriggerRequest,
    admin=Depends(get_current_admin_user)
) -> Dict[str, Any]:
    """
    Manually trigger or manage failover for a database node.
    
    Actions:
    - **enable**: Mark node as active
    - **disable**: Mark node as inactive (force failover)
    - **drain**: Mark node for draining (no new connections)
    """
    if request.node_name not in cluster_manager.nodes:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Node {request.node_name} not found"
        )
    
    node = cluster_manager.nodes[request.node_name]
    
    if request.action == "enable":
        node.is_active = True
        cluster_manager.health_status[request.node_name].consecutive_failures = 0
        return {"status": "enabled", "node": request.node_name}
    
    elif request.action == "disable":
        node.is_active = False
        return {"status": "disabled", "node": request.node_name}
    
    elif request.action == "drain":
        # Mark as draining - will stop receiving new requests
        node.is_active = False
        return {"status": "draining", "node": request.node_name}
    
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown action: {request.action}"
        )


@router.get("/nodes")
async def list_nodes(
    admin=Depends(get_current_admin_user)
) -> Dict[str, Any]:
    """List all database nodes in the cluster."""
    return {
        "nodes": {
            name: {
                "role": node.role,
                "region": node.region,
                "weight": node.weight,
                "active": node.is_active,
                "shard_key": node.shard_key
            }
            for name, node in cluster_manager.nodes.items()
        },
        "count": len(cluster_manager.nodes)
    }


# ============= Background Tasks =============

def _send_welcome_email(email: str, subdomain: str, tenant_id: str):
    """Background task to send welcome email."""
    # Integration with email service would go here
    pass


# ============= Usage Examples =============

"""
Example Usage:

1. Check cluster health:
   GET /api/v1/admin/enterprise/health

2. Provision new tenant:
   POST /api/v1/admin/enterprise/tenants
   {
       "name": "Smoke City",
       "slug": "smoke-city",
       "tier": "pro",
       "admin_email": "admin@smokecity.com"
   }

3. Onboard complete store:
   POST /api/v1/admin/enterprise/stores/onboard
   {
       "business_name": "Smoke City",
       "subdomain": "smoke-city",
       "admin_email": "admin@smokecity.com",
       "tier": "enterprise"
   }

4. Check routing diagnostics:
   POST /api/v1/admin/enterprise/routing/diagnostics
   {
       "tenant_id": "uuid-here",
       "operation": "read",
       "strategy": "round_robin"
   }

5. Manual failover:
   POST /api/v1/admin/enterprise/failover/trigger
   {
       "node_name": "replica_1",
       "action": "disable"
   }
"""
