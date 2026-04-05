"""
Enterprise Multi-Database Usage Examples
========================================
Senior-level patterns for using the multi-database smokeshop architecture.
"""

from contextlib import contextmanager
from typing import List, Optional

from sqlalchemy.orm import Session
from fastapi import Depends, HTTPException

# Import enterprise components
from app.db.enterprise_router import (
    cluster_manager, 
    DatabaseRole, 
    with_tenant_routing,
    get_routed_session
)
from app.models.product import Product
from app.models.order import Order


# ============= Pattern 1: Simple Routed Session =============

def get_products_for_tenant(tenant_id: str) -> List[Product]:
    """
    Simple read operation with automatic routing.
    Uses read replica if available.
    """
    with cluster_manager.routed_session(
        operation="read",
        tenant_id=tenant_id,
        prefer_replica=True
    ) as session:
        return session.query(Product).filter(
            Product.tenant_id == tenant_id
        ).all()


# ============= Pattern 2: Write Operation =============

def create_product(tenant_id: str, product_data: dict) -> Product:
    """
    Write operation - always uses primary database.
    Automatic retry with failover.
    """
    with cluster_manager.routed_session(
        operation="write",
        tenant_id=tenant_id
    ) as session:
        product = Product(
            tenant_id=tenant_id,
            **product_data
        )
        session.add(product)
        session.commit()
        session.refresh(product)
        return product


# ============= Pattern 3: FastAPI Dependency Injection =============

async def list_products(
    tenant_id: str,
    db: Session = Depends(get_routed_session("read"))
):
    """
    FastAPI endpoint using routed session dependency.
    Automatically handles tenant context.
    """
    return db.query(Product).filter(Product.tenant_id == tenant_id).all()


# ============= Pattern 4: Transaction with Analytics =============

def process_order_with_analytics(tenant_id: str, order_data: dict):
    """
    Complex operation using multiple databases:
    - Primary for order write
    - Analytics for event logging
    """
    # Write order to primary
    with cluster_manager.routed_session("write", tenant_id) as write_session:
        order = Order(tenant_id=tenant_id, **order_data)
        write_session.add(order)
        write_session.commit()
    
    # Log analytics event
    with cluster_manager.routed_session("analytics", tenant_id) as analytics_session:
        analytics_session.execute(
            text("""
                INSERT INTO analytics.events 
                (tenant_id, event_type, properties)
                VALUES (:tenant_id, 'order_created', :props)
            """),
            {
                "tenant_id": tenant_id,
                "props": {"order_id": str(order.id)}
            }
        )
        analytics_session.commit()
    
    return order


# ============= Pattern 5: Tenant Router Helper =============

def complex_business_logic(tenant_id: str):
    """
    Using TenantAwareRouter for cleaner code.
    """
    router = with_tenant_routing(tenant_id)
    
    # Read from replica
    with router.read(prefer_replica=True) as session:
        products = session.query(Product).all()
        low_stock = [p for p in products if p.stock_quantity < 10]
    
    # Write to primary
    with router.write() as session:
        for product in low_stock:
            product.status = "low_stock"
        session.commit()
    
    # Analytics query
    with router.analytics() as session:
        result = session.execute(
            text("""
                SELECT COUNT(*) FROM analytics.events 
                WHERE tenant_id = :tenant_id 
                AND event_type = 'product_view'
            """),
            {"tenant_id": tenant_id}
        )
        view_count = result.scalar()
    
    return {"updated": len(low_stock), "views": view_count}


# ============= Pattern 6: Cross-Tenant Reporting (Admin) =============

def generate_cross_tenant_report(admin_tenant_ids: List[str]):
    """
    Analytics query across multiple tenants.
    Uses analytics database for heavy computation.
    """
    results = []
    
    # Use analytics node
    with cluster_manager.routed_session("analytics") as session:
        for tenant_id in admin_tenant_ids:
            result = session.execute(
                text("""
                    SELECT 
                        tenant_id,
                        COUNT(*) as order_count,
                        SUM(grand_total) as total_revenue
                    FROM orders.orders
                    WHERE tenant_id = :tenant_id
                    AND created_at > NOW() - INTERVAL '30 days'
                    GROUP BY tenant_id
                """),
                {"tenant_id": tenant_id}
            )
            results.extend(result.fetchall())
    
    return results


