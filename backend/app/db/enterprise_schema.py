"""
Enterprise Smokeshop Database Architecture
============================================

Multi-schema PostgreSQL design for enterprise SaaS deployment.
Each schema = logical database module with isolated permissions.

Architecture Overview:
---------------------
┌─────────────────────────────────────────────────────────────┐
│                    Database: smokeshop                       │
├─────────────────────────────────────────────────────────────┤
│  core          │ users, tenants, auth, audit                 │
│  inventory     │ products, categories, stock, suppliers      │
│  orders        │ orders, order_items, carts, shipping        │
│  payments      │ transactions, refunds, payment_methods      │
│  analytics     │ events, metrics, reports, aggregations      │
└─────────────────────────────────────────────────────────────┘

Enterprise Features:
-------------------
- Row Level Security (RLS) for tenant isolation
- Connection pooling (PgBouncer ready)
- Partitioned tables for time-series data
- Audit logging triggers
- Foreign Data Wrappers for cross-schema queries
- Optimized indexes for high throughput
"""

# Schema definitions for SQLAlchemy/Alembic integration

CORE_SCHEMA = """
-- Core Schema: Authentication, Authorization, Audit
CREATE SCHEMA IF NOT EXISTS core;

-- Tenants table for multi-tenancy
CREATE TABLE IF NOT EXISTS core.tenants (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    slug VARCHAR(50) UNIQUE NOT NULL,  -- e.g., 'main-store', 'franchise-1'
    name VARCHAR(200) NOT NULL,
    plan VARCHAR(20) DEFAULT 'basic' CHECK (plan IN ('basic', 'pro', 'enterprise')),
    status VARCHAR(20) DEFAULT 'active' CHECK (status IN ('active', 'suspended', 'cancelled')),
    settings JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    deleted_at TIMESTAMPTZ
);

-- Users with tenant isolation
CREATE TABLE IF NOT EXISTS core.users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES core.tenants(id) ON DELETE CASCADE,
    email VARCHAR(255) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    first_name VARCHAR(100),
    last_name VARCHAR(100),
    role VARCHAR(50) DEFAULT 'customer' CHECK (role IN ('admin', 'staff', 'customer')),
    email_verified BOOLEAN DEFAULT FALSE,
    age_verified BOOLEAN DEFAULT FALSE,
    last_login_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    deleted_at TIMESTAMPTZ,
    CONSTRAINT unique_email_per_tenant UNIQUE (tenant_id, email)
);

-- Audit log for compliance
CREATE TABLE IF NOT EXISTS core.audit_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID REFERENCES core.tenants(id) ON DELETE SET NULL,
    user_id UUID REFERENCES core.users(id) ON DELETE SET NULL,
    table_name VARCHAR(100) NOT NULL,
    record_id UUID NOT NULL,
    action VARCHAR(20) NOT NULL CHECK (action IN ('INSERT', 'UPDATE', 'DELETE')),
    old_data JSONB,
    new_data JSONB,
    ip_address INET,
    user_agent TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
) PARTITION BY RANGE (created_at);

-- Create monthly partitions for audit_logs
CREATE TABLE IF NOT EXISTS core.audit_logs_2024_01 PARTITION OF core.audit_logs
    FOR VALUES FROM ('2024-01-01') TO ('2024-02-01');
CREATE TABLE IF NOT EXISTS core.audit_logs_2024_02 PARTITION OF core.audit_logs
    FOR VALUES FROM ('2024-02-01') TO ('2024-03-01');

-- Indexes
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_audit_logs_tenant_created 
    ON core.audit_logs(tenant_id, created_at DESC);
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_users_tenant_email 
    ON core.users(tenant_id, email) WHERE deleted_at IS NULL;
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_tenants_slug 
    ON core.tenants(slug) WHERE deleted_at IS NULL;

-- Enable RLS
ALTER TABLE core.tenants ENABLE ROW LEVEL SECURITY;
ALTER TABLE core.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE core.audit_logs ENABLE ROW LEVEL SECURITY;

-- RLS Policies
CREATE POLICY tenant_isolation ON core.users
    USING (tenant_id = current_setting('app.current_tenant_id', true)::UUID);

CREATE POLICY tenant_isolation_audit ON core.audit_logs
    USING (tenant_id = current_setting('app.current_tenant_id', true)::UUID);
"""

