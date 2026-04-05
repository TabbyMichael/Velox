"""
Enterprise Database Testing Utilities
===================================
Testing helpers for multi-database architecture.

Features:
- Multi-database test fixtures
- Tenant isolation for tests
- Mock database cluster
- Performance testing utilities
"""

import os
import uuid
import pytest
import pytest_asyncio
from contextlib import contextmanager
from typing import Generator, Dict, Any, Optional
from unittest.mock import MagicMock, patch

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool

from app.db.enterprise_router import cluster_manager, DatabaseRole, DatabaseClusterManager
from app.services.tenant_provisioning import TenantConfig, TenantTier, provisioning_service
from app.db.init_enterprise import db_initializer


class TestDatabaseCluster:
    """
    Test helper for creating isolated test database clusters.
    
    Usage:
        @pytest.fixture
        def test_cluster():
            return TestDatabaseCluster()
        
        def test_something(test_cluster):
            with test_cluster.tenant_session("tenant_123") as session:
                result = session.query(Product).all()
    """
    
    def __init__(self, use_sqlite: bool = True):
        self.use_sqlite = use_sqlite
        self.engines: Dict[str, Any] = {}
        self.session_makers: Dict[str, sessionmaker] = {}
        self.test_tenants: Dict[str, str] = {}
        self._setup_test_cluster()
    
    def _setup_test_cluster(self):
        """Setup test database cluster."""
        if self.use_sqlite:
            # Use SQLite for fast tests
            for role in ['primary', 'replica_1', 'analytics']:
                engine = create_engine(
                    'sqlite:///:memory:',
                    poolclass=NullPool,
                    echo=False
                )
                self.engines[role] = engine
                self.session_makers[role] = sessionmaker(bind=engine)
                
                # Create tables
                from app.db.base import Base
                Base.metadata.create_all(engine)
        else:
            # Use test PostgreSQL instances
            test_urls = {
                'primary': os.getenv('TEST_DB_PRIMARY', 'postgresql://localhost/test_primary'),
                'replica_1': os.getenv('TEST_DB_REPLICA', 'postgresql://localhost/test_replica'),
                'analytics': os.getenv('TEST_DB_ANALYTICS', 'postgresql://localhost/test_analytics')
            }
            
            for role, url in test_urls.items():
                engine = create_engine(url, poolclass=NullPool)
                self.engines[role] = engine
                self.session_makers[role] = sessionmaker(bind=engine)
    
    @contextmanager
    def tenant_session(self, tenant_id: str, operation: str = "read") -> Generator[Session, None, None]:
        """
        Get isolated session for a tenant.
        
        Args:
            tenant_id: Test tenant identifier
            operation: read, write, or analytics
        """
        # Map operation to role
        role_map = {
            "read": "replica_1",
            "write": "primary",
            "analytics": "analytics"
        }
        
        role = role_map.get(operation, "primary")
        session = self.session_makers[role]()
        
        # Set tenant context for RLS
        session.execute(text(f"ATTACH DATABASE ':memory:' AS tenant_{tenant_id}"))
        
        try:
            yield session
        finally:
            session.close()
    
    def create_test_tenant(self, slug: str = None, tier: str = "basic") -> str:
        """Create a test tenant."""
        tenant_id = str(uuid.uuid4())
        slug = slug or f"test-{tenant_id[:8]}"
        
        # Create tenant in primary database
        with self.tenant_session(tenant_id, "write") as session:
            session.execute(text("""
                INSERT INTO core.tenants (id, slug, name, plan, status)
                VALUES (:id, :slug, :name, :plan, 'active')
            """), {
                "id": tenant_id,
                "slug": slug,
                "name": f"Test {slug}",
                "plan": tier
            })
            session.commit()
        
        self.test_tenants[slug] = tenant_id
        return tenant_id
    
    def cleanup(self):
        """Cleanup test resources."""
        for engine in self.engines.values():
            engine.dispose()


@pytest.fixture
def test_db_cluster():
    """Pytest fixture for test database cluster."""
    cluster = TestDatabaseCluster(use_sqlite=True)
    yield cluster
    cluster.cleanup()


@pytest.fixture
def test_tenant(test_db_cluster):
    """Create a test tenant."""
    tenant_id = test_db_cluster.create_test_tenant(tier="enterprise")
    yield tenant_id