# ============= Pattern 7: Forced Node Selection (Emergency) =============

def emergency_data_recovery(tenant_id: str, target_node: str = "primary"):
    """
    Force connection to specific node for emergency operations.
    """
    with cluster_manager.routed_session(
        operation="write",
        tenant_id=tenant_id,
        force_node=target_node
    ) as session:
        # Perform critical operation
        pass


# ============= Pattern 8: Circuit Breaker Handling =============

def resilient_product_search(tenant_id: str, query: str):
    """
    Handle potential database failures gracefully.
    """
    try:
        with cluster_manager.routed_session("read", tenant_id) as session:
            return session.query(Product).filter(
                Product.name.ilike(f"%{query}%")
            ).all()
    except OperationalError:
        # Circuit breaker likely opened
        # Return cached results or queue for retry
        return get_cached_search_results(tenant_id, query)


# ============= Pattern 9: Bulk Operations with Batching =============

def bulk_update_products(tenant_id: str, updates: List[dict]):
    """
    Efficient bulk updates with proper session handling.
    """
    with cluster_manager.routed_session("write", tenant_id) as session:
        batch_size = 100
        for i in range(0, len(updates), batch_size):
            batch = updates[i:i + batch_size]
            
            for update in batch:
                session.query(Product).filter(
                    Product.id == update["id"]
                ).update(update["data"])
            
            # Commit per batch
            session.commit()


# ============= Pattern 10: Health-Aware Service =============

class HealthAwareInventoryService:
    """
    Service that adapts behavior based on database health.
    """
    
    def __init__(self, tenant_id: str):
        self.tenant_id = tenant_id
        self.router = with_tenant_routing(tenant_id)
    
    def get_inventory(self):
        """Get inventory with health-aware fallback."""
        health = cluster_manager.get_cluster_health()
        
        # If replicas are unhealthy, read from primary
        replicas_healthy = any(
            n["healthy"] for name, n in health["nodes"].items() 
            if "replica" in name
        )
        
        with self.router.read(prefer_replica=replicas_healthy) as session:
            return session.query(Product).all()
    
    def update_stock(self, product_id: str, quantity: int):
        """Stock update with circuit breaker awareness."""
        try:
            with self.router.write() as session:
                product = session.query(Product).get(product_id)
                product.stock_quantity = quantity
                session.commit()
        except OperationalError:
            # Queue for async processing
            queue_stock_update(self.tenant_id, product_id, quantity)
            raise HTTPException(
                status_code=503,
                detail="Database temporarily unavailable. Update queued."
            )


# ============= Environment Configuration Example =============

"""
.env file for Enterprise Multi-Database Setup:

# Primary database (writes)
DATABASE_URL=postgresql://user:pass@primary.db:5432/smokeshop
DB_PRIMARY_URL=postgresql://user:pass@primary.db:5432/smokeshop

# Read replicas
DB_REPLICA_1_URL=postgresql://user:pass@replica1.db:5432/smokeshop
DB_REPLICA_2_URL=postgresql://user:pass@replica2.db:5432/smokeshop

# Analytics database
DB_ANALYTICS_URL=postgresql://user:pass@analytics.db:5432/smokeshop_analytics

# Multi-tenancy mode
MULTI_TENANT_MODE=hybrid  # schema, database, hybrid, shard

# Sharding
SHARD_COUNT=4

# Failover
FAILOVER_ENABLED=true
HEALTH_CHECK_INTERVAL=30

# Connection pooling
POOL_SIZE_PRIMARY=20
POOL_SIZE_REPLICA=30
POOL_SIZE_ANALYTICS=10
"""
