# Test Suite Documentation

## Context
Comprehensive pytest-based test suite for smoke shop e-commerce backend with 73% pass rate covering authentication, inventory, checkout, and integration scenarios. Supports development workflow with coverage reporting and performance benchmarking.

## Architecture
```mermaid
graph LR
    subgraph "Test Structure"
        Unit[Unit Tests] --> Integration[Integration Tests]
        Integration --> E2E[End-to-End Tests]
        E2E --> Perf[Performance Tests]
    end
    
    subgraph "Test Data"
        Fixtures[Pytest Fixtures] --> Factory[Object Factory]
        Factory --> DB[SQLite Test DB]
        DB --> Mock[Mock Services]
    end
    
    subgraph "Reporting"
        Coverage[Coverage Reports] --> HTML[HTML Reports]
        Coverage --> XML[JUnit XML]
        Perf --> Benchmarks[Benchmark Reports]
    end
```
- **Critical Path**: Auth → Product → Inventory → Checkout → Payment → Webhook → Email
- **State**: SQLite in-memory database with pytest fixtures, external service mocking
- **Env Vars**: `DATABASE_URL=sqlite:///./test.db`, `STRIPE_WEBHOOK_SECRET=test-webhook-secret`

## Operations
```bash
# Health check for tests
pytest --collect-only | grep -E "(collected|passed|failed)"

# Local bootstrap
pytest --cov=app --cov-report=html -m "unit or integration"
```
- **Ports**: No external ports required for unit tests, uses in-memory database
- **Graceful Shutdown**: Tests auto-cleanup database connections, fixture teardown handles resource cleanup

## Test Contracts
- Test Markers: `@pytest.mark.unit`, `@pytest.mark.integration`, `@pytest.mark.payment`, `@pytest.mark.webhook`
- Coverage: Minimum 80% threshold enforced in CI, HTML reports generated
- Errors: Test failures show full traceback, assertion errors include expected vs actual values

## Development
```bash
# Run tests
pytest --cov=app --cov-fail-under=80

# Run specific test categories
pytest -m unit  # Fast tests
pytest -m integration  # Database tests
pytest -m payment  # Payment webhook tests
```
- **Gotchas**: SQLite used for testing, production uses PostgreSQL. Redis optional for local testing.

## Deployment
- Build: Tests run in CI/CD pipeline before deployment
- Migrations: Test database auto-created, no migrations required for test suite
- Secrets: Test environment uses hardcoded test secrets, never production values

## Observability
- Logs: Test output captured, failures show full error context
- Metrics: Coverage percentage, test execution time, pass/fail rates
- Traces: No distributed tracing in tests (add for integration test debugging)

## Troubleshooting
- **Test Database**: SQLite connection failures indicate permission issues, check file system permissions
- **Import Errors**: Missing test dependencies, run `pip install -r requirements.txt`
- **Fixture Failures**: Fixture setup failures indicate database schema issues, check model definitions
- **Timeout Errors**: Long-running tests indicate performance regression, check database query optimization
- **Webhook Tests**: Signature verification failures in test environment use `test_signature` bypass