INVENTORY_SCHEMA = """
-- Inventory Schema: Products, Categories, Stock Management
CREATE SCHEMA IF NOT EXISTS inventory;

-- Categories with hierarchical support
CREATE TABLE IF NOT EXISTS inventory.categories (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES core.tenants(id) ON DELETE CASCADE,
    parent_id UUID REFERENCES inventory.categories(id) ON DELETE SET NULL,
    name VARCHAR(200) NOT NULL,
    slug VARCHAR(200) UNIQUE NOT NULL,
    description TEXT,
    image_url VARCHAR(500),
    sort_order INTEGER DEFAULT 0,
    is_active BOOLEAN DEFAULT TRUE,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    deleted_at TIMESTAMPTZ,
    CONSTRAINT unique_category_slug_per_tenant UNIQUE (tenant_id, slug)
);

-- Products with full inventory tracking
CREATE TABLE IF NOT EXISTS inventory.products (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES core.tenants(id) ON DELETE CASCADE,
    category_id UUID REFERENCES inventory.categories(id) ON DELETE SET NULL,
    sku VARCHAR(50) NOT NULL,
    name VARCHAR(200) NOT NULL,
    description TEXT,
    
    -- Pricing (Decimal precision for financial accuracy)
    price DECIMAL(10,2) NOT NULL CHECK (price >= 0),
    cost_price DECIMAL(10,2) CHECK (cost_price >= 0),
    compare_at_price DECIMAL(10,2) CHECK (compare_at_price >= 0),
    
    -- Inventory tracking
    stock_quantity INTEGER DEFAULT 0 CHECK (stock_quantity >= 0),
    reserved_quantity INTEGER DEFAULT 0 CHECK (reserved_quantity >= 0),
    reorder_point INTEGER DEFAULT 10,
    reorder_quantity INTEGER DEFAULT 50,
    
    -- Product attributes
    status VARCHAR(20) DEFAULT 'active' CHECK (status IN ('active', 'draft', 'archived')),
    product_type VARCHAR(50) DEFAULT 'physical' CHECK (product_type IN ('physical', 'digital', 'service')),
    weight_g DECIMAL(10,3),
    dimensions_cm JSONB,  -- {"l": 10, "w": 5, "h": 3}
    
    -- SEO/Marketing
    slug VARCHAR(200) NOT NULL,
    meta_title VARCHAR(300),
    meta_description TEXT,
    tags TEXT[],
    
    -- Compliance (smokeshop specific)
    requires_age_verification BOOLEAN DEFAULT TRUE,
    age_limit INTEGER DEFAULT 21,
    
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    deleted_at TIMESTAMPTZ,
    
    CONSTRAINT unique_sku_per_tenant UNIQUE (tenant_id, sku),
    CONSTRAINT unique_slug_per_tenant UNIQUE (tenant_id, slug)
);

-- Stock movements (immutable ledger)
CREATE TABLE IF NOT EXISTS inventory.stock_movements (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES core.tenants(id) ON DELETE CASCADE,
    product_id UUID NOT NULL REFERENCES inventory.products(id) ON DELETE CASCADE,
    movement_type VARCHAR(20) NOT NULL CHECK (movement_type IN ('purchase', 'sale', 'adjustment', 'return', 'transfer')),
    quantity INTEGER NOT NULL,  -- positive = in, negative = out
    unit_cost DECIMAL(10,2),
    reference_type VARCHAR(50),  -- 'order', 'purchase_order', 'manual'
    reference_id UUID,
    notes TEXT,
    created_by UUID REFERENCES core.users(id),
    created_at TIMESTAMPTZ DEFAULT NOW()
) PARTITION BY RANGE (created_at);

-- Indexes for performance
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_products_tenant_status 
    ON inventory.products(tenant_id, status) WHERE deleted_at IS NULL;
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_products_tenant_category 
    ON inventory.products(tenant_id, category_id) WHERE deleted_at IS NULL;
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_products_low_stock 
    ON inventory.products(tenant_id, stock_quantity, reorder_point) 
    WHERE stock_quantity <= reorder_point;
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_stock_movements_product_date 
    ON inventory.stock_movements(product_id, created_at DESC);

-- Full-text search index
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_products_search 
    ON inventory.products USING GIN(to_tsvector('english', name || ' ' || COALESCE(description, '')));

-- RLS
ALTER TABLE inventory.categories ENABLE ROW LEVEL SECURITY;
ALTER TABLE inventory.products ENABLE ROW LEVEL SECURITY;
ALTER TABLE inventory.stock_movements ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation_products ON inventory.products
    USING (tenant_id = current_setting('app.current_tenant_id', true)::UUID);
CREATE POLICY tenant_isolation_categories ON inventory.categories
    USING (tenant_id = current_setting('app.current_tenant_id', true)::UUID);
CREATE POLICY tenant_isolation_stock ON inventory.stock_movements
    USING (tenant_id = current_setting('app.current_tenant_id', true)::UUID);

-- Trigger function for stock reservation
CREATE OR REPLACE FUNCTION inventory.reserve_stock()
RETURNS TRIGGER AS $$
BEGIN
    UPDATE inventory.products 
    SET reserved_quantity = reserved_quantity + NEW.quantity,
        stock_quantity = stock_quantity - NEW.quantity
    WHERE id = NEW.product_id 
    AND stock_quantity >= NEW.quantity;
    
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Insufficient stock for product %', NEW.product_id;
    END IF;
    
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
"""

