# Smoke Shop Backend API

## Context
FastAPI backend service providing RESTful APIs for smoke shop e-commerce operations with age verification compliance and inventory management. Serves web/mobile clients and admin interfaces with JWT authentication and role-based access control. Handles high-volume checkout operations with sub-100ms response times through database connection pooling.

## Architecture
```mermaid
graph TB
    subgraph "API Layer"
        Router[FastAPI Router] --> Auth[Auth Middleware]
        Auth --> CORS[CORS Middleware]
        CORS --> Endpoints[API Endpoints]
    end
    
    subgraph "Service Layer"
        Endpoints --> Checkout[Checkout Service]
        Endpoints --> Payment[Payment Service]
        Endpoints --> Inventory[Inventory Service]
        Endpoints --> User[User Service]
    end
    
    subgraph "Data Layer"
        Checkout --> DB[(PostgreSQL)]
        Payment --> DB
        Inventory --> DB
        User --> DB
        Inventory --> Cache[(Redis)]
        Payment --> Queue[Celery Tasks]
    end
    
    subgraph "External"
        Queue --> Email[SMTP]
        Payment --> Stripe[Stripe/PayPal]
    end
```
- **Critical Path**: Auth → Product Lookup → Inventory Reserve → Payment Intent → Order Create → Webhook Process → Email Send
- **State**: PostgreSQL with SQLAlchemy ORM, Redis for caching and Celery broker, transactional inventory management
- **Env Vars**:
  - REQUIRED: `DATABASE_URL`, `SECRET_KEY`
  - OPTIONAL: `REDIS_URL`, `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_S3_BUCKET`

## Operations
```bash
# Health check
curl -f http://localhost:8000/health || exit 1

# Local bootstrap
docker-compose up --build -d
docker-compose exec backend alembic upgrade head
curl http://localhost:8000/docs
```
- **Ports**: 8000 (API), 5432 (PostgreSQL), 6379 (Redis)
- **Graceful Shutdown**: Uvicorn handles SIGTERM, database sessions auto-close, Celery tasks graceful shutdown with timeout

## Running the Backend

### Option 1: Docker (Recommended)

**Prerequisites**: Docker Desktop installed and running

```bash
# Start all services (PostgreSQL, Redis, Backend)
docker-compose up --build -d

# Run database migrations
docker-compose exec backend alembic upgrade head

# Verify health check
curl http://localhost:8000/health

# Access API documentation
curl http://localhost:8000/docs
```

**Stop services**:
```bash
docker-compose down
```

### Option 2: Local Python Development

**Prerequisites**: Python 3.10+ installed

```bash
# Navigate to backend directory
cd backend

# Install dependencies (skip psycopg2-binary if no VS build tools)
pip install fastapi uvicorn sqlalchemy pydantic pydantic-settings python-jose[cryptography] passlib python-multipart

# Environment is pre-configured to use SQLite (test.db already exists)
# No additional database setup required

# Start the development server
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

**Verify it's running**:
```bash
# Health check
curl http://localhost:8000/health

# API documentation
# Open browser: http://localhost:8000/docs
# Or: http://localhost:8000/redoc
```

### Environment Configuration

The backend uses `.env` file for configuration (already provided):

```env
DATABASE_URL=sqlite:///./test.db    # SQLite for local dev
SECRET_KEY=test-secret-key-for-testing-only
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7
STRIPE_WEBHOOK_SECRET=test-webhook-secret
```

**For production**, change `DATABASE_URL` to PostgreSQL:
```env
DATABASE_URL=postgresql://user:password@localhost/smokeshop
```

### Common Issues

**Pydantic Schema Error**: If you see `ProductOutWithCategory` errors on `/openapi.json`, ensure `app/schemas/product.py` imports `CategoryOut`:
```python
from app.schemas.category import CategoryOut
```

**Port Already in Use**: If port 8000 is occupied:
```bash
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8080
```

## API Contracts
- Auth: Bearer JWT with access/refresh token pattern, 60min access expiry, 7day refresh expiry
- Rate Limits: None implemented (add slowapi for production rate limiting)
- Errors: HTTPException with standardized JSON `{detail: string}` format, proper status codes (400/401/403/422/500)

## Development
```bash
# Run tests
pytest --cov=app --cov-fail-under=80

# DB migrations
alembic upgrade head
alembic revision --autogenerate -m "description"

# Code quality
black app/ tests/
isort app/ tests/
flake8 app/ tests/
```
- **Gotchas**: Test database uses SQLite (`sqlite:///./test.db`), production requires PostgreSQL. Redis required for Celery tasks.

## Deployment
- Build: `docker build -t smokeshop-backend .`
- Migrations: Pre-deploy job required: `alembic upgrade head`
- Secrets: Use Kubernetes secrets or AWS Secrets Manager, never commit `.env` files

## Observability
- Logs: Python logging with INFO level, JSON formatting in production via structlog
- Metrics: No Prometheus endpoint (add `/metrics` endpoint for production monitoring)
- Traces: No distributed tracing (add OpenTelemetry for payment flow tracing)

## Troubleshooting
- **Database Connection**: Check `DATABASE_URL` format, PostgreSQL service health, connection pool exhaustion
- **Age Verification**: Verify `MINIMUM_AGE=21`, check user `birth_date` format and timezone handling
- **Payment Webhooks**: Test environment requires `STRIPE_WEBHOOK_SECRET=test-webhook-secret`, use `test_signature` for bypass
- **Inventory Locks**: High concurrency checkout failures indicate row-level lock contention, implement retry logic
- **Celery Tasks**: Redis connection failures cause email queue backup, monitor Redis memory usage
