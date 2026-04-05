#!/bin/bash
# Enterprise Database Setup Script
# =================================
# Automated setup for Velox Enterprise Multi-Database Architecture

set -e

echo "🚀 Velox Enterprise Database Setup"
echo "===================================="

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Check prerequisites
check_prerequisites() {
    echo -e "${YELLOW}Checking prerequisites...${NC}"
    
    if ! command -v docker &> /dev/null; then
        echo -e "${RED}Docker is not installed${NC}"
        exit 1
    fi
    
    if ! command -v docker-compose &> /dev/null; then
        echo -e "${RED}Docker Compose is not installed${NC}"
        exit 1
    fi
    
    echo -e "${GREEN}✓ Prerequisites met${NC}"
}

# Create environment file
setup_environment() {
    echo -e "${YELLOW}Setting up environment...${NC}"
    
    if [ ! -f .env ]; then
        cat > .env << EOF
# Database Configuration
DB_PRIMARY_URL=postgresql://velox:velox_secure@localhost:5432/smokeshop
DB_REPLICA_1_URL=postgresql://velox:velox_secure@localhost:5433/smokeshop
DB_REPLICA_2_URL=postgresql://velox:velox_secure@localhost:5434/smokeshop
DB_ANALYTICS_URL=postgresql://velox:velox_secure@localhost:5435/smokeshop_analytics
DATABASE_URL=postgresql://velox:velox_secure@localhost:5432/smokeshop

# Multi-Tenancy
MULTI_TENANT_MODE=hybrid
SHARD_COUNT=4
READ_REPLICA_ENABLED=true
FAILOVER_ENABLED=true

# Cache & Tasks
REDIS_URL=redis://localhost:6379/0

# Security
SECRET_KEY=$(openssl rand -hex 32)
ENCRYPTION_KEY=$(openssl rand -hex 16)

# Pool Settings
POOL_SIZE_PRIMARY=20
POOL_SIZE_REPLICA=30
POOL_SIZE_ANALYTICS=10

# Monitoring
HEALTH_CHECK_INTERVAL=30
ENABLE_DB_QUERY_LOGGING=false
SLOW_QUERY_THRESHOLD_MS=1000
EOF
        echo -e "${GREEN}✓ Environment file created (.env)${NC}"
    else
        echo -e "${YELLOW}! .env already exists, skipping${NC}"
    fi
}

# Start infrastructure
start_infrastructure() {
    echo -e "${YELLOW}Starting infrastructure...${NC}"
    
    docker-compose -f docker-compose.enterprise.yml up -d postgres-primary redis
    
    # Wait for databases to be ready
    echo "Waiting for databases to be ready..."
    sleep 10
    
    until docker-compose -f docker-compose.enterprise.yml exec -T postgres-primary pg_isready -U velox; do
        echo "Waiting for primary database..."
        sleep 2
    done
    
    echo -e "${GREEN}✓ Infrastructure started${NC}"
}

# Initialize database
initialize_database() {
    echo -e "${YELLOW}Initializing database cluster...${NC}"
    
    # Install dependencies
    pip install -q -r requirements-enterprise.txt
    
    # Run initialization
    python -c "
from app.db.init_enterprise import init_enterprise_db
result = init_enterprise_db(create_default_tenant=True)
print(f'Initialized {len(result[\"nodes_initialized\"])} nodes')
print(f'Created default tenant: {result[\"default_tenant\"][\"tenant_id\"] if result[\"default_tenant\"] else \"None\"}')'
"
    
    echo -e "${GREEN}✓ Database initialized${NC}"
}

# Run health check
health_check() {
    echo -e "${YELLOW}Running health check...${NC}"
    
    python -m app.cli.db_admin health
    
    if [ $? -eq 0 ]; then
        echo -e "${GREEN}✓ Health check passed${NC}"
    else
        echo -e "${RED}✗ Health check failed${NC}"
        exit 1
    fi
}

# Create sample tenant
create_sample_tenant() {
    echo -e "${YELLOW}Creating sample tenant...${NC}"
    
    python -m app.cli.db_admin provision \
        --name "Sample Store" \
        --slug sample-store \
        --tier basic \
        --region us-east-1
    
    echo -e "${GREEN}✓ Sample tenant created${NC}"
}

# Start application
start_application() {
    echo -e "${YELLOW}Starting application...${NC}"
    
    docker-compose -f docker-compose.enterprise.yml up -d api worker beat
    
    echo -e "${GREEN}✓ Application started${NC}"
    echo ""
    echo "Access points:"
    echo "  API: http://localhost:8000"
    echo "  Docs: http://localhost:8000/docs"
    echo "  Health: http://localhost:8000/health"
    echo "  PgAdmin: http://localhost:5050"
    echo "  Grafana: http://localhost:3000"
    echo "  Redis Insight: http://localhost:8001"
}

# Show help
show_help() {
    echo "Velox Enterprise Setup"
    echo ""
    echo "Usage: $0 [command]"
    echo ""
    echo "Commands:"
    echo "  full          Full setup (default)"
    echo "  infra         Start infrastructure only"
    echo "  init          Initialize database only"
    echo "  health        Run health check"
    echo "  sample        Create sample tenant"
    echo "  stop          Stop all services"
    echo "  clean         Clean up everything"
    echo "  help          Show this help"
}

# Stop services
stop_services() {
    echo "Stopping services..."
    docker-compose -f docker-compose.enterprise.yml down
    echo -e "${GREEN}✓ Services stopped${NC}"
}

# Clean up
clean_up() {
    echo "Cleaning up..."
    docker-compose -f docker-compose.enterprise.yml down -v
    rm -f .env
    echo -e "${GREEN}✓ Cleanup complete${NC}"
}

# Main
main() {
    case "${1:-full}" in
        full)
            check_prerequisites
            setup_environment
            start_infrastructure
            initialize_database
            health_check
            create_sample_tenant
            start_application
            ;;
        infra)
            check_prerequisites
            setup_environment
            start_infrastructure
            ;;
        init)
            initialize_database
            ;;
        health)
            health_check
            ;;
        sample)
            create_sample_tenant
            ;;
        stop)
            stop_services
            ;;
        clean)
            clean_up
            ;;
        help|--help|-h)
            show_help
            ;;
        *)
            echo "Unknown command: $1"
            show_help
            exit 1
            ;;
    esac
}

main "$@"
