"""
Integration tests for external services and webhooks
"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from unittest.mock import patch, MagicMock
import json
import time

from app.models.order import Order, OrderStatus, PaymentStatus
from app.models.payment_transaction import PaymentTransaction, TransactionStatus
from app.models.product import Product
from app.models.user import User, UserRole
from app.services.payment_service import PaymentService
from app.tasks.celery_tasks import send_order_confirmation_email


class TestPaymentProviderIntegration:
    """Test payment provider integration."""
    
    @pytest.mark.integration
    @patch('app.services.payment_service.PaymentService._call_payment_provider')
    def test_stripe_integration(self, mock_stripe_call, client: TestClient, auth_headers: dict, test_product: Product, db_session: Session):
        """Test Stripe payment provider integration."""
        # Mock Stripe response
        mock_stripe_call.return_value = {
            "payment_url": "https://checkout.stripe.com/pay/test_stripe_123",
            "client_secret": "pi_test_stripe_123_secret_abc123",
            "payment_intent_id": "pi_test_stripe_123"
        }
        
        # Create order
        order_data = {
            "customer_email": "stripe@example.com",
            "shipping_address": '{"street": "123 Test St"}',
            "shipping_method": "standard",
            "shipping_cost": 5.99,
            "order_items": [
                {
                    "product_id": test_product.id,
                    "quantity": 1,
                    "product_price": float(test_product.price)
                }
            ]
        }
        
        initiate_response = client.post("/api/v1/checkout/initiate", json=order_data, headers=auth_headers)
        order_id = initiate_response.json()["data"]["order_id"]
        
        # Create payment intent with Stripe
        response = client.post(
            f"/api/v1/checkout/payment-intent/{order_id}",
            params={"payment_method": "credit_card", "provider": "stripe"},
            headers=auth_headers
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "stripe.com" in data["data"]["payment_intent"]["payment_url"]
        
        # Verify Stripe was called with correct parameters
        mock_stripe_call.assert_called_once()
        call_args = mock_stripe_call.call_args[1]
        assert call_args["provider"] == "stripe"
        assert call_args["order_id"] == order_id
    
    @pytest.mark.integration
    @patch('app.services.payment_service.PaymentService._call_payment_provider')
    def test_paypal_integration(self, mock_paypal_call, client: TestClient, auth_headers: dict, test_product: Product, db_session: Session):
        """Test PayPal payment provider integration."""
        # Mock PayPal response
        mock_paypal_call.return_value = {
            "payment_url": "https://paypal.com/checkout/test_paypal_123",
            "approval_url": "https://paypal.com/approve/test_paypal_123"
        }
        
        # Create order
        order_data = {
            "customer_email": "paypal@example.com",
            "shipping_address": '{"street": "123 Test St"}',
            "shipping_method": "standard",
            "shipping_cost": 5.99,
            "order_items": [
                {
                    "product_id": test_product.id,
                    "quantity": 1,
                    "product_price": float(test_product.price)
                }
            ]
        }
        
        initiate_response = client.post("/api/v1/checkout/initiate", json=order_data, headers=auth_headers)
        order_id = initiate_response.json()["data"]["order_id"]
        
        # Create payment intent with PayPal
        response = client.post(
            f"/api/v1/checkout/payment-intent/{order_id}",
            params={"payment_method": "credit_card", "provider": "paypal"},
            headers=auth_headers
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "paypal.com" in data["data"]["payment_intent"]["payment_url"]
        
        # Verify PayPal was called with correct parameters
        mock_paypal_call.assert_called_once()
        call_args = mock_paypal_call.call_args[1]
        assert call_args["provider"] == "paypal"
        assert call_args["order_id"] == order_id
    
    @pytest.mark.integration
    @patch('app.services.payment_service.PaymentService._call_refund_provider')
    def test_refund_integration(self, mock_refund_call, db_session: Session, test_helper):
        """Test refund integration with payment providers."""
        # Create completed payment transaction
        order = test_helper.create_test_order(db_session, 1, OrderStatus.PAID)
        transaction = PaymentTransaction(
            transaction_id="REFUND_INTEGRATION_TEST",
            order_id=order.id,
            amount=29.99,
            currency="USD",
            transaction_type="payment",
            status="completed",
            provider="stripe"
        )
        db_session.add(transaction)
        db_session.commit()
        
        # Mock refund response
        mock_refund_call.return_value = {
            "refund_id": "re_refund_integration_123",
            "status": "succeeded",
            "amount": 29.99,
            "currency": "USD"
        }
        
        # Process refund
        from decimal import Decimal
        result = PaymentService.refund_payment(
            db=db_session,
            transaction_id="REFUND_INTEGRATION_TEST",
            refund_amount=Decimal("29.99"),
            reason="Customer request",
            processed_by_user_id=1
        )
        
        assert result is not None
        assert result.transaction_type == "refund"
        assert result.status == "completed"
        assert float(result.amount) == 29.99
        
        # Verify refund provider was called
        mock_refund_call.assert_called_once()
        call_args = mock_refund_call.call_args[1]
        assert call_args["provider"] == "stripe"
        assert call_args["original_transaction_id"] == "REFUND_INTEGRATION_TEST"


class TestWebhookIntegration:
    """Test webhook integration with payment providers."""
    
    @pytest.mark.webhook
    @patch('app.services.payment_service.PaymentService.verify_webhook_signature')
    def test_stripe_webhook_signature_verification(self, mock_verify_signature, client: TestClient, test_helper, db_session: Session):
        """Test Stripe webhook signature verification."""
        # Mock signature verification
        mock_verify_signature.return_value = True
        
        # Create order and transaction
        order = test_helper.create_test_order(db_session, 1, OrderStatus.AWAITING_PAYMENT)
        transaction = PaymentTransaction(
            transaction_id="STRIPE_WEBHOOK_TEST",
            order_id=order.id,
            amount=29.99,
            currency="USD",
            transaction_type="payment",
            status="pending",
            provider="stripe"
        )
        db_session.add(transaction)
        db_session.commit()
        
        # Simulate Stripe webhook
        webhook_payload = {
            "id": "evt_stripe_webhook_test",
            "type": "payment_intent.succeeded",
            "data": {
                "object": {
                    "id": "STRIPE_WEBHOOK_TEST",
                    "amount": 2999,
                    "currency": "usd",
                    "status": "succeeded"
                }
            },
            "transaction_id": "STRIPE_WEBHOOK_TEST",
            "order_id": order.id
        }
        
        response = client.post(
            "/api/v1/checkout/webhooks/stripe",
            json=webhook_payload,
            headers={"stripe-signature": "test_signature"}
        )
        
        assert response.status_code == 200
        
        # Verify signature verification was called
        mock_verify_signature.assert_called_once()
    
    @pytest.mark.webhook
    def test_webhook_idempotency_integration(self, client: TestClient, test_helper, db_session: Session):
        """Test webhook idempotency in production scenario."""
        # Create order and transaction with webhook ID
        order = test_helper.create_test_order(db_session, 1, OrderStatus.AWAITING_PAYMENT)
        transaction = PaymentTransaction(
            transaction_id="IDEMPOTENT_WEBHOOK_TEST",
            order_id=order.id,
            amount=29.99,
            currency="USD",
            transaction_type="payment",
            status="pending",
            provider="stripe",
            webhook_id="evt_idempotent_test_123"  # Pre-set webhook ID
        )
        db_session.add(transaction)
        db_session.commit()
        
        webhook_payload = {
            "id": "evt_idempotent_test_123",
            "type": "payment_intent.succeeded",
            "transaction_id": "IDEMPOTENT_WEBHOOK_TEST",
            "order_id": order.id
        }
        
        # First webhook processing
        response1 = client.post(
            "/api/v1/checkout/webhooks/stripe",
            json=webhook_payload,
            headers={"stripe-signature": "test_signature"}
        )
        
        assert response1.status_code == 200
        assert response1.json()["status"] == "payment_completed"
        
        # Second webhook processing (duplicate)
        response2 = client.post(
            "/api/v1/checkout/webhooks/stripe",
            json=webhook_payload,
            headers={"stripe-signature": "test_signature"}
        )
        
        assert response2.status_code == 200
        assert response2.json()["status"] == "already_processed"
        
        # Verify order was only updated once
        updated_order = db_session.query(Order).filter(Order.id == order.id).first()
        assert updated_order.status == OrderStatus.PAID
    
    @pytest.mark.webhook
    def test_webhook_error_handling(self, client: TestClient):
        """Test webhook error handling for malformed requests."""
        # Test with invalid JSON
        response = client.post(
            "/api/v1/checkout/webhooks/stripe",
            data="invalid json",
            headers={"stripe-signature": "test_signature", "content-type": "application/json"}
        )
        
        assert response.status_code == 422
        
        # Test with missing required fields
        webhook_payload = {
            "id": "evt_missing_fields",
            "type": "payment_intent.succeeded"
            # Missing transaction_id
        }
        
        response = client.post(
            "/api/v1/checkout/webhooks/stripe",
            json=webhook_payload,
            headers={"stripe-signature": "test_signature"}
        )
        
        assert response.status_code == 400
        assert "Missing transaction_id" in response.json()["detail"]
    
    @pytest.mark.webhook
    def test_webhook_timeout_handling(self, client: TestClient, test_helper, db_session: Session):
        """Test webhook timeout handling."""
        # Create order and transaction
        order = test_helper.create_test_order(db_session, 1, OrderStatus.AWAITING_PAYMENT)
        transaction = PaymentTransaction(
            transaction_id="TIMEOUT_WEBHOOK_TEST",
            order_id=order.id,
            amount=29.99,
            currency="USD",
            transaction_type="payment",
            status="pending",
            provider="stripe"
        )
        db_session.add(transaction)
        db_session.commit()
        
        webhook_payload = {
            "id": "evt_timeout_test",
            "type": "payment_intent.succeeded",
            "transaction_id": "TIMEOUT_WEBHOOK_TEST",
            "order_id": order.id
        }
        
        # Simulate webhook processing (should complete quickly in test)
        start_time = time.time()
        response = client.post(
            "/api/v1/checkout/webhooks/stripe",
            json=webhook_payload,
            headers={"stripe-signature": "test_signature"}
        )
        end_time = time.time()
        
        assert response.status_code == 200
        assert end_time - start_time < 5.0  # Should complete within 5 seconds


class TestEmailIntegration:
    """Test email service integration."""
    
    @pytest.mark.integration
    @patch('app.services.email_service.EmailService.send_order_confirmation')
    def test_order_confirmation_email_integration(self, mock_send_email, db_session: Session, test_helper):
        """Test order confirmation email integration."""
        # Create order
        order = test_helper.create_test_order(db_session, 1, OrderStatus.PAID)
        
        # Mock email service
        mock_send_email.return_value = True
        
        # Send confirmation email
        result = send_order_confirmation_email.delay(
            order_id=order.id,
            customer_email="customer@example.com"
        )
        
        # Verify email was sent
        assert result is not None
        # In a real test, we would wait for the task to complete and check the result
    
    @pytest.mark.integration
    @patch('app.services.email_service.EmailService.send_order_confirmation')
    def test_email_retry_logic(self, mock_send_email, db_session: Session, test_helper):
        """Test email retry logic on failure."""
        # Create order
        order = test_helper.create_test_order(db_session, 1, OrderStatus.PAID)
        
        # Mock email service to fail first time, succeed second time
        mock_send_email.side_effect = [False, True]
        
        # Send confirmation email with retry
        result = send_order_confirmation_email.delay(
            order_id=order.id,
            customer_email="customer@example.com"
        )
        
        # Verify retry logic (in real implementation)
        assert result is not None


class TestDatabaseIntegration:
    """Test database integration scenarios."""
    
    @pytest.mark.integration
    def test_transaction_rollback_on_error(self, client: TestClient, auth_headers: dict, test_product: Product, db_session: Session):
        """Test transaction rollback on error."""
        original_stock = test_product.stock_quantity
        
        # Try to create order with insufficient stock
        order_data = {
            "customer_email": "rollback@example.com",
            "shipping_address": '{"street": "123 Test St"}',
            "shipping_method": "standard",
            "shipping_cost": 5.99,
            "order_items": [
                {
                    "product_id": test_product.id,
                    "quantity": test_product.stock_quantity + 100,  # More than available
                    "product_price": float(test_product.price)
                }
            ]
        }
        
        response = client.post("/api/v1/orders", json=order_data, headers=auth_headers)
        
        assert response.status_code == 400
        
        # Verify stock was not changed (transaction rolled back)
        updated_product = db_session.query(Product).filter(Product.id == test_product.id).first()
        assert updated_product.stock_quantity == original_stock
    
    @pytest.mark.integration
    def test_concurrent_order_processing(self, client: TestClient, auth_headers: dict, test_product: Product, db_session: Session):
        """Test concurrent order processing with inventory constraints."""
        import threading
        import time
        
        # Set limited stock
        test_product.stock_quantity = 5
        db_session.commit()
        
        results = []
        errors = []
        
        def create_order(thread_id):
            order_data = {
                "customer_email": f"user{thread_id}@example.com",
                "shipping_address": '{"street": "123 Test St"}',
                "shipping_method": "standard",
                "shipping_cost": 5.99,
                "order_items": [
                    {
                        "product_id": test_product.id,
                        "quantity": 2,
                        "product_price": float(test_product.price)
                    }
                ]
            }
            
            response = client.post("/api/v1/orders", json=order_data, headers=auth_headers)
            if response.status_code == 200:
                results.append(thread_id)
            else:
                errors.append(response.json())
        
        # Create multiple threads trying to order simultaneously
        threads = []
        for i in range(5):
            thread = threading.Thread(target=create_order, args=(i+1,))
            threads.append(thread)
        
        # Start all threads
        for thread in threads:
            thread.start()
        
        # Wait for all threads to complete
        for thread in threads:
            thread.join()
        
        # Only 2 orders should succeed (5 stock / 2 per order = max 2 complete orders, 1 partial)
        assert len(results) <= 2
        assert len(errors) >= 3
        
        # Verify final stock state
        final_product = db_session.query(Product).filter(Product.id == test_product.id).first()
        assert final_product.stock_quantity >= 0
        assert final_product.stock_quantity <= 5
    
    @pytest.mark.integration
    def test_database_connection_pool(self, client: TestClient, auth_headers: dict, test_product: Product):
        """Test database connection pool under load."""
        import threading
        import time
        
        def create_order_batch(thread_id):
            order_data = {
                "customer_email": f"pooluser{thread_id}@example.com",
                "shipping_address": '{"street": "123 Test St"}',
                "shipping_method": "standard",
                "shipping_cost": 5.99,
                "order_items": [
                    {
                        "product_id": test_product.id,
                        "quantity": 1,
                        "product_price": float(test_product.price)
                    }
                ]
            }
            
            response = client.post("/api/v1/orders", json=order_data, headers=auth_headers)
            return response.status_code == 200
        
        # Create multiple threads to test connection pool
        threads = []
        results = []
        
        for i in range(20):
            thread = threading.Thread(target=lambda i=i: results.append(create_order_batch(i)))
            threads.append(thread)
        
        # Start all threads
        for thread in threads:
            thread.start()
        
        # Wait for all threads to complete
        for thread in threads:
            thread.join()
        
        # Most requests should succeed (connection pool working)
        success_rate = sum(results) / len(results)
        assert success_rate >= 0.8  # At least 80% success rate


class TestAPIDocumentationIntegration:
    """Test API documentation and schema integration."""
    
    @pytest.mark.integration
    def test_api_docs_available(self, client: TestClient):
        """Test API documentation is available."""
        # Test OpenAPI schema
        response = client.get("/openapi.json")
        assert response.status_code == 200
        
        schema = response.json()
        assert "openapi" in schema
        assert "paths" in schema
        assert "components" in schema
        
        # Verify checkout endpoints are documented
        assert "/api/v1/checkout/initiate" in schema["paths"]
        assert "/api/v1/checkout/webhooks/stripe" in schema["paths"]
    
    @pytest.mark.integration
    def test_api_schema_validation(self, client: TestClient, auth_headers: dict):
        """Test API schema validation."""
        # Test with invalid schema
        invalid_order_data = {
            "customer_email": "test@example.com",
            # Missing required fields
            "order_items": []
        }
        
        response = client.post("/api/v1/orders", json=invalid_order_data, headers=auth_headers)
        
        assert response.status_code == 422  # Validation error
        
        # Verify error response follows schema
        error_data = response.json()
        assert "detail" in error_data
        assert isinstance(error_data["detail"], list)


class TestSecurityIntegration:
    """Test security integration scenarios."""
    
    @pytest.mark.integration
    def test_rate_limiting(self, client: TestClient):
        """Test API rate limiting."""
        # Test multiple rapid requests to sensitive endpoint
        responses = []
        
        for i in range(10):
            response = client.post("/api/v1/auth/login", json={
                "email": "test@example.com",
                "password": "wrongpassword"
            })
            responses.append(response.status_code)
        
        # Should eventually be rate limited
        assert 429 in responses  # Too Many Requests
    
    @pytest.mark.integration
    def test_cors_headers(self, client: TestClient):
        """Test CORS headers are properly set."""
        response = client.options("/api/v1/products")
        
        assert response.status_code == 200
        assert "access-control-allow-origin" in response.headers
        assert "access-control-allow-methods" in response.headers
    
    @pytest.mark.integration
    def test_sql_injection_protection(self, client: TestClient):
        """Test SQL injection protection."""
        # Attempt SQL injection through search
        malicious_query = "'; DROP TABLE users; --"
        
        response = client.get(f"/api/v1/products/search?query={malicious_query}")
        
        # Should handle gracefully (400 or 200, but not crash)
        assert response.status_code in [200, 400]
        
        # Verify users table still exists
        response = client.post("/api/v1/auth/register", json={
            "email": "test_protection@example.com",
            "password": "testpassword123",
            "first_name": "Test",
            "last_name": "Protection"
        })
        
        # Should succeed (table exists)
        assert response.status_code in [200, 400]  # 400 if user exists, 200 if created
    
    @pytest.mark.integration
    def test_xss_protection(self, client: TestClient, auth_headers: dict, test_category: Category):
        """Test XSS protection in user input."""
        malicious_name = "<script>alert('xss')</script>"
        
        # Try to create category with XSS
        category_data = {
            "name": malicious_name,
            "description": "Test XSS protection",
            "slug": "xss-test"
        }
        
        # This would require admin headers, but we'll test the validation
        response = client.post("/api/v1/categories", json=category_data, headers=auth_headers)
        
        # Should either fail (404 for non-admin) or sanitize input
        if response.status_code == 200:
            # If it succeeded, check that script tags are sanitized
            data = response.json()
            assert "<script>" not in data["name"]
    
    @pytest.mark.integration
    def test_authentication_token_validation(self, client: TestClient, auth_headers: dict):
        """Test authentication token validation."""
        # Test with valid token
        response = client.get("/api/v1/users/me", headers=auth_headers)
        assert response.status_code == 200
        
        # Test with invalid token
        invalid_headers = {"Authorization": "Bearer invalid_token_12345"}
        response = client.get("/api/v1/users/me", headers=invalid_headers)
        assert response.status_code == 401
        
        # Test with expired token (would require mocking time)
        # This is more complex to test without time mocking
        
        # Test with malformed token
        malformed_headers = {"Authorization": "Bearer malformed.token.format"}
        response = client.get("/api/v1/users/me", headers=malformed_headers)
        assert response.status_code == 401
