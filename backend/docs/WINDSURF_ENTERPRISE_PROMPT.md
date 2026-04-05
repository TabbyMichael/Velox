# Smokeshop Enterprise Database - Windsurf Optimized Prompt

## Context
You are a Senior Full-Stack Engineer architecting a multi-tenant PostgreSQL database for a smokeshop e-commerce platform. This is enterprise software requiring strict data isolation, audit compliance, and horizontal scalability.

## Architecture Overview
```
smokeshop (database)
├── core          - tenants, users, auth, audit_logs (partitioned)
├── inventory     - products, categories, stock_movements (RLS secured)
├── orders        - carts, orders, order_items (workflow managed)
├── payments      - transactions, refunds, payment_methods (PCI considerations)
└── analytics     - events, daily_metrics (time-series optimized)
```

## Enterprise Requirements
- Multi-tenancy with Row Level Security (RLS)
- Immutable audit logging for compliance
- Partitioned tables for time-series data (events, audit_logs)
- Connection pooling (PgBouncer ready)
- BRIN indexes for high-volume analytics
- Full-text search (GIN indexes)
- Soft deletes with partial indexes
- Financial precision (DECIMAL, not FLOAT)

## Schema Files Location
`backend/app/db/enterprise_schema.py` - Contains complete SQL definitions

## Critical Implementation Notes

### 1. Tenant Context Setup
```python
# Every DB session MUST set tenant context for RLS
def set_tenant_session(db: Session, tenant_id: UUID):
    db.execute(text("SELECT core.set_tenant_context(:tenant_id)"), {"tenant_id": tenant_id})
    return db
```

### 2. Connection Pool Configuration (session.py)
```python
engine = create_engine(
    DATABASE_URL,
    poolclass=QueuePool,
    pool_size=20,          # Base for multi-tenant
    max_overflow=40,       # Burst capacity
    pool_pre_ping=True,
    pool_recycle=1800,
    pool_timeout=30,
    connect_args={
        "options": "-c statement_timeout=30s -c lock_timeout=10s"
    }
)
```

### 3. Migration Strategy
```bash
# 1. Create schemas first
alembic revision -m "create enterprise schemas"

# 2. Core tables (tenants, users)
alembic revision -m "add core tables"

# 3. Inventory schema
alembic revision -m "add inventory schema"

# 4. Orders schema  
alembic revision -m "add orders schema"

# 5. Payments schema (requires orders)
alembic revision -m "add payments schema"

# 6. Analytics (last, depends on all)
alembic revision -m "add analytics schema"

# Apply
alembic upgrade head
```

### 4. Model Relationships (Cross-Schema)
```python
# In inventory/models.py
from sqlalchemy import Column, ForeignKey
from sqlalchemy.orm import relationship

class Product(Base):
    __tablename__ = "products"
    __table_args__ = {"schema": "inventory"}
    
    id = Column(UUID, primary_key=True)
    tenant_id = Column(UUID, ForeignKey("core.tenants.id"))
    category_id = Column(UUID, ForeignKey("inventory.categories.id"))
    
    # Cross-schema relationships use string refs
    category = relationship("Category", back_populates="products")
    order_items = relationship("orders.OrderItem", back_populates="product")
```

### 5. Query Patterns

#### Tenant-Isolated Product List
```python
# Automatic RLS filtering via set_tenant_context()
def get_products(db: Session, tenant_id: UUID):
    set_tenant_session(db, tenant_id)
    return db.query(Product).filter(
        Product.deleted_at.is_(None),
        Product.status == "active"
    ).all()
```

#### Low Stock Report (Across Categories)
```sql
-- Uses partial index idx_products_low_stock
SELECT p.sku, p.name, p.stock_quantity, p.reorder_point
FROM inventory.products p
WHERE p.tenant_id = core.current_tenant()
  AND p.stock_quantity <= p.reorder_point
  AND p.deleted_at IS NULL;
```

