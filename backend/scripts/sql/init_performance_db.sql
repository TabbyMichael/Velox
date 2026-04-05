-- Initialize Performance Database Schema
-- =========================================
\c performance_db

-- Enable required extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Events (time-series data)
CREATE TABLE IF NOT EXISTS events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    event_type VARCHAR(100) NOT NULL,
    event_name VARCHAR(100),
    user_id UUID,
    session_id VARCHAR(100),
    anonymous_id VARCHAR(100),
    properties JSONB DEFAULT '{}',
    context JSONB DEFAULT '{}',
    timestamp TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Aggregated metrics (pre-computed)
CREATE TABLE IF NOT EXISTS daily_metrics (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    metric_date DATE NOT NULL,
    metric_type VARCHAR(50) NOT NULL,
    total_orders INTEGER DEFAULT 0,
    total_revenue DECIMAL(12,2) DEFAULT 0,
    total_products_sold INTEGER DEFAULT 0,
    average_order_value DECIMAL(10,2) DEFAULT 0,
    unique_visitors INTEGER DEFAULT 0,
    page_views INTEGER DEFAULT 0,
    sessions INTEGER DEFAULT 0,
    bounce_rate DECIMAL(5,4) DEFAULT 0,
    add_to_carts INTEGER DEFAULT 0,
    checkout_starts INTEGER DEFAULT 0,
    checkout_completions INTEGER DEFAULT 0,
    cart_conversion_rate DECIMAL(5,4) DEFAULT 0,
    computed_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(metric_date, metric_type)
);

-- API performance metrics
CREATE TABLE IF NOT EXISTS api_metrics (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    endpoint VARCHAR(200) NOT NULL,
    method VARCHAR(10) NOT NULL,
    status_code INTEGER,
    duration_ms INTEGER NOT NULL,
    request_size_bytes INTEGER,
    response_size_bytes INTEGER,
    user_id UUID,
    timestamp TIMESTAMPTZ DEFAULT NOW()
);

-- Database query metrics
CREATE TABLE IF NOT EXISTS query_metrics (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    query_hash VARCHAR(64) NOT NULL,
    query_text TEXT,
    database VARCHAR(50) NOT NULL,
    duration_ms INTEGER NOT NULL,
    rows_returned INTEGER,
    timestamp TIMESTAMPTZ DEFAULT NOW()
);

-- Alerts configuration
CREATE TABLE IF NOT EXISTS alert_rules (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(100) NOT NULL,
    metric_type VARCHAR(50) NOT NULL,
    condition VARCHAR(20) NOT NULL CHECK (condition IN ('gt', 'lt', 'eq')),
    threshold DECIMAL(15,4) NOT NULL,
    duration_minutes INTEGER DEFAULT 5,
    severity VARCHAR(20) DEFAULT 'warning' CHECK (severity IN ('info', 'warning', 'critical')),
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Alert history
CREATE TABLE IF NOT EXISTS alert_history (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    alert_rule_id UUID REFERENCES alert_rules(id),
    metric_value DECIMAL(15,4),
    message TEXT,
    acknowledged_at TIMESTAMPTZ,
    acknowledged_by UUID,
    resolved_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_events_type_time ON events(event_type, timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_events_user ON events(user_id, timestamp DESC) WHERE user_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_events_session ON events(session_id, timestamp DESC) WHERE session_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_daily_metrics_date ON daily_metrics(metric_date DESC);
CREATE INDEX IF NOT EXISTS idx_api_metrics_endpoint ON api_metrics(endpoint, timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_query_metrics_hash ON query_metrics(query_hash, timestamp DESC);

-- BRIN index for time-series (efficient for append-only)
CREATE INDEX IF NOT EXISTS idx_events_timestamp_brin ON events USING BRIN(timestamp);

-- Grant permissions
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO velox_app;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO velox_app;

\echo '✅ Performance database initialized'
