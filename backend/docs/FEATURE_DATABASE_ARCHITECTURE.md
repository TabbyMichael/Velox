# Feature Database Architecture
## Database-per-Feature Design

---

## Architecture Overview

Each feature has its own dedicated PostgreSQL database:

```
┌────────────────────────────────────────────────────────────────┐
│                    Feature Database Cluster                     │
├────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐          │
│  │   auth_db    │  │ checkout_db  │  │ integration_db│          │
│  │   :5432      │  │   :5433      │  │   :5434      │          │
│  ├──────────────┤  ├──────────────┤  ├──────────────┤          │
│  │ • users      │  │ • carts      │  │ • webhooks   │          │
│  │ • sessions   │  │ • payments   │  │ • api_logs   │          │
│  │ • roles      │  │ • discounts  │  │ • sync_jobs  │          │
│  └──────────────┘  └──────────────┘  └──────────────┘          │
│                                                                 │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐          │
│  │ inventory_db │  │  orders_db   │  │ performance_db│          │
│  │   :5435      │  │   :5436      │  │   :5437      │          │
│  ├──────────────┤  ├──────────────┤  ├──────────────┤          │
│  │ • warehouses │  │ • orders     │  │ • events     │          │
│  │ • stock      │  │ • items      │  │ • metrics    │          │
│  │ • movements  │  │ • shipments  │  │ • alerts     │          │
│  └──────────────┘  └──────────────┘  └──────────────┘          │
│                                                                 │
│  ┌──────────────┐                                               │
│  │  products_db │                                               │
│  │   :5438      │                                               │
│  ├──────────────┤                                               │
│  │ • products   │                                               │
│  │ • categories │                                               │
│  │ • variants   │                                               │
│  └──────────────┘                                               │
│                                                                 │
└────────────────────────────────────────────────────────────────┘
```

---

## Feature Databases

### 1. Auth Database (`auth_db`)
**Purpose**: User management, authentication, authorization

**Tables**:
- `users` - User accounts
- `sessions` - JWT refresh tokens
- `roles` - RBAC roles
- `user_roles` - Role assignments
- `login_attempts` - Security audit

**Use Case**: Store user credentials, manage sessions, handle RBAC

### 2. Checkout Database (`checkout_db`)
**Purpose**: Shopping cart, payments, checkout flow

**Tables**:
- `carts` - Shopping carts
- `cart_items` - Cart contents
- `checkout_sessions` - Payment processing
- `payments` - Payment records
- `discounts` - Coupons/promos
- `applied_discounts` - Discount usage

**Use Case**: Handle cart operations, process payments, apply discounts

### 3. Integration Database (`integration_db`)
**Purpose**: Third-party integrations, webhooks, sync

**Tables**:
- `webhooks` - Webhook configs
- `webhook_deliveries` - Delivery logs
- `external_apis` - API integrations
- `api_call_logs` - API usage
- `sync_jobs` - Data sync jobs

**Use Case**: External API management, webhook handling, data synchronization

### 4. Inventory Database (`inventory_db`)
**Purpose**: Stock management, warehouses, supply chain

**Tables**:
- `warehouses` - Warehouse locations
- `inventory` - Stock levels
- `stock_movements` - Stock ledger
- `suppliers` - Supplier directory
- `purchase_orders` - POs
- `purchase_order_items` - PO line items

**Use Case**: Track inventory, manage warehouses, handle purchase orders

### 5. Orders Database (`orders_db`)
**Purpose**: Order management, fulfillment, shipping

**Tables**:
- `orders` - Order headers
- `order_items` - Line items
- `order_status_history` - Status changes
- `shipments` - Shipping records
- `shipment_items` - Shipped items
- `refunds` - Refund processing

**Use Case**: Process orders, track fulfillment, handle returns

### 6. Performance Database (`performance_db`)
**Purpose**: Analytics, metrics, monitoring

**Tables**:
- `events` - Time-series events
- `daily_metrics` - Aggregated stats
- `api_metrics` - API performance
- `query_metrics` - Query performance
- `alert_rules` - Alert configs
- `alert_history` - Alert log

**Use Case**: Analytics, performance monitoring, alerting

### 7. Products Database (`products_db`)
**Purpose**: Product catalog, categories, attributes

**Tables**:
- `categories` - Product categories
- `products` - Product catalog
- `product_variants` - SKU variants
- `product_options` - Configurable options
- `product_categories` - Category mapping
- `collections` - Product collections
- `collection_products` - Collection items
- `product_reviews` - Customer reviews

**Use Case**: Manage product catalog, categories, reviews

---

## Cross-Database Queries

### Foreign Data Wrapper (FDW)

PostgreSQL FDW enables querying across databases:

```sql
-- Query products from orders database
SELECT * FROM products_db.public.products 
WHERE id = 'product-uuid';

-- Join orders with products
SELECT 
    o.id as order_id,
    o.total,
    p.name as product_name,
    p.price
FROM orders o
JOIN products_db.public.products p ON o.product_id = p.id;
```

### Programmatic Cross-DB Queries

```python
from app.db.feature_router import cross_feature_query

# Get order with product details
order = cross_feature_query.get_order_with_product_details("order-123")

# Check inventory for order
inventory = cross_feature_query.get_inventory_for_order("order-123")
```

### Multi-Database Transactions

```python
from app.db.feature_router import feature_db_router, FeatureDB

with feature_db_router.multi_feature_session([FeatureDB.ORDERS, FeatureDB.INVENTORY]) as sessions:
    # Create order
    sessions['orders'].execute("INSERT INTO orders ...")
    
    # Update inventory
    sessions['inventory'].execute("UPDATE inventory SET quantity = quantity - 1 ...")
    
    # Both commit together or rollback together
```

---

## API Endpoints

### Management
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/admin/feature-databases/health` | GET | Check all database health |
| `/admin/feature-databases/initialize` | POST | Initialize all databases |
| `/admin/feature-databases/list` | GET | List all databases |
| `/admin/feature-databases/stats` | GET | Database statistics |

### Operations
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/admin/feature-databases/query/{feature}` | POST | Execute query |
| `/admin/feature-databases/cross-query` | POST | Cross-database query |
| `/admin/feature-databases/{feature}/tables` | GET | List tables |
| `/admin/feature-databases/{feature}/setup-fdw` | POST | Setup FDW |

### Cross-Feature
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/admin/feature-databases/cross-feature/order-with-products/{id}` | GET | Order + products |
| `/admin/feature-databases/cross-feature/inventory-for-order/{id}` | GET | Check inventory |

---

## CLI Commands

```bash
# Initialize all databases
python -m app.cli.feature_db init

# Check status
python -m app.cli.feature_db status

# Query a database
python -m app.cli.feature_db query orders --sql "SELECT * FROM orders LIMIT 5"

# Cross-database query
python -m app.cli.feature_db cross-query orders products --sql "SELECT * FROM products_db.public.products"

# Setup FDW
python -m app.cli.feature_db setup-fdw

# Show statistics
python -m app.cli.feature_db stats

# List databases and tables
python -m app.cli.feature_db list
```

---

## Environment Variables

```bash
# Feature Database URLs
AUTH_DATABASE_URL=postgresql://user:pass@localhost:5432/auth_db
CHECKOUT_DATABASE_URL=postgresql://user:pass@localhost:5432/checkout_db
INTEGRATION_DATABASE_URL=postgresql://user:pass@localhost:5432/integration_db
INVENTORY_DATABASE_URL=postgresql://user:pass@localhost:5432/inventory_db
ORDERS_DATABASE_URL=postgresql://user:pass@localhost:5432/orders_db
PERFORMANCE_DATABASE_URL=postgresql://user:pass@localhost:5432/performance_db
PRODUCTS_DATABASE_URL=postgresql://user:pass@localhost:5432/products_db

# Cross-database config
ENABLE_FDW=true
ENABLE_DISTRIBUTED_TRANSACTIONS=true

# Pool settings
POOL_SIZE=10
MAX_OVERFLOW=20
```

---

## Docker Compose

```bash
# Start all 7 databases
docker-compose -f docker-compose.feature-databases.yml up -d

# Access points:
# - API: http://localhost:8000
# - PgAdmin: http://localhost:5050
# - Auth DB: localhost:5432
# - Checkout DB: localhost:5433
# - Integration DB: localhost:5434
# - Inventory DB: localhost:5435
# - Orders DB: localhost:5436
# - Performance DB: localhost:5437
# - Products DB: localhost:5438
```

---

## Benefits

1. **Isolation**: Each feature is completely isolated
2. **Scaling**: Scale databases independently
3. **Performance**: Queries don't compete across features
4. **Maintenance**: Update one database without affecting others
5. **Security**: Separate access controls per feature
6. **Technology**: Use different PostgreSQL versions per feature

---

## Migration from Single Database

```python
from app.utils.data_migration import migrate_single_to_multi_tenant

# Migrate data to feature databases
report = migrate_single_to_multi_tenant(
    source_database_url="postgresql://localhost/smokeshop",
    tenant_id="tenant-123",
    tenant_slug="my-store"
)
```

---

## Best Practices

1. **Use FDW for reads** across databases
2. **Use multi-db transactions** for writes
3. **Cache frequently accessed** cross-db data
4. **Monitor connection pools** per database
5. **Backup each database** independently

---

**Version**: 3.0.0-feature-db