#### Order Analytics with Time-Series
```sql
-- Uses BRIN index for efficient date filtering
SELECT 
    DATE_TRUNC('day', o.created_at) as day,
    COUNT(*) as orders,
    SUM(o.grand_total) as revenue
FROM orders.orders o
WHERE o.tenant_id = core.current_tenant()
  AND o.created_at >= NOW() - INTERVAL '30 days'
GROUP BY 1
ORDER BY 1 DESC;
```

### 6. CRUD Operations with Audit
```python
def create_product(db: Session, tenant_id: UUID, product_data: dict):
    set_tenant_session(db, tenant_id)
    
    # Start transaction
    try:
        product = Product(**product_data, tenant_id=tenant_id)
        db.add(product)
        db.flush()
        
        # Create stock movement (initial stock)
        if product_data.get('initial_stock', 0) > 0:
            movement = StockMovement(
                tenant_id=tenant_id,
                product_id=product.id,
                movement_type='purchase',
                quantity=product_data['initial_stock'],
                unit_cost=product_data.get('cost_price', 0)
            )
            db.add(movement)
        
        db.commit()
        db.refresh(product)
        return product
    except Exception:
        db.rollback()
        raise
```

### 7. Soft Delete Pattern
```python
def soft_delete_product(db: Session, tenant_id: UUID, product_id: UUID):
    set_tenant_session(db, tenant_id)
    
    product = db.query(Product).filter(
        Product.id == product_id,
        Product.deleted_at.is_(None)
    ).first()
    
    if product:
        product.deleted_at = datetime.utcnow()
        product.status = "archived"
        db.commit()
        return True
    return False
```

## Query Optimization Guidelines

1. **Always include tenant_id in WHERE clauses** (even with RLS, helps planner)
2. **Use partial indexes for soft-deleted data** (`WHERE deleted_at IS NULL`)
3. **Partition time-series tables monthly** (events, audit_logs, transactions)
4. **Use BRIN for append-only time-series**, B-tree for random access
5. **Materialized views for analytics aggregates** (refresh nightly)

## Security Checklist

- [ ] RLS policies enabled on all tenant tables
- [ ] tenant_id set in session context before queries
- [ ] No cross-tenant data leakage in JOINs
- [ ] Audit logging enabled for financial tables
- [ ] Soft deletes prevent data loss
- [ ] Connection pool size appropriate for tenant count
- [ ] Statement timeouts prevent runaway queries
- [ ] Prepared statements for user input (SQL injection prevention)

## High-Risk Queries Requiring EXPLAIN ANALYZE

1. **Product search with full-text** - GIN index effectiveness
2. **Order history with pagination** - Large offset performance
3. **Inventory valuation with stock movements** - Aggregate over time-series

## Monitoring Queries

```sql
-- Active tenant connections
SELECT count(*), usename, application_name 
FROM pg_stat_activity 
WHERE datname = 'smokeshop' 
GROUP BY 2, 3;

-- Table bloat (vacuum health)
SELECT schemaname, relname, n_dead_tup, n_live_tup,
       round(n_dead_tup::numeric/nullif(n_live_tup,0)*100, 2) as dead_pct
FROM pg_stat_user_tables 
WHERE n_dead_tup > 1000
ORDER BY n_dead_tup DESC;

-- Slow queries (requires pg_stat_statements)
SELECT query, calls, mean_time, total_time 
FROM pg_stat_statements 
ORDER BY total_time DESC 
LIMIT 10;
```

## Disaster Recovery

1. **Streaming replication** to standby (synchronous for payments)
2. **Point-in-time recovery** with WAL archiving
3. **Cross-region backup** (daily pg_dump + continuous WAL)
4. **Tenant-level export** for GDPR/data portability

---

When implementing features:
1. Set tenant context FIRST
2. Use schema-qualified table names in raw SQL
3. Enable audit triggers on financial tables
4. Test with EXPLAIN ANALYZE for >100ms queries
5. Add retry logic for lock timeouts (10s max)