@pytest.fixture
def mock_cluster_manager():
    """Mock cluster manager for unit tests."""
    with patch('app.db.enterprise_router.cluster_manager') as mock:
        # Setup mock nodes
        mock.nodes = {
            'primary': MagicMock(role='primary', is_active=True, weight=10),
            'replica_1': MagicMock(role='replica', is_active=True, weight=5),
        }
        
        # Setup mock engines
        mock.engines = {
            'primary': create_engine('sqlite:///:memory:', poolclass=NullPool),
            'replica_1': create_engine('sqlite:///:memory:', poolclass=NullPool),
        }
        
        # Setup mock health status
        mock.health_status = {
            'primary': MagicMock(is_healthy=True, latency_ms=10.0),
            'replica_1': MagicMock(is_healthy=True, latency_ms=20.0),
        }
        
        # Setup mock methods
        def mock_routed_session(operation, tenant_id=None, **kwargs):
            @contextmanager
            def session_context():
                session = sessionmaker(bind=mock.engines['primary'])()
                try:
                    yield session
                finally:
                    session.close()
            return session_context()
        
        mock.routed_session = mock_routed_session
        mock.get_node.return_value = 'primary'
        mock.get_cluster_health.return_value = {
            'nodes': {
                'primary': {'healthy': True, 'latency_ms': 10},
                'replica_1': {'healthy': True, 'latency_ms': 20}
            },
            'routing_strategy': 'round_robin',
            'failover_enabled': True
        }
        
        yield mock


class PerformanceTestMixin:
    """
    Mixin for performance testing.
    
    Usage:
        class TestQueryPerformance(PerformanceTestMixin):
            def test_query_speed(self):
                with self.timed_execution("product_query"):
                    result = session.query(Product).all()
                
                assert self.get_timing("product_query") < 100  # ms
    """
    
    def __init__(self):
        self.timings: Dict[str, float] = {}
    
    @contextmanager
    def timed_execution(self, operation_name: str):
        """Context manager to time an operation."""
        import time
        start = time.perf_counter()
        try:
            yield
        finally:
            duration = (time.perf_counter() - start) * 1000
            self.timings[operation_name] = duration
    
    def get_timing(self, operation_name: str) -> float:
        """Get timing for an operation."""
        return self.timings.get(operation_name, 0.0)
    
    def assert_timing(self, operation_name: str, max_ms: float):
        """Assert operation completed within time budget."""
        timing = self.get_timing(operation_name)
        assert timing < max_ms, f"{operation_name} took {timing}ms, max {max_ms}ms"
    
    def generate_load_report(self) -> Dict[str, Any]:
        """Generate performance report."""
        if not self.timings:
            return {"error": "No timings recorded"}
        
        times = list(self.timings.values())
        return {
            "operations": len(times),
            "total_time_ms": sum(times),
            "avg_time_ms": sum(times) / len(times),
            "max_time_ms": max(times),
            "min_time_ms": min(times),
            "details": self.timings
        }


class MultiTenantTestCase:
    """
    Base test case for multi-tenant scenarios.
    
    Ensures proper tenant isolation in tests.
    """
    
    def setup_method(self):
        """Setup test with fresh tenant."""
        self.test_tenant_id = str(uuid.uuid4())
        self.other_tenant_id = str(uuid.uuid4())
    
    def create_tenant_data(self, session: Session, tenant_id: str, count: int = 5):
        """Create test data for a tenant."""
        from app.models.product import Product
        
        products = []
        for i in range(count):
            product = Product(
                tenant_id=tenant_id,
                sku=f"SKU-{i}",
                name=f"Product {i}",
                price=10.0 + i
            )
            products.append(product)
            session.add(product)
        
        session.commit()
        return products
    
    def assert_tenant_isolation(
        self,
        session: Session,
        model_class,
        tenant_id: str,
        expected_count: int
    ):
        """Assert tenant data is properly isolated."""
        results = session.query(model_class).filter_by(
            tenant_id=tenant_id
        ).all()
        
        assert len(results) == expected_count, \
            f"Expected {expected_count} results, got {len(results)}"
        
        # Verify all results belong to tenant
        for result in results:
            assert result.tenant_id == tenant_id, \
                f"Data leak: found {result.tenant_id}, expected {tenant_id}"


