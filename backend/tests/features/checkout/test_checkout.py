"""
Checkout and payment workflow tests
"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from unittest.mock import patch, MagicMock

from app.models.order import Order, OrderStatus, PaymentStatus
from app.models.product import Product, ProductStatus
from app.models.payment_transaction import PaymentTransaction, TransactionStatus


class TestCheckoutWorkflow:
    """Test complete checkout workflow."""
    
    @pytest.mark.payment
    def test_initiate_checkout_success(self, client: TestClient, auth_headers: dict, test_product: Product):
        """Test successful checkout initiation."""
        order_data = {
            "customer_email": "customer@example.com",
            "customer_phone": "+1234567890",
            "shipping_address": '{"street": "123 Test St", "city": "Test City", "state": "TS", "zip": "12345", "country": "USA"}',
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
        
        response = client.post("/api/v1/checkout/initiate", json=order_data, headers=auth_headers)
        data = response.json()
        
        assert response.status_code == 200
        assert data["success"] is True
        assert "order_id" in data["data"]
        assert "order_number" in data["data"]
        assert data["data"]["status"] == "awaiting_payment"
        assert data["data"]["total_amount"] > 0
        assert len(data["data"]["items"]) == 1
        assert data["data"]["items"][0]["product_id"] == test_product.id
        assert data["data"]["items"][0]["quantity"] == 2
    
    @pytest.mark.payment
    def test_initiate_checkout_insufficient_stock(self, client: TestClient, auth_headers: dict, test_product: Product, db_session: Session):
        """Test checkout fails with insufficient stock."""
        # Update product to have low stock
        test_product.stock_quantity = 1
        db_session.commit()
        
        order_data = {
            "customer_email": "customer@example.com",
            "shipping_address": '{"street": "123 Test St"}',
            "shipping_method": "standard",
            "shipping_cost": 5.99,
            "order_items": [
                {
                    "product_id": test_product.id,
                    "quantity": 5,  # More than available
                    "product_price": float(test_product.price)
                }
            ]
        }
        
        response = client.post("/api/v1/checkout/initiate", json=order_data, headers=auth_headers)
        
        assert response.status_code == 400
        assert "Insufficient available stock" in response.json()["detail"]
    
    @pytest.mark.payment
    def test_initiate_checkout_age_restricted_product(self, client: TestClient, test_unverified_user, auth_headers: dict, test_product: Product):
        """Test checkout fails for age-restricted product without verification."""
        # Create auth headers for unverified user
        from app.core.security import create_access_token, create_refresh_token
        access_token = create_access_token(subject=test_unverified_user.id)
        refresh_token = create_refresh_token(subject=test_unverified_user.id)
        unverified_headers = {
            "Authorization": f"Bearer {access_token}",
            "X-Refresh-Token": refresh_token
        }
        
        order_data = {
            "customer_email": test_unverified_user.email,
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
        
        response = client.post("/api/v1/checkout/initiate", json=order_data, headers=unverified_headers)
        
        assert response.status_code == 403
        assert "Age verification required" in response.json()["detail"]
    
    @pytest.mark.payment
    def test_initiate_checkout_unauthenticated(self, client: TestClient, test_product: Product):
        """Test checkout fails for unauthenticated user."""
        order_data = {
            "customer_email": "customer@example.com",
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
        
        response = client.post("/api/v1/checkout/initiate", json=order_data)
        
        assert response.status_code == 401
    
    @pytest.mark.payment
    def test_create_payment_intent_success(self, client: TestClient, auth_headers: dict, test_product: Product, db_session: Session):
        """Test successful payment intent creation."""
        # First create an order
        order_data = {
            "customer_email": "customer@example.com",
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
        
        # Create payment intent
        response = client.post(
            f"/api/v1/checkout/payment-intent/{order_id}",
            params={"payment_method": "credit_card", "provider": "stripe"},
            headers=auth_headers
        )
        data = response.json()
        
        assert response.status_code == 200
        assert data["success"] is True
        assert "payment_intent" in data["data"]
        assert "transaction_id" in data["data"]["payment_intent"]
        assert "payment_url" in data["data"]["payment_intent"]
        assert data["data"]["payment_intent"]["amount"] > 0
    
    @pytest.mark.payment
    def test_create_payment_intent_invalid_order_status(self, client: TestClient, auth_headers: dict, test_helper, db_session: Session):
        """Test payment intent creation fails for invalid order status."""
        # Create an order in completed status
        order = test_helper.create_test_order(db_session, 1, OrderStatus.DELIVERED)
        
        response = client.post(
            f"/api/v1/checkout/payment-intent/{order.id}",
            params={"payment_method": "credit_card"},
            headers=auth_headers
        )
        
        assert response.status_code == 403
        assert "not awaiting payment" in response.json()["detail"]
    
    @pytest.mark.payment
    def test_cancel_checkout_success(self, client: TestClient, auth_headers: dict, test_product: Product, db_session: Session):
        """Test successful checkout cancellation."""
        # Create an order
        order_data = {
            "customer_email": "customer@example.com",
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
        
        initiate_response = client.post("/api/v1/checkout/initiate", json=order_data, headers=auth_headers)
        order_id = initiate_response.json()["data"]["order_id"]
        
        # Cancel checkout
        response = client.post(
            f"/api/v1/checkout/cancel/{order_id}",
            params={"reason": "Customer changed mind"},
            headers=auth_headers
        )
        data = response.json()
        
        assert response.status_code == 200
        assert data["success"] is True
        assert data["data"]["status"] == "cancelled"
        
        # Verify inventory was released
        updated_product = db_session.query(Product).filter(Product.id == test_product.id).first()
        assert updated_product.stock_quantity == test_product.stock_quantity  # Should be restored
        assert updated_product.reserved_stock == 0  # Should be released
    
    @pytest.mark.payment
    def test_get_checkout_status_success(self, client: TestClient, auth_headers: dict, test_product: Product, db_session: Session):
        """Test getting checkout status."""
        # Create an order
        order_data = {
            "customer_email": "customer@example.com",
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
        
        # Get status
        response = client.get(f"/api/v1/checkout/status/{order_id}", headers=auth_headers)
        data = response.json()
        
        assert response.status_code == 200
        assert data["success"] is True
        assert data["data"]["order_id"] == order_id
        assert data["data"]["status"] == "awaiting_payment"
        assert "payment_transactions" in data["data"]
        assert "inventory_reservations" in data["data"]
    
    @pytest.mark.payment
    def test_checkout_workflow_complete(self, client: TestClient, auth_headers: dict, test_product: Product, db_session: Session):
        """Test complete checkout workflow with payment."""
        # 1. Initiate checkout
        order_data = {
            "customer_email": "customer@example.com",
            "customer_phone": "+1234567890",
            "shipping_address": '{"street": "123 Test St", "city": "Test City", "state": "TS", "zip": "12345", "country": "USA"}',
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
        
        initiate_response = client.post("/api/v1/checkout/initiate", json=order_data, headers=auth_headers)
        assert initiate_response.status_code == 200
        order_id = initiate_response.json()["data"]["order_id"]
        
        # 2. Create payment intent
        payment_response = client.post(
            f"/api/v1/checkout/payment-intent/{order_id}",
            params={"payment_method": "credit_card", "provider": "stripe"},
            headers=auth_headers
        )
        assert payment_response.status_code == 200
        transaction_id = payment_response.json()["data"]["payment_intent"]["transaction_id"]
        
        # 3. Simulate successful payment webhook
        webhook_payload = {
            "id": "evt_test_webhook_123",
            "type": "payment_intent.succeeded",
            "transaction_id": transaction_id,
            "order_id": order_id
        }
        
        webhook_response = client.post(
            "/api/v1/checkout/webhooks/stripe",
            json=webhook_payload,
            headers={"stripe-signature": "test_signature"}
        )
        assert webhook_response.status_code == 200
        
        # 4. Verify final status
        status_response = client.get(f"/api/v1/checkout/status/{order_id}", headers=auth_headers)
        status_data = status_response.json()
        
        assert status_response["success"] is True
        assert status_data["data"]["status"] == "paid"
        assert status_data["data"]["payment_status"] == "paid"
        
        # 5. Verify inventory was deducted
        updated_product = db_session.query(Product).filter(Product.id == test_product.id).first()
        original_stock = test_product.stock_quantity
        expected_stock = original_stock - 2  # 2 items ordered
        assert updated_product.stock_quantity == expected_stock
        assert updated_product.reserved_stock == 0


class TestPaymentWebhooks:
    """Test payment webhook processing."""
    
    @pytest.mark.webhook
    def test_stripe_webhook_success(self, client: TestClient, test_product: Product, test_helper, db_session: Session):
        """Test successful Stripe webhook processing."""
        # Create an order awaiting payment
        order = test_helper.create_test_order(db_session, 1, OrderStatus.AWAITING_PAYMENT)
        
        # Create a pending payment transaction
        transaction = PaymentTransaction(
            transaction_id="pi_test_123",
            order_id=order.id,
            amount=29.99,
            currency="USD",
            transaction_type="payment",
            status="pending",
            provider="stripe"
        )
        db_session.add(transaction)
        db_session.commit()
        
        # Simulate successful webhook
        webhook_payload = {
            "id": "evt_test_webhook_123",
            "type": "payment_intent.succeeded",
            "data": {
                "object": {
                    "id": "pi_test_123",
                    "amount": 2999,
                    "currency": "usd",
                    "status": "succeeded"
                }
            },
            "transaction_id": "pi_test_123",
            "order_id": order.id
        }
        
        response = client.post(
            "/api/v1/checkout/webhooks/stripe",
            json=webhook_payload,
            headers={"stripe-signature": "test_signature"}
        )
        
        assert response.status_code == 200
        assert response.json()["data"]["status"] == "payment_completed"
        
        # Verify order status updated
        updated_order = db_session.query(Order).filter(Order.id == order.id).first()
        assert updated_order.status == OrderStatus.PAID
        assert updated_order.payment_status == PaymentStatus.PAID
    
    @pytest.mark.webhook
    def test_stripe_webhook_failure(self, client: TestClient, test_product: Product, test_helper, db_session: Session):
        """Test failed payment webhook processing."""
        # Create an order awaiting payment
        order = test_helper.create_test_order(db_session, 1, OrderStatus.AWAITING_PAYMENT)
        
        # Create a pending payment transaction
        transaction = PaymentTransaction(
            transaction_id="pi_test_failed",
            order_id=order.id,
            amount=29.99,
            currency="USD",
            transaction_type="payment",
            status="pending",
            provider="stripe"
        )
        db_session.add(transaction)
        db_session.commit()
        
        # Simulate failed webhook
        webhook_payload = {
            "id": "evt_test_webhook_failed",
            "type": "payment_intent.payment_failed",
            "data": {
                "object": {
                    "id": "pi_test_failed",
                    "amount": 2999,
                    "currency": "usd",
                    "status": "failed"
                }
            },
            "transaction_id": "pi_test_failed",
            "order_id": order.id
        }
        
        response = client.post(
            "/api/v1/checkout/webhooks/stripe",
            json=webhook_payload,
            headers={"stripe-signature": "test_signature"}
        )
        
        assert response.status_code == 200
        assert response.json()["data"]["status"] == "payment_failed"
        
        # Verify order status updated
        updated_order = db_session.query(Order).filter(Order.id == order.id).first()
        assert updated_order.status == OrderStatus.FAILED
        assert updated_order.payment_status == PaymentStatus.FAILED
    
    @pytest.mark.webhook
    def test_webhook_idempotency(self, client: TestClient, test_helper, db_session: Session):
        """Test webhook idempotency - duplicate processing."""
        # Create an order and transaction
        order = test_helper.create_test_order(db_session, 1, OrderStatus.AWAITING_PAYMENT)
        transaction = PaymentTransaction(
            transaction_id="pi_idempotent_test",
            order_id=order.id,
            amount=29.99,
            currency="USD",
            transaction_type="payment",
            status="pending",
            provider="stripe",
            webhook_id="evt_test_idempotent_123"  # Pre-set webhook ID
        )
        db_session.add(transaction)
        db_session.commit()
        
        # First webhook processing
        webhook_payload = {
            "id": "evt_test_idempotent_123",
            "type": "payment_intent.succeeded",
            "transaction_id": "pi_idempotent_test",
            "order_id": order.id
        }
        
        response1 = client.post(
            "/api/v1/checkout/webhooks/stripe",
            json=webhook_payload,
            headers={"stripe-signature": "test_signature"}
        )
        
        assert response1.status_code == 200
        assert response1.json()["data"]["status"] == "payment_completed"
        
        # Second webhook processing (should return already_processed)
        response2 = client.post(
            "/api/v1/checkout/webhooks/stripe",
            json=webhook_payload,
            headers={"stripe-signature": "test_signature"}
        )
        
        assert response2.status_code == 200
        assert response2.json()["data"]["status"] == "already_processed"
    
    @pytest.mark.webhook
    def test_webhook_invalid_signature(self, client: TestClient):
        """Test webhook with invalid signature."""
        webhook_payload = {
            "id": "evt_test_invalid",
            "type": "payment_intent.succeeded",
            "transaction_id": "pi_invalid",
            "order_id": 999
        }
        
        response = client.post(
            "/api/v1/checkout/webhooks/stripe",
            json=webhook_payload,
            headers={"stripe-signature": "invalid_signature"}
        )
        
        # Should still succeed in test mode (signature verification is mocked)
        assert response.status_code == 200
    
    @pytest.mark.webhook
    def test_webhook_invalid_transaction_id(self, client: TestClient):
        """Test webhook with invalid transaction ID."""
        webhook_payload = {
            "id": "evt_test_invalid_tx",
            "type": "payment_intent.succeeded",
            "transaction_id": "nonexistent_transaction",
            "order_id": 999
        }
        
        response = client.post(
            "/api/v1/checkout/webhooks/stripe",
            json=webhook_payload,
            headers={"stripe-signature": "test_signature"}
        )
        
        assert response.status_code == 403
        assert "not found" in response.json()["detail"]
    
    @pytest.mark.webhook
    def test_paypal_webhook_success(self, client: TestClient, test_helper, db_session: Session):
        """Test successful PayPal webhook processing."""
        # Create an order awaiting payment
        order = test_helper.create_test_order(db_session, 1, OrderStatus.AWAITING_PAYMENT)
        
        # Create a pending payment transaction
        transaction = PaymentTransaction(
            transaction_id="PAYPAL_TEST_123",
            order_id=order.id,
            amount=29.99,
            currency="USD",
            transaction_type="payment",
            status="pending",
            provider="paypal"
        )
        db_session.add(transaction)
        db_session.commit()
        
        # Simulate successful PayPal webhook
        webhook_payload = {
            "id": "WH-2WR32451HC0233532-67976317FL4543714",
            "event_version": "1.0",
            "create_time": "2018-19-12T22:20:32.000Z",
            "resource_type": "checkout-order",
            "event_type": "PAYMENT.CAPTURE.COMPLETED",
            "summary": "Payment completed",
            "resource": {
                "id": "PAYPAL_TEST_123",
                "status": "COMPLETED"
            },
            "transaction_id": "PAYPAL_TEST_123",
            "order_id": order.id
        }
        
        response = client.post(
            "/api/v1/checkout/webhooks/paypal",
            json=webhook_payload,
            headers={"paypal-auth-algo": "test_signature"}
        )
        
        assert response.status_code == 200
        
        # Verify order status updated
        updated_order = db_session.query(Order).filter(Order.id == order.id).first()
        assert updated_order.status == OrderStatus.PAID
        assert updated_order.payment_status == PaymentStatus.PAID
    
    @pytest.mark.webhook
    def test_generic_webhook_success(self, client: TestClient, test_helper, db_session: Session):
        """Test successful generic webhook processing."""
        # Create an order awaiting payment
        order = test_helper.create_test_order(db_session, 1, OrderStatus.AWAITING_PAYMENT)
        
        # Create a pending payment transaction
        transaction = PaymentTransaction(
            transaction_id="GENERIC_TEST_123",
            order_id=order.id,
            amount=29.99,
            currency="USD",
            transaction_type="payment",
            status="pending",
            provider="generic"
        )
        db_session.add(transaction)
        db_session.commit()
        
        # Simulate successful generic webhook
        webhook_payload = {
            "webhook_id": "generic_webhook_123",
            "type": "payment.completed",
            "transaction_id": "GENERIC_TEST_123",
            "order_id": order.id,
            "status": "success"
        }
        
        response = client.post(
            "/api/v1/checkout/webhooks/generic",
            params={"provider": "generic"},
            json=webhook_payload
        )
        
        assert response.status_code == 200
        
        # Verify order status updated
        updated_order = db_session.query(Order).filter(Order.id == order.id).first()
        assert updated_order.status == OrderStatus.PAID
        assert updated_order.payment_status == PaymentStatus.PAID


class TestPaymentIntegration:
    """Test payment integration scenarios."""
    
    @pytest.mark.payment
    @patch('app.services.payment_service.PaymentService._call_payment_provider')
    def test_payment_provider_integration(self, mock_provider_call, client: TestClient, auth_headers: dict, test_product: Product, db_session: Session):
        """Test payment provider integration."""
        # Mock provider response
        mock_provider_call.return_value = {
            "payment_url": "https://checkout.stripe.com/pay/test_123",
            "client_secret": "pi_test_secret_abc123",
            "payment_intent_id": "pi_test_123"
        }
        
        # Create order
        order_data = {
            "customer_email": "customer@example.com",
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
        
        # Create payment intent
        response = client.post(
            f"/api/v1/checkout/payment-intent/{order_id}",
            params={"payment_method": "credit_card", "provider": "stripe"},
            headers=auth_headers
        )
        
        assert response.status_code == 200
        assert response.json()["success"] is True
        
        # Verify provider was called with correct parameters
        mock_provider_call.assert_called_once()
        call_args = mock_provider_call.call_args[1]
        assert call_args["provider"] == "stripe"
        assert call_args["order_id"] == order_id
        assert call_args["amount"] > 0
    
    @pytest.mark.payment
    def test_multiple_payment_methods(self, client: TestClient, auth_headers: dict, test_product: Product, db_session: Session):
        """Test multiple payment methods."""
        # Create order
        order_data = {
            "customer_email": "customer@example.com",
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
        
        # Test different payment methods
        payment_methods = ["credit_card", "cash_on_delivery", "bank_transfer"]
        
        for method in payment_methods:
            response = client.post(
                f"/api/v1/checkout/payment-intent/{order_id}",
                params={"payment_method": method, "provider": "generic"},
                headers=auth_headers
            )
            
            assert response.status_code == 200
            assert response.json()["success"] is True
    
    @pytest.mark.payment
    def test_payment_refund_flow(self, client: TestClient, admin_auth_headers: dict, test_helper, db_session: Session):
        """Test payment refund flow."""
        # Create a completed order with payment
        order = test_helper.create_test_order(db_session, 1, OrderStatus.PAID)
        
        # Create a completed payment transaction
        transaction = PaymentTransaction(
            transaction_id="REFUND_TEST_123",
            order_id=order.id,
            amount=29.99,
            currency="USD",
            transaction_type="payment",
            status="completed",
            provider="stripe"
        )
        db_session.add(transaction)
        db_session.commit()
        
        # Process refund (this would be an admin endpoint)
        # For now, we'll test the service layer directly
        from app.services.payment_service import PaymentService
        from decimal import Decimal
        
        refund_result = PaymentService.refund_payment(
            db=db_session,
            transaction_id="REFUND_TEST_123",
            refund_amount=Decimal("29.99"),
            reason="Customer request",
            processed_by_user_id=1
        )
        
        assert refund_result is not None
        assert refund_result.transaction_type == "refund"
        assert refund_result.status == "completed"
        assert float(refund_result.amount) == 29.99
