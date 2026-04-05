"""
Feature Database API Endpoints
=============================
API endpoints for managing feature-specific databases.
"""

from typing import Dict, Any, List, Optional
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from pydantic import BaseModel, Field

from app.core.dependencies import get_current_admin_user
from app.db.feature_router import (
    feature_db_router, FeatureDB, cross_feature_query, get_feature_session
)
from app.db.init_feature_databases import (
    feature_db_initializer, init_feature_databases, check_feature_db_health
)

router = APIRouter(prefix="/admin/feature-databases", tags=["feature-databases"])


# ============= Pydantic Models =============

class FeatureDatabaseInfo(BaseModel):
    name: str
    url: str
    status: str
    tables: int = 0
    estimated_rows: int = 0


class HealthResponse(BaseModel):
    databases: Dict[str, Any]
    healthy_count: int
    total_count: int


class CrossDBQueryRequest(BaseModel):
    source_feature: FeatureDB
    target_feature: FeatureDB
    query: str


class CrossDBQueryResponse(BaseModel):
    source: str
    target: str
    results: List[Dict[str, Any]]
    row_count: int


class ResetDatabaseRequest(BaseModel):
    feature: FeatureDB
    confirm: bool = Field(..., description="Must be True to confirm destructive operation")


class DatabaseStatsResponse(BaseModel):
    statistics: Dict[str, Any]


# ============= API Endpoints =============

@router.get("/health", response_model=HealthResponse)
async def get_feature_db_health(
    admin=Depends(get_current_admin_user)
) -> HealthResponse:
    """
    Get health status of all feature databases.
    
    Returns health for each of the 7 feature databases:
    - auth, checkout, integration, inventory, orders, performance, products
    """
    health = check_feature_db_health()
    return HealthResponse(**health)


@router.post("/initialize")
async def initialize_databases(
    background_tasks: BackgroundTasks,
    admin=Depends(get_current_admin_user)
) -> Dict[str, Any]:
    """
    Initialize all feature databases with schemas.
    
    Creates all 7 databases with their complete schemas.
    """
    try:
        results = init_feature_databases()
        
        success_count = sum(1 for r in results.values() if r.get("success"))
        
        return {
            "status": "completed",
            "initialized": success_count,
            "total": len(results),
            "details": results
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Database initialization failed: {str(e)}"
        )


@router.get("/list")
async def list_databases(
    admin=Depends(get_current_admin_user)
) -> List[FeatureDatabaseInfo]:
    """
    List all feature databases with their status.
    """
    from app.core.config_feature_db import feature_db_config
    
    databases = feature_db_config.get_feature_databases()
    stats = feature_db_initializer.get_database_statistics()
    
    result = []
    for feature, url in databases.items():
        feature_stats = stats.get(feature, {})
        
        # Mask credentials in URL
        safe_url = url.replace("://", "://***:***@") if "://" in url else url
        
        result.append(FeatureDatabaseInfo(
            name=feature,
            url=safe_url,
            status=feature_stats.get("status", "unknown"),
            tables=feature_stats.get("tables", 0),
            estimated_rows=feature_stats.get("estimated_rows", 0)
        ))
    
    return result


@router.get("/stats", response_model=DatabaseStatsResponse)
async def get_database_statistics(
    admin=Depends(get_current_admin_user)
) -> DatabaseStatsResponse:
    """Get detailed statistics for all feature databases."""
    stats = feature_db_initializer.get_database_statistics()
    return DatabaseStatsResponse(statistics=stats)


@router.post("/query/{feature}")
async def execute_query(
    feature: FeatureDB,
    query: Dict[str, str],
    admin=Depends(get_current_admin_user)
) -> List[Dict[str, Any]]:
    """
    Execute a query on a specific feature database.
    
    Use with caution - only for admin operations.
    """
    try:
        with feature_db_router.feature_session(feature) as session:
            result = session.execute(query.get("sql", ""))
            return [dict(row._mapping) for row in result.fetchall()]
            
    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail=f"Query failed: {str(e)}"
        )


@router.post("/cross-query", response_model=CrossDBQueryResponse)
async def execute_cross_db_query(
    request: CrossDBQueryRequest,
    admin=Depends(get_current_admin_user)
) -> CrossDBQueryResponse:
    """
    Execute a cross-database query using FDW.
    
    Example: Query products from orders database.
    """
    try:
        results = feature_db_router.execute_cross_db_query(
            target_feature=request.target_feature,
            query=request.query,
            source_feature=request.source_feature
        )
        
        return CrossDBQueryResponse(
            source=request.source_feature.value,
            target=request.target_feature.value,
            results=results,
            row_count=len(results)
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail=f"Cross-database query failed: {str(e)}"
        )


@router.get("/cross-feature/order-with-products/{order_id}")
async def get_order_with_products(
    order_id: str,
    admin=Depends(get_current_admin_user)
) -> Dict[str, Any]:
    """
    Example: Get order with product details from different databases.
    """
    try:
        result = cross_feature_query.get_order_with_product_details(order_id)
        return result
        
    except Exception as e:
        raise HTTPException(
            status_code=404,
            detail=f"Order not found or error: {str(e)}"
        )


@router.get("/cross-feature/inventory-for-order/{order_id}")
async def get_inventory_for_order(
    order_id: str,
    admin=Depends(get_current_admin_user)
) -> List[Dict[str, Any]]:
    """
    Example: Check inventory status for order items.
    """
    try:
        result = cross_feature_query.get_inventory_for_order(order_id)
        return result
        
    except Exception as e:
        raise HTTPException(
            status_code=404,
            detail=f"Error checking inventory: {str(e)}"
        )


@router.post("/reset")
async def reset_database(
    request: ResetDatabaseRequest,
    admin=Depends(get_current_admin_user)
) -> Dict[str, Any]:
    """
    Reset (DROP and recreate) a feature database.
    
    WARNING: This destroys all data in the database!
    
    Requires confirm=True to proceed.
    """
    if not request.confirm:
        raise HTTPException(
            status_code=400,
            detail="Must set confirm=True to reset database"
        )
    
    success = feature_db_initializer.reset_database(request.feature.value)
    
    if success:
        return {
            "feature": request.feature.value,
            "status": "reset",
            "message": f"{request.feature.value} database has been reset"
        }
    else:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to reset {request.feature.value} database"
        )


@router.get("/{feature}/tables")
async def list_tables(
    feature: FeatureDB,
    admin=Depends(get_current_admin_user)
) -> List[str]:
    """List all tables in a feature database."""
    try:
        with feature_db_router.feature_session(feature) as session:
            result = session.execute("""
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_schema = 'public'
                AND table_type = 'BASE TABLE'
                ORDER BY table_name
            """)
            
            return [row[0] for row in result.fetchall()]
            
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to list tables: {str(e)}"
        )


@router.post("/{feature}/setup-fdw")
async def setup_fdw(
    feature: FeatureDB,
    admin=Depends(get_current_admin_user)
) -> Dict[str, Any]:
    """
    Setup Foreign Data Wrapper connections for a database.
    
    This enables cross-database queries.
    """
    try:
        feature_db_router.setup_fdw_connections(feature)
        return {
            "feature": feature.value,
            "fdw_enabled": True,
            "message": f"FDW connections setup for {feature.value}"
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"FDW setup failed: {str(e)}"
        )