@pytest.mark.enterprise
class TestEnterpriseDatabaseRouter(MultiTenantTestCase, PerformanceTestMixin):
    """Integration tests for database router."""
    
    @pytest.fixture(autouse=True)
    def setup(self, test_db_cluster):
        self.cluster = test_db_cluster
    
    def test_read_routing_to_replica(self):
        """Test read operations route to replica."""
        with self.timed_execution("read_routing"):
            with self.cluster.tenant_session(self.test_tenant_id, "read") as session:
                result = session.execute(text("SELECT 1"))
                assert result.scalar() == 1
        
        self.assert_timing("read_routing", 100)
    
    def test_write_routing_to_primary(self):
        """Test write operations route to primary."""
        with self.cluster.tenant_session(self.test_tenant_id, "write") as session:
            self.create_tenant_data(session, self.test_tenant_id, count=3)
            
            results = session.execute(
                text("SELECT COUNT(*) FROM products WHERE tenant_id = :tid"),
                {"tid": self.test_tenant_id}
            )
            assert results.scalar() == 3
    
    def test_tenant_isolation(self):
        """Test tenant data isolation."""
        with self.cluster.tenant_session(self.test_tenant_id, "write") as session:
            self.create_tenant_data(session, self.test_tenant_id, count=5)
            self.create_tenant_data(session, self.other_tenant_id, count=3)
        
        # Verify isolation for first tenant
        with self.cluster.tenant_session(self.test_tenant_id, "read") as session:
            self.assert_tenant_isolation(
                session, Product, self.test_tenant_id, 5
            )
    
    def test_failover_behavior(self, mock_cluster_manager):
        """Test failover when primary fails."""
        # Simulate primary failure
        mock_cluster_manager.health_status['primary'].is_healthy = False
        
        # Should still be able to read from replica
        node = mock_cluster_manager.get_node(DatabaseRole.REPLICA)
        assert node == 'replica_1'


@pytest.mark.enterprise
class TestTenantProvisioning:
    """Tests for tenant provisioning service."""
    
    def test_provision_schema_tenant(self, test_db_cluster):
        """Test schema-based tenant provisioning."""
        tenant_id = test_db_cluster.create_test_tenant(tier="basic")
        
        # Verify tenant exists
        with test_db_cluster.tenant_session(tenant_id, "read") as session:
            result = session.execute(
                text("SELECT * FROM core.tenants WHERE id = :id"),
                {"id": tenant_id}
            )
            assert result.fetchone() is not None
    
    def test_provision_database_tenant(self):
        """Test database-based tenant provisioning (requires PostgreSQL)."""
        # This would test dedicated database creation
        # Skipped in unit tests
        pytest.skip("Requires PostgreSQL")


@pytest.mark.enterprise
class TestBackupManager:
    """Tests for backup functionality."""
    
    def test_backup_creation(self, mock_cluster_manager):
        """Test backup creation."""
        from app.services.backup_manager import BackupType, backup_manager
        
        with patch('app.services.backup_manager.subprocess.run') as mock_run:
            mock_run.return_value.returncode = 0
            mock_run.return_value.stderr = ""
            
            result = backup_manager.create_backup(
                node_name="primary",
                backup_type=BackupType.SCHEMA
            )
            
            assert result.status.value == "completed"
    
    def test_backup_restore(self, mock_cluster_manager):
        """Test backup restoration."""
        from app.services.backup_manager import backup_manager
        
        with patch('app.services.backup_manager.subprocess.run') as mock_run:
            mock_run.return_value.returncode = 0
            
            success = backup_manager.restore_backup(
                backup_id="test_backup",
                target_node="primary"
            )
            
            assert success is True


def pytest_configure(config):
    """Configure pytest markers."""
    config.addinivalue_line("markers", "enterprise: marks tests as enterprise database tests")
    config.addinivalue_line("markers", "slow: marks tests as slow (performance tests)")
    config.addinivalue_line("markers", "integration: marks tests as integration tests")


def pytest_collection_modifyitems(config, items):
    """Modify test collection."""
    skip_enterprise = pytest.mark.skip(reason="enterprise tests skipped")
    skip_slow = pytest.mark.skip(reason="slow tests skipped")
    
    for item in items:
        if "enterprise" in item.keywords and not config.getoption("--enterprise"):
            item.add_marker(skip_enterprise)
        if "slow" in item.keywords and not config.getoption("--slow"):
            item.add_marker(skip_slow)


# pytest.ini configuration example
PYTEST_CONFIG = """
[tool:pytest]
testpaths = tests
python_files = test_*.py
python_classes = Test*
python_functions = test_*
addopts = -v --tb=short
markers =
    enterprise: Enterprise database tests (requires PostgreSQL)
    slow: Performance tests
    integration: Integration tests
    unit: Unit tests
"""
