#!/bin/bash
# Create PostgreSQL Databases Script
# ==================================
# Run this script to create all 7 feature databases

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Default configuration
HOST="${DB_HOST:-localhost}"
PORT="${DB_PORT:-5432}"
SUPERUSER="${DB_USER:-postgres}"
SUPERUSER_PASSWORD="${DB_PASSWORD:-postgres}"
APP_USER="${APP_DB_USER:-velox_app}"
APP_PASSWORD="${APP_DB_PASSWORD:-velox_secure_password}"

echo "🚀 Creating Velox Feature Databases"
echo "===================================="
echo ""
echo "Configuration:"
echo "  Host: $HOST"
echo "  Port: $PORT"
echo "  Superuser: $SUPERUSER"
echo "  App User: $APP_USER"
echo ""

# Set PGPASSWORD for authentication
export PGPASSWORD="$SUPERUSER_PASSWORD"

# Check if psql is available
if ! command -v psql &> /dev/null; then
    echo -e "${RED}ERROR: psql command not found!${NC}"
    echo "Please install PostgreSQL client tools"
    exit 1
fi

# Test connection
echo "Testing PostgreSQL connection..."
if ! psql -h "$HOST" -p "$PORT" -U "$SUPERUSER" -d postgres -c "SELECT 1;" > /dev/null 2>&1; then
    echo -e "${RED}ERROR: Cannot connect to PostgreSQL!${NC}"
    echo "Please check your connection settings"
    exit 1
fi

echo -e "${GREEN}✅ Connected to PostgreSQL${NC}"
echo ""

# Create application user
echo "Creating application user: $APP_USER..."
psql -h "$HOST" -p "$PORT" -U "$SUPERUSER" -d postgres << EOF
DO \$\$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = '$APP_USER') THEN
        CREATE USER $APP_USER WITH PASSWORD '$APP_PASSWORD';
        ALTER USER $APP_USER CREATEDB;
    END IF;
END
\$\$;
EOF

echo -e "${GREEN}✅ User created${NC}"
echo ""

# Create databases
DATABASES=("auth_db" "checkout_db" "integration_db" "inventory_db" "orders_db" "performance_db" "products_db")
PORTS=("5432" "5433" "5434" "5435" "5436" "5437" "5438")

echo "Creating databases..."
for i in "${!DATABASES[@]}"; do
    DB="${DATABASES[$i]}"
    PORT="${PORTS[$i]}"
    
    echo -n "  Creating $DB on port $PORT..."
    
    # Create database
    if psql -h "$HOST" -p "$PORT" -U "$SUPERUSER" -d postgres -c "CREATE DATABASE $DB;" 2>/dev/null; then
        echo -e "${GREEN} ✅${NC}"
    else
        echo -e "${YELLOW} ⚠️  (may already exist)${NC}"
    fi
    
    # Grant privileges
    psql -h "$HOST" -p "$PORT" -U "$SUPERUSER" -d postgres -c "GRANT ALL PRIVILEGES ON DATABASE $DB TO $APP_USER;" > /dev/null 2>&1
    
    # Create FDW user privileges
    psql -h "$HOST" -p "$PORT" -U "$SUPERUSER" -d postgres -c "GRANT CONNECT ON DATABASE $DB TO $APP_USER;" > /dev/null 2>&1
done

echo ""
echo -e "${GREEN}✅ All databases created${NC}"
echo ""

# Ask about schema initialization
read -p "Initialize database schemas now? (y/n) " -n 1 -r
echo

if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo ""
    echo "Initializing schemas..."
    
    SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
    
    for DB in "${DATABASES[@]}"; do
        SQL_FILE="$SCRIPT_DIR/sql/init_${DB}.sql"
        
        echo -n "  Initializing $DB..."
        
        if [ -f "$SQL_FILE" ]; then
            export PGPASSWORD="$SUPERUSER_PASSWORD"
            if psql -h "$HOST" -p "$PORT" -U "$SUPERUSER" -d "$DB" -f "$SQL_FILE" > /dev/null 2>&1; then
                echo -e "${GREEN} ✅${NC}"
            else
                echo -e "${RED} ❌ (check errors)${NC}"
            fi
        else
            echo -e "${YELLOW} ⚠️  (SQL file not found)${NC}"
        fi
    done
    
    echo ""
    echo -e "${GREEN}✅ Schema initialization complete${NC}"
fi

echo ""
echo "===================================="
echo "   DATABASES READY!"
echo "===================================="
echo ""
echo "Connection URLs:"
echo ""
for i in "${!DATABASES[@]}"; do
    DB="${DATABASES[$i]}"
    PORT="${PORTS[$i]}"
    echo "$DB:"
    echo "  postgresql://$APP_USER:$APP_PASSWORD@$HOST:$PORT/$DB"
    echo ""
done

echo "Add these to your .env file:"
echo ""
echo "AUTH_DATABASE_URL=postgresql://$APP_USER:$APP_PASSWORD@$HOST:5432/auth_db"
echo "CHECKOUT_DATABASE_URL=postgresql://$APP_USER:$APP_PASSWORD@$HOST:5433/checkout_db"
echo "INTEGRATION_DATABASE_URL=postgresql://$APP_USER:$APP_PASSWORD@$HOST:5434/integration_db"
echo "INVENTORY_DATABASE_URL=postgresql://$APP_USER:$APP_PASSWORD@$HOST:5435/inventory_db"
echo "ORDERS_DATABASE_URL=postgresql://$APP_USER:$APP_PASSWORD@$HOST:5436/orders_db"
echo "PERFORMANCE_DATABASE_URL=postgresql://$APP_USER:$APP_PASSWORD@$HOST:5437/performance_db"
echo "PRODUCTS_DATABASE_URL=postgresql://$APP_USER:$APP_PASSWORD@$HOST:5438/products_db"
echo ""
