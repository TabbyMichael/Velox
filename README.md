# Smoke Shop E-commerce Platform

## Context
FastAPI-based backend for smoke shop e-commerce with age verification and inventory management. Serves adult customers (21+) purchasing regulated products through web and mobile interfaces. Handles concurrent checkout operations with inventory consistency guarantees.

## Architecture
```mermaid
graph LR
    Client[Web/Mobile Client] --> LB[Load Balancer]
    LB --> API[FastAPI Backend]
    API --> DB[(PostgreSQL)]
    API --> Cache[(Redis)]
    API --> Queue[Celery/Redis]
    Queue --> Worker[Background Tasks]
    Worker --> Email[SMTP Service]
    API --> Pay[Payment Providers]
```
- **Critical Path**: Client → Auth → Product Browse → Checkout → Payment → Order Confirmation → Email Notification
- **State**: PostgreSQL primary with Redis caching layer and Celery task queue
- **Env Vars**: 
  - REQUIRED: `DATABASE_URL`, `SECRET_KEY`
  - OPTIONAL: `REDIS_URL`, `STRIPE_SECRET_KEY`, `SMTP_HOST`, `AWS_ACCESS_KEY_ID`

## Operations
```bash
# Health check
curl -f http://localhost:8000/health || exit 1

# Local bootstrap
docker-compose up --build -d
sleep 10
curl http://localhost:8000/docs
```
- **Ports**: 8000 (API), 5432 (PostgreSQL), 6379 (Redis)
- **Graceful Shutdown**: SIGTERM handled by Uvicorn, database connections closed via SQLAlchemy session management

## API Contracts
- Auth: Bearer JWT with refresh token rotation
- Rate Limits: None implemented (add middleware for production)
- Errors: Standardized JSON responses with `detail` field, HTTP status codes per RFC 7231

## Development
```bash
# Run tests
pytest --cov=app --cov-report=html

# DB migrations
alembic upgrade head
alembic revision --autogenerate -m "migration description"
```
- **Gotchas**: SQLite used for testing, PostgreSQL required for production. Redis optional but recommended for caching.

## Deployment
- Build: `docker build -t smokeshop-api .`
- Migrations: Run `alembic upgrade head` before starting application
- Secrets: Use external secret manager, never commit `.env` files

## Observability
- Logs: Python standard logging, structured JSON in production
- Metrics: No Prometheus endpoint (add `/metrics` for production)
- Traces: No distributed tracing (add OpenTelemetry for microservices)

## Troubleshooting
- **Database Connection**: Verify `DATABASE_URL` format, check PostgreSQL service status
- **Age Verification Failures**: Ensure `MINIMUM_AGE` env var set, check user birth_date format
- **Payment Webhooks**: Stripe signature verification fails in test environment - use `test_signature` bypass
- **Inventory Race Conditions**: Checkout failures indicate database transaction conflicts, retry with exponential backoff