ORDERS_SCHEMA = """
-- Orders Schema: Order management, cart, shipping
CREATE SCHEMA IF NOT EXISTS orders;

-- Carts (active shopping sessions)
CREATE TABLE IF NOT EXISTS orders.carts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES core.tenants(id) ON DELETE CASCADE,
    user_id UUID REFERENCES core.users(id) ON DELETE SET NULL,
    session_id VARCHAR(100),  -- for guest carts
    status VARCHAR(20) DEFAULT 'active' CHECK (status IN ('active', 'converted', 'abandoned')),
    expires_at TIMESTAMPTZ DEFAULT NOW() + INTERVAL '7 days',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Cart items
CREATE TABLE IF NOT EXISTS orders.cart_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    cart_id UUID NOT NULL REFERENCES orders.carts(id) ON DELETE CASCADE,
    product_id UUID NOT NULL REFERENCES inventory.products(id) ON DELETE CASCADE,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price DECIMAL(10,2) NOT NULL,
    added_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(cart_id, product_id)
);

-- Orders
CREATE TABLE IF NOT EXISTS orders.orders (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES core.tenants(id) ON DELETE CASCADE,
    user_id UUID REFERENCES core.users(id) ON DELETE SET NULL,
    
    -- Order identifiers
    order_number VARCHAR(50) UNIQUE NOT NULL,
    cart_id UUID REFERENCES orders.carts(id),
    
    -- Status workflow
    status VARCHAR(20) DEFAULT 'pending' CHECK (status IN (
        'pending', 'confirmed', 'processing', 'shipped', 
        'delivered', 'cancelled', 'refunded'
    )),
    payment_status VARCHAR(20) DEFAULT 'pending' CHECK (payment_status IN (
        'pending', 'authorized', 'captured', 'failed', 'refunded', 'partially_refunded'
    )),
    fulfillment_status VARCHAR(20) DEFAULT 'unfulfilled' CHECK (fulfillment_status IN (
        'unfulfilled', 'partial', 'fulfilled'
    )),
    
    -- Financial
    subtotal DECIMAL(10,2) NOT NULL DEFAULT 0,
    tax_total DECIMAL(10,2) NOT NULL DEFAULT 0,
    shipping_total DECIMAL(10,2) NOT NULL DEFAULT 0,
    discount_total DECIMAL(10,2) NOT NULL DEFAULT 0,
    grand_total DECIMAL(10,2) NOT NULL DEFAULT 0,
    currency VARCHAR(3) DEFAULT 'USD',
    
    -- Shipping
    shipping_address JSONB NOT NULL,
    shipping_method VARCHAR(50),
    tracking_number VARCHAR(100),
    shipped_at TIMESTAMPTZ,
    delivered_at TIMESTAMPTZ,
    
    -- Customer
    customer_email VARCHAR(255) NOT NULL,
    customer_phone VARCHAR(20),
    billing_address JSONB,
    
    -- Metadata
    notes TEXT,
    internal_notes TEXT,
    metadata JSONB DEFAULT '{}',
    
    -- Timestamps
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    cancelled_at TIMESTAMPTZ,
    cancelled_reason TEXT
) PARTITION BY RANGE (created_at);

-- Order items (immutable)
CREATE TABLE IF NOT EXISTS orders.order_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES core.tenants(id) ON DELETE CASCADE,
    order_id UUID NOT NULL REFERENCES orders.orders(id) ON DELETE CASCADE,
    product_id UUID REFERENCES inventory.products(id) ON DELETE SET NULL,
    
    -- Snapshot data (denormalized for historical accuracy)
    sku VARCHAR(50) NOT NULL,
    product_name VARCHAR(200) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price DECIMAL(10,2) NOT NULL,
    tax_amount DECIMAL(10,2) DEFAULT 0,
    discount_amount DECIMAL(10,2) DEFAULT 0,
    total DECIMAL(10,2) NOT NULL,
    
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Indexes
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_orders_tenant_status_date 
    ON orders.orders(tenant_id, status, created_at DESC);
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_orders_tenant_user 
    ON orders.orders(tenant_id, user_id, created_at DESC);
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_orders_order_number 
    ON orders.orders(order_number);
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_order_items_order 
    ON orders.order_items(order_id);

-- RLS
ALTER TABLE orders.carts ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders.cart_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders.orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders.order_items ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation_orders ON orders.orders
    USING (tenant_id = current_setting('app.current_tenant_id', true)::UUID);
CREATE POLICY tenant_isolation_order_items ON orders.order_items
    USING (tenant_id = current_setting('app.current_tenant_id', true)::UUID);

-- Order number generation trigger
CREATE OR REPLACE FUNCTION orders.generate_order_number()
RETURNS TRIGGER AS $$
DECLARE
    year_str VARCHAR(2);
    sequence_num INTEGER;
BEGIN
    year_str := RIGHT(EXTRACT(YEAR FROM NEW.created_at)::TEXT, 2);
    
    -- Get next sequence for tenant/year
    SELECT COALESCE(MAX(SUBSTRING(order_number FROM 9)::INTEGER), 0) + 1
    INTO sequence_num
    FROM orders.orders
    WHERE tenant_id = NEW.tenant_id
    AND order_number LIKE 'ORD-' || year_str || '%';
    
    NEW.order_number := 'ORD-' || year_str || '-' || LPAD(sequence_num::TEXT, 6, '0');
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER set_order_number
    BEFORE INSERT ON orders.orders
    FOR EACH ROW
    EXECUTE FUNCTION orders.generate_order_number();
"""

