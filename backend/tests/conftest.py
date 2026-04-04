"""
Enterprise-grade test configuration and fixtures
"""
import pytest
import asyncio
import time
from typing import Generator, AsyncGenerator
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.db.base import Base
from app.db.session import get_db
from app.core.config import settings
from app.core.security import get_password_hash, create_access_token, create_refresh_token
from app.models.user import User, UserRole, UserStatus


# Test database configuration
SQLALCHEMY_DATABASE_URL = "sqlite:///./test.db"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)

TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="function")
def db_session():
    """Create a fresh database session for each test."""
    Base.metadata.create_all(bind=engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture(scope="function")
def client(db_session) -> Generator[TestClient, None, None]:
    """Create a test client with database dependency override."""
    
    def override_get_db():
        try:
            yield db_session
        finally:
            pass
    
    app.dependency_overrides[get_db] = override_get_db
    
    with TestClient(app) as test_client:
        yield test_client
    
    app.dependency_overrides.clear()


@pytest.fixture
def test_user(db_session):
    """Create a test user."""
    user = User(
        email="test@example.com",
        password=get_password_hash("testpassword123"),
        first_name="Test",
        last_name="User",
        phone="+1234567890",
        status=UserStatus.ACTIVE,
        role=UserRole.CUSTOMER,
        age_verified=True,
        age_verified_at=asyncio.run(asyncio.sleep(0)) or None
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def test_admin_user(db_session):
    """Create a test admin user."""
    user = User(
        email="admin@example.com",
        password=get_password_hash("adminpassword123"),
        first_name="Admin",
        last_name="User",
        phone="+1234567891",
        status=UserStatus.ACTIVE,
        role=UserRole.ADMIN,
        age_verified=True,
        age_verified_at=asyncio.run(asyncio.sleep(0)) or None
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def test_unverified_user(db_session):
    """Create a test user without age verification."""
    user = User(
        email="unverified@example.com",
        password=get_password_hash("testpassword123"),
        first_name="Unverified",
        last_name="User",
        phone="+1234567892",
        status=UserStatus.ACTIVE,
        role=UserRole.CUSTOMER,
        age_verified=False
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def auth_headers(test_user):
    """Create authentication headers for test user."""
    access_token = create_access_token(subject=test_user.id)
    refresh_token = create_refresh_token(subject=test_user.id)
    return {
        "Authorization": f"Bearer {access_token}",
        "X-Refresh-Token": refresh_token
    }


@pytest.fixture
def admin_auth_headers(test_admin_user):
    """Create authentication headers for admin user."""
    access_token = create_access_token(subject=test_admin_user.id)
    refresh_token = create_refresh_token(subject=test_admin_user.id)
    return {
        "Authorization": f"Bearer {access_token}",
        "X-Refresh-Token": refresh_token
    }


@pytest.fixture
def test_category(db_session):
    """Create a test category."""
    from app.models.category import Category
    
    category = Category(
        name="Test Category",
        description="A test category",
        slug="test-category",
        is_active=True,
        sort_order=0
    )
    db_session.add(category)
    db_session.commit()
    db_session.refresh(category)
    return category


@pytest.fixture
def test_product(db_session, test_category):
    """Create a test product."""
    from app.models.product import Product, ProductStatus
    
    product = Product(
        name="Test Product",
        description="A test product",
        sku="TEST-001",
        price=29.99,
        stock_quantity=100,
        reserved_stock=0,
        track_inventory=True,
        allow_backorder=False,
        low_stock_threshold=5,
        status=ProductStatus.ACTIVE,
        is_featured=False,
        requires_age_verification=True,
        slug="test-product",
        category_id=test_category.id
    )
    db_session.add(product)
    db_session.commit()
    db_session.refresh(product)
    return product


@pytest.fixture
def test_product_no_age_verification(db_session, test_category):
    """Create a test product without age verification."""
    from app.models.product import Product, ProductStatus
    
    product = Product(
        name="Test Product No Age",
        description="A test product without age verification",
        sku="TEST-002",
        price=19.99,
        stock_quantity=50,
        reserved_stock=0,
        track_inventory=True,
        allow_backorder=False,
        low_stock_threshold=5,
        status=ProductStatus.ACTIVE,
        is_featured=False,
        requires_age_verification=False,
        slug="test-product-no-age",
        category_id=test_category.id
    )
    db_session.add(product)
    db_session.commit()
    db_session.refresh(product)
    return product


@pytest.fixture
def sample_order_data():
    """Sample order data for testing."""
    return {
        "customer_email": "customer@example.com",
        "customer_phone": "+1234567890",
        "shipping_address": '{"street": "123 Test St", "city": "Test City", "state": "TS", "zip": "12345", "country": "USA"}',
        "shipping_method": "standard",
        "shipping_cost": 5.99,
        "order_items": [
            {
                "product_id": 1,
                "quantity": 2,
                "price": 29.99
            }
        ]
    }


@pytest.fixture
def mock_payment_provider_response():
    """Mock payment provider response."""
    return {
        "payment_url": "https://checkout.stripe.com/pay/test_txn_123",
        "client_secret": "pi_test_txn_123_secret_abc123",
        "payment_intent_id": "pi_test_txn_123"
    }


@pytest.fixture
def mock_webhook_payload():
    """Mock webhook payload."""
    return {
        "id": "evt_test_webhook_123",
        "type": "payment_intent.succeeded",
        "data": {
            "object": {
                "id": "pi_test_txn_123",
                "amount": 2999,
                "currency": "usd",
                "status": "succeeded",
                "metadata": {
                    "order_id": "1"
                }
            }
        },
        "transaction_id": "pi_test_txn_123",
        "order_id": 1
    }


class TestHelper:
    """Helper class for common test operations."""
    
    @staticmethod
    def create_user_with_role(db_session, email: str, role: UserRole, age_verified: bool = True):
        """Create a user with specific role."""
        user = User(
            email=email,
            password=get_password_hash("password123"),
            first_name="Test",
            last_name="User",
            status=UserStatus.ACTIVE,
            role=role,
            age_verified=age_verified
        )
        db_session.add(user)
        db_session.commit()
        db_session.refresh(user)
        return user
    
    @staticmethod
    def get_auth_headers(user_id: int):
        """Get auth headers for user."""
        access_token = create_access_token(subject=user_id)
        refresh_token = create_refresh_token(subject=user_id)
        return {
            "Authorization": f"Bearer {access_token}",
            "X-Refresh-Token": refresh_token
        }
    
    @staticmethod
    def create_test_order(db_session, user_id: int, status=None):
        """Create a test order."""
        from app.models.order import Order, OrderStatus, PaymentStatus
        
        order = Order(
            order_number=f"TEST-ORD-{user_id}-{int(time.time())}",
            user_id=user_id,
            customer_email="test@example.com",
            shipping_address='{"street": "123 Test St"}',
            shipping_method="standard",
            shipping_cost=5.99,
            status=status or OrderStatus.PENDING,
            payment_status=PaymentStatus.PENDING,
            subtotal=29.99,
            tax_amount=2.40,
            total_amount=32.38
        )
        db_session.add(order)
        db_session.commit()
        db_session.refresh(order)
        return order


@pytest.fixture
def test_helper():
    """Test helper fixture."""
    return TestHelper


# Test configuration
@pytest.fixture(scope="session")
def test_config():
    """Test configuration settings."""
    return {
        "TEST_DATABASE_URL": SQLALCHEMY_DATABASE_URL,
        "TEST_SECRET_KEY": "test-secret-key-for-testing-only",
        "TEST_ACCESS_TOKEN_EXPIRE_MINUTES": 1,
        "TEST_REFRESH_TOKEN_EXPIRE_DAYS": 1
    }


# Custom pytest markers
def pytest_configure(config):
    """Configure custom pytest markers."""
    config.addinivalue_line("markers", "unit: Unit tests")
    config.addinivalue_line("markers", "integration: Integration tests")
    config.addinivalue_line("markers", "slow: Slow tests")
    config.addinivalue_line("markers", "auth: Authentication tests")
    config.addinivalue_line("markers", "payment: Payment tests")
    config.addinivalue_line("markers", "inventory: Inventory tests")
    config.addinivalue_line("markers", "webhook: Webhook tests")


# Test utilities
class TestUtils:
    """Utility functions for testing."""
    
    @staticmethod
    def assert_valid_response(response, expected_status=200):
        """Assert response has valid status and JSON content."""
        assert response.status_code == expected_status
        assert "application/json" in response.headers["content-type"]
        return response.json()
    
    @staticmethod
    def assert_error_response(response, expected_status, expected_detail):
        """Assert error response has correct status and detail."""
        assert response.status_code == expected_status
        data = response.json()
        assert "detail" in data
        assert expected_detail in data["detail"]
    
    @staticmethod
    def create_order_items(product_id: int, quantity: int, price: float):
        """Create order item data."""
        return {
            "product_id": product_id,
            "quantity": quantity,
            "price": price
        }
    
    @staticmethod
    def create_webhook_signature(payload: str, secret: str):
        """Create webhook signature for testing."""
        import hmac
        import hashlib
        import time
        
        timestamp = str(int(time.time()))
        signed_payload = f"{timestamp}.{payload}"
        signature = hmac.new(
            secret.encode(),
            signed_payload.encode(),
            hashlib.sha256
        ).hexdigest()
        
        return f"t={timestamp},v1={signature}"


@pytest.fixture
def test_utils():
    """Test utilities fixture."""
    return TestUtils
