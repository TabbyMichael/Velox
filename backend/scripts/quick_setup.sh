#!/bin/bash
# Quick Database Setup - Single PostgreSQL Instance
# ==================================================
# Creates all databases on a single PostgreSQL server (different ports or same port)

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo "🚀 Quick Database Setup for Velox"
echo "=================================="
echo ""

# Configuration
HOST="${DB_HOST:-localhost}"
PORT="${DB_PORT:-5432}"
USER="${DB_USER:-postgres}"
PASSWORD="${DB_PASSWORD:-postgres}"
APP_USER="velox_app"
APP_PASS="velox_secure_password"

export PGPASSWORD="$PASSWORD"

echo "Creating databases on $HOST:$PORT..."
echo ""

# Create app user first
echo "Creating application user..."
psql -h "$HOST" -p "$PORT" -U "$USER" -d postgres << 'EOF'
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'velox_app') THEN
        CREATE USER velox_app WITH PASSWORD 'velox_secure_password';
        ALTER USER velox_app CREATEDB;
        ALTER USER velox_app WITH SUPERUSER;
    END IF;
END
$$;
EOF

# Create databases
for DB in auth_db checkout_db integration_db inventory_db orders_db performance_db products_db; do
    echo -n "  Creating $DB..."
    
    psql -h "$HOST" -p "$PORT" -U "$USER" -d postgres -c "CREATE DATABASE $DB;" 2>/dev/null && echo -e "${GREEN}✅${NC}" || echo -e "${YELLOW}⚠️${NC}"
    
    # Grant privileges
    psql -h "$HOST" -p "$PORT" -U "$USER" -d postgres -c "GRANT ALL PRIVILEGES ON DATABASE $DB TO velox_app;" 2>/dev/null || true
done

echo ""
echo -e "${GREEN}✅ All databases created!${NC}"
echo ""
echo "Run the schema initialization:"
echo "  psql -h $HOST -p $PORT -U $USER -d auth_db -f scripts/sql/init_auth_db.sql"
echo "  psql -h $HOST -p $PORT -U $USER -d checkout_db -f scripts/sql/init_checkout_db.sql"
echo "  ... (for each database)"
echo ""
echo "Or use the Python script:"
echo "  python scripts/create_databases.py"