PAYMENTS_SCHEMA = """
-- Payments Schema: Transactions, refunds, payment methods
CREATE SCHEMA IF NOT EXISTS payments;

-- Payment methods available per tenant
CREATE TABLE IF NOT EXISTS payments.payment_methods (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES core.tenants(id) ON DELETE CASCADE,
    code VARCHAR(50) NOT NULL,  -- 'stripe', 'paypal', 'cash'
    name VARCHAR(100) NOT NULL,
    provider VARCHAR(50) NOT NULL,
    is_active BOOLEAN DEFAULT TRUE,
    is_default BOOLEAN DEFAULT FALSE,
    config JSONB DEFAULT '{}',  -- encrypted API keys, settings
    processing_fee_percent DECIMAL(5,2) DEFAULT 0,
    processing_fee_fixed DECIMAL(10,2) DEFAULT 0,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    CONSTRAINT unique_code_per_tenant UNIQUE (tenant_id, code)
);

-- Transactions (immutable financial records)
CREATE TABLE IF NOT EXISTS payments.transactions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES core.tenants(id) ON DELETE CASCADE,
    order_id UUID REFERENCES orders.orders(id) ON DELETE SET NULL,
    user_id UUID REFERENCES core.users(id) ON DELETE SET NULL,
    
    -- Transaction details
    transaction_type VARCHAR(20) NOT NULL CHECK (transaction_type IN ('charge', 'refund', 'authorization', 'capture')),
    status VARCHAR(20) NOT NULL CHECK (status IN ('pending', 'completed', 'failed', 'cancelled')),
    
    -- Amounts
    amount DECIMAL(10,2) NOT NULL,
    currency VARCHAR(3) DEFAULT 'USD',
    fee_amount DECIMAL(10,2) DEFAULT 0,
    net_amount DECIMAL(10,2) GENERATED ALWAYS AS (amount - fee_amount) STORED,
    
    -- Payment method
    payment_method_id UUID REFERENCES payments.payment_methods(id),
    payment_method_type VARCHAR(50),  -- 'credit_card', 'debit_card', 'cash'
    payment_last4 VARCHAR(4),
    payment_brand VARCHAR(50),  -- 'visa', 'mastercard'
    
    -- External references
    external_id VARCHAR(255),  -- Stripe charge ID, etc.
    external_metadata JSONB DEFAULT '{}',
    
    -- Error handling
    error_code VARCHAR(100),
    error_message TEXT,
    retry_count INTEGER DEFAULT 0,
    
    -- Metadata
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    processed_at TIMESTAMPTZ,
    settled_at TIMESTAMPTZ
) PARTITION BY RANGE (created_at);

-- Refunds
CREATE TABLE IF NOT EXISTS payments.refunds (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES core.tenants(id) ON DELETE CASCADE,
    transaction_id UUID NOT NULL REFERENCES payments.transactions(id),
    order_id UUID REFERENCES orders.orders(id),
    
    amount DECIMAL(10,2) NOT NULL,
    reason VARCHAR(50) CHECK (reason IN ('customer_request', 'duplicate', 'fraud', 'product_defect', 'other')),
    notes TEXT,
    status VARCHAR(20) DEFAULT 'pending' CHECK (status IN ('pending', 'completed', 'failed')),
    
    external_id VARCHAR(255),
    created_by UUID REFERENCES core.users(id),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    processed_at TIMESTAMPTZ
);

-- Indexes
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_transactions_tenant_date 
    ON payments.transactions(tenant_id, created_at DESC);
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_transactions_order 
    ON payments.transactions(order_id);
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_transactions_external 
    ON payments.transactions(external_id) WHERE external_id IS NOT NULL;
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_refunds_transaction 
    ON payments.refunds(transaction_id);

-- RLS
ALTER TABLE payments.payment_methods ENABLE ROW LEVEL SECURITY;
ALTER TABLE payments.transactions ENABLE ROW LEVEL SECURITY;
ALTER TABLE payments.refunds ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation_transactions ON payments.transactions
    USING (tenant_id = current_setting('app.current_tenant_id', true)::UUID);
CREATE POLICY tenant_isolation_refunds ON payments.refunds
    USING (tenant_id = current_setting('app.current_tenant_id', true)::UUID);
"""

ANALYTICS_SCHEMA = """
-- Analytics Schema: Events, metrics, aggregations
CREATE SCHEMA IF NOT EXISTS analytics;

-- Event tracking (high volume, time-series)
CREATE TABLE IF NOT EXISTS analytics.events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES core.tenants(id) ON DELETE CASCADE,
    
    event_type VARCHAR(100) NOT NULL,  -- 'page_view', 'product_view', 'add_to_cart', 'purchase'
    event_name VARCHAR(100),
    
    -- Actor
    user_id UUID REFERENCES core.users(id) ON DELETE SET NULL,
    session_id VARCHAR(100),
    anonymous_id VARCHAR(100),
    
    -- Event data
    properties JSONB DEFAULT '{}',
    context JSONB DEFAULT '{}',  -- browser, device, location
    
    -- Timestamps
    timestamp TIMESTAMPTZ DEFAULT NOW(),
    processed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW()
) PARTITION BY RANGE (timestamp);

-- Create monthly partitions
CREATE TABLE IF NOT EXISTS analytics.events_2024_01 PARTITION OF analytics.events
    FOR VALUES FROM ('2024-01-01') TO ('2024-02-01');

-- Aggregated metrics (pre-computed for performance)
CREATE TABLE IF NOT EXISTS analytics.daily_metrics (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES core.tenants(id) ON DELETE CASCADE,
    metric_date DATE NOT NULL,
    
    -- Sales metrics
    total_orders INTEGER DEFAULT 0,
    total_revenue DECIMAL(12,2) DEFAULT 0,
    total_products_sold INTEGER DEFAULT 0,
    average_order_value DECIMAL(10,2) DEFAULT 0,
    
    -- Traffic metrics
    unique_visitors INTEGER DEFAULT 0,
    page_views INTEGER DEFAULT 0,
    add_to_carts INTEGER DEFAULT 0,
    checkout_starts INTEGER DEFAULT 0,
    
    -- Conversion metrics
    cart_conversion_rate DECIMAL(5,4) DEFAULT 0,
    checkout_completion_rate DECIMAL(5,4) DEFAULT 0,
    
    -- Computed at
    computed_at TIMESTAMPTZ DEFAULT NOW(),
    
    CONSTRAINT unique_tenant_date UNIQUE (tenant_id, metric_date)
);

-- Indexes
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_events_tenant_type_date 
    ON analytics.events(tenant_id, event_type, timestamp DESC);
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_events_session 
    ON analytics.events(session_id, timestamp DESC) WHERE session_id IS NOT NULL;
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_daily_metrics_tenant_date 
    ON analytics.daily_metrics(tenant_id, metric_date DESC);

-- BRIN index for time-series (efficient for append-only data)
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_events_timestamp_brin 
    ON analytics.events USING BRIN(timestamp);

-- RLS
ALTER TABLE analytics.events ENABLE ROW LEVEL SECURITY;
ALTER TABLE analytics.daily_metrics ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation_events ON analytics.events
    USING (tenant_id = current_setting('app.current_tenant_id', true)::UUID);
CREATE POLICY tenant_isolation_metrics ON analytics.daily_metrics
    USING (tenant_id = current_setting('app.current_tenant_id', true)::UUID);
"""

# SQLAlchemy integration helpers
SQLALCHEMY_SCHEMA_SETUP = """
-- Set search path for schemas
SET search_path TO core, inventory, orders, payments, analytics, public;

-- Create helper function to set tenant context
CREATE OR REPLACE FUNCTION core.set_tenant_context(tenant_uuid UUID)
RETURNS VOID AS $$
BEGIN
    PERFORM set_config('app.current_tenant_id', tenant_uuid::TEXT, false);
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Create function to get current tenant
CREATE OR REPLACE FUNCTION core.current_tenant()
RETURNS UUID AS $$
BEGIN
    RETURN current_setting('app.current_tenant_id', true)::UUID;
END;
$$ LANGUAGE plpgsql STABLE;

-- Audit trigger function
CREATE OR REPLACE FUNCTION core.audit_trigger()
RETURNS TRIGGER AS $$
BEGIN
    IF (TG_OP = 'DELETE') THEN
        INSERT INTO core.audit_logs (tenant_id, table_name, record_id, action, old_data)
        VALUES (
            core.current_tenant(),
            TG_TABLE_NAME,
            OLD.id,
            'DELETE',
            to_jsonb(OLD)
        );
        RETURN OLD;
    ELSIF (TG_OP = 'UPDATE') THEN
        INSERT INTO core.audit_logs (tenant_id, table_name, record_id, action, old_data, new_data)
        VALUES (
            core.current_tenant(),
            TG_TABLE_NAME,
            NEW.id,
            'UPDATE',
            to_jsonb(OLD),
            to_jsonb(NEW)
        );
        RETURN NEW;
    ELSIF (TG_OP = 'INSERT') THEN
        INSERT INTO core.audit_logs (tenant_id, table_name, record_id, action, new_data)
        VALUES (
            core.current_tenant(),
            TG_TABLE_NAME,
            NEW.id,
            'INSERT',
            to_jsonb(NEW)
        );
        RETURN NEW;
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;
"""
