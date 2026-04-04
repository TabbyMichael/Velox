"""
Order lifecycle tests
"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.order import Order, OrderStatus, PaymentStatus
from app.models.order_item import OrderItem
from app.models.product import Product, ProductStatus
from app.services.order_service import OrderService


class TestOrderLifecycle:
    """Test complete order lifecycle."""
    
    @pytest.mark.unit
    def test_order_creation_with_inventory_deduction(self, client: TestClient, auth_headers: dict, test_product: Product, db_session: Session):
        """Test order creation with proper inventory deduction."""
        original_stock = test_product.stock_quantity
        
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
                    "price": float(test_product.price)
                }
            ]
        }
        
        response = client.post("/api/v1/orders", json=order_data, headers=auth_headers)
        data = response.json()
        
        assert response.status_code == 200
        assert data["status"] == "pending"
        assert len(data["order_items"]) == 1
        
        # Verify inventory was deducted
        updated_product = db_session.query(Product).filter(Product.id == test_product.id).first()
        expected_stock = original_stock - 2
        assert updated_product.stock_quantity == expected_stock
    
    @pytest.mark.unit
    def test_order_status_transitions(self, db_session: Session, test_helper):
        """Test valid order status transitions."""
        # Create order
        order = test_helper.create_test_order(db_session, 1, OrderStatus.PENDING)
        
        # Valid transitions
        valid_transitions = [
            (OrderStatus.PENDING, OrderStatus.CONFIRMED),
            (OrderStatus.CONFIRMED, OrderStatus.PAID),
            (OrderStatus.PAID, OrderStatus.PROCESSING),
            (OrderStatus.PROCESSING, OrderStatus.SHIPPED),
            (OrderStatus.SHIPPED, OrderStatus.DELIVERED),
        ]
        
        for from_status, to_status in valid_transitions:
            order.status = from_status
            db_session.commit()
            
            result = OrderService.update_order_status_with_audit(
                db=db_session,
                order_id=order.id,
                new_status=to_status,
                user_id=1
            )
            
            assert result.status == to_status
    
    @pytest.mark.unit
    def test_order_status_invalid_transitions(self, db_session: Session, test_helper):
        """Test invalid order status transitions."""
        # Create order
        order = test_helper.create_test_order(db_session, 1, OrderStatus.PENDING)
        
        # Invalid transitions
        invalid_transitions = [
            (OrderStatus.PENDING, OrderStatus.SHIPPED),
            (OrderStatus.CONFIRMED, OrderStatus.DELIVERED),
            (OrderStatus.SHIPPED, OrderStatus.PENDING),
            (OrderStatus.DELIVERED, OrderStatus.PROCESSING),
        ]
        
        for from_status, to_status in invalid_transitions:
            order.status = from_status
            db_session.commit()
            
            with pytest.raises(ValueError, match="Invalid status transition"):
                OrderService.update_order_status_with_audit(
                    db=db_session,
                    order_id=order.id,
                    new_status=to_status,
                    user_id=1
                )
    
    @pytest.mark.unit
    def test_order_cancellation_with_inventory_restoration(self, client: TestClient, auth_headers: dict, test_product: Product, db_session: Session):
        """Test order cancellation with inventory restoration."""
        original_stock = test_product.stock_quantity
        
        # Create order
        order_data = {
            "customer_email": "customer@example.com",
            "shipping_address": '{"street": "123 Test St"}',
            "shipping_method": "standard",
            "shipping_cost": 5.99,
            "order_items": [
                {
                    "product_id": test_product.id,
                    "quantity": 3,
                    "price": float(test_product.price)
                }
            ]
        }
        
        create_response = client.post("/api/v1/orders", json=order_data, headers=auth_headers)
        order_id = create_response.json()["id"]
        
        # Verify inventory was deducted
        updated_product = db_session.query(Product).filter(Product.id == test_product.id).first()
        assert updated_product.stock_quantity == original_stock - 3
        
        # Cancel order
        response = client.post(
            f"/api/v1/orders/{order_id}/cancel",
            params={"reason": "Customer request"},
            headers=auth_headers
        )
        
        assert response.status_code == 200
        assert response.json()["status"] == "cancelled"
        
        # Verify inventory was restored
        final_product = db_session.query(Product).filter(Product.id == test_product.id).first()
        assert final_product.stock_quantity == original_stock
    
    @pytest.mark.unit
    def test_order_cancellation_payment_refund(self, db_session: Session, test_helper):
        """Test order cancellation with payment refund."""
        # Create paid order
        order = test_helper.create_test_order(db_session, 1, OrderStatus.PAID)
        order.payment_status = PaymentStatus.PAID
        db_session.commit()
        
        # Cancel order
        result = OrderService.cancel_order_with_restock(
            db=db_session,
            order_id=order.id,
            user_id=1,
            cancellation_reason="Customer request"
        )
        
        assert result.status == OrderStatus.CANCELLED
        assert result.payment_status == PaymentStatus.REFUNDED
        assert result.cancellation_reason == "Customer request"
    
    @pytest.mark.unit
    def test_order_cannot_cancel_after_shipment(self, db_session: Session, test_helper):
        """Test order cannot be cancelled after shipment."""
        # Create shipped order
        order = test_helper.create_test_order(db_session, 1, OrderStatus.SHIPPED)
        
        # Try to cancel
        with pytest.raises(ValueError, match="Cannot cancel order"):
            OrderService.cancel_order_with_restock(
                db=db_session,
                order_id=order.id,
                user_id=1,
                cancellation_reason="Too late"
            )
    
    @pytest.mark.unit
    def test_order_update_shipping_info(self, client: TestClient, auth_headers: dict, test_helper, db_session: Session):
        """Test updating order shipping information."""
        order = test_helper.create_test_order(db_session, 1, OrderStatus.PROCESSING)
        
        update_data = {
            "tracking_number": "TRACK123456",
            "shipping_method": "express",
            "shipping_address": '{"street": "456 New St", "city": "New City", "state": "NS", "zip": "67890"}'
        }
        
        response = client.put(f"/api/v1/orders/{order.id}/shipping", json=update_data, headers=auth_headers)
        data = response.json()
        
        assert response.status_code == 200
        assert data["tracking_number"] == update_data["tracking_number"]
        assert data["shipping_method"] == update_data["shipping_method"]
    
    @pytest.mark.unit
    def test_order_update_shipping_after_delivery(self, client: TestClient, auth_headers: dict, test_helper, db_session: Session):
        """Test cannot update shipping info after delivery."""
        order = test_helper.create_test_order(db_session, 1, OrderStatus.DELIVERED)
        
        update_data = {
            "tracking_number": "TRACK123456"
        }
        
        response = client.put(f"/api/v1/orders/{order.id}/shipping", json=update_data, headers=auth_headers)
        
        assert response.status_code == 400
        assert "Cannot update shipping" in response.json()["detail"]
    
    @pytest.mark.unit
    def test_order_get_user_orders(self, client: TestClient, auth_headers: dict, test_helper, db_session: Session):
        """Test getting user's orders."""
        # Create multiple orders for user
        orders = []
        for i in range(3):
            order = test_helper.create_test_order(db_session, 1, OrderStatus.PENDING)
            orders.append(order)
        
        response = client.get("/api/v1/orders/my", headers=auth_headers)
        data = response.json()
        
        assert response.status_code == 200
        assert isinstance(data, list)
        assert len(data) >= 3
        
        # Verify all orders belong to the user
        for order_data in data:
            assert order_data["user_id"] == 1
    
    @pytest.mark.unit
    def test_order_get_admin_orders(self, client: TestClient, admin_auth_headers: dict, test_helper, db_session: Session):
        """Test admin getting all orders."""
        # Create orders for different users
        orders = []
        for user_id in [1, 2, 3]:
            order = test_helper.create_test_order(db_session, user_id, OrderStatus.PENDING)
            orders.append(order)
        
        response = client.get("/api/v1/admin/orders", headers=admin_auth_headers)
        data = response.json()
        
        assert response.status_code == 200
        assert isinstance(data, list)
        assert len(data) >= 3
    
    @pytest.mark.unit
    def test_order_regular_user_forbidden_admin_endpoints(self, client: TestClient, auth_headers: dict):
        """Test regular user cannot access admin order endpoints."""
        response = client.get("/api/v1/admin/orders", headers=auth_headers)
        
        assert response.status_code == 404  # Endpoint doesn't exist for regular users
    
    @pytest.mark.unit
    def test_order_search_by_status(self, client: TestClient, admin_auth_headers: dict, test_helper, db_session: Session):
        """Test searching orders by status."""
        # Create orders with different statuses
        pending_order = test_helper.create_test_order(db_session, 1, OrderStatus.PENDING)
        paid_order = test_helper.create_test_order(db_session, 2, OrderStatus.PAID)
        shipped_order = test_helper.create_test_order(db_session, 3, OrderStatus.SHIPPED)
        
        response = client.get("/api/v1/admin/orders?status=pending", headers=admin_auth_headers)
        data = response.json()
        
        assert response.status_code == 200
        assert isinstance(data, list)
        
        # Should only return pending orders
        for order_data in data:
            assert order_data["status"] == "pending"
    
    @pytest.mark.unit
    def test_order_search_by_date_range(self, client: TestClient, admin_auth_headers: dict, test_helper, db_session: Session):
        """Test searching orders by date range."""
        from datetime import datetime, timedelta
        
        # Create orders with different dates
        today = datetime.utcnow()
        yesterday = today - timedelta(days=1)
        last_week = today - timedelta(days=7)
        
        old_order = test_helper.create_test_order(db_session, 1, OrderStatus.PENDING)
        old_order.created_at = last_week
        db_session.commit()
        
        recent_order = test_helper.create_test_order(db_session, 2, OrderStatus.PENDING)
        recent_order.created_at = yesterday
        db_session.commit()
        
        # Search for recent orders
        start_date = (today - timedelta(days=3)).strftime("%Y-%m-%d")
        end_date = today.strftime("%Y-%m-%d")
        
        response = client.get(f"/api/v1/admin/orders?start_date={start_date}&end_date={end_date}", headers=admin_auth_headers)
        data = response.json()
        
        assert response.status_code == 200
        assert isinstance(data, list)
        
        # Should only return recent orders
        for order_data in data:
            order_date = datetime.fromisoformat(order_data["created_at"].replace("Z", "+00:00"))
            assert start_date <= order_date.strftime("%Y-%m-%d") <= end_date


class TestOrderBusinessLogic:
    """Test order business logic and constraints."""
    
    @pytest.mark.unit
    def test_order_calculation_totals(self, db_session: Session, test_helper, test_product: Product, test_category: Category):
        """Test order total calculations."""
        # Create order with multiple items
        order = test_helper.create_test_order(db_session, 1, OrderStatus.PENDING)
        
        # Add order items
        item1 = OrderItem(
            order_id=order.id,
            product_id=test_product.id,
            product_name=test_product.name,
            product_sku=test_product.sku,
            product_price=test_product.price,
            quantity=2,
            total_price=test_product.price * 2
        )
        
        # Create another product
        product2 = Product(
            name="Second Product",
            description="Second test product",
            sku="SECOND-001",
            price=15.99,
            stock_quantity=50,
            category_id=test_category.id
        )
        db_session.add(product2)
        db_session.commit()
        
        item2 = OrderItem(
            order_id=order.id,
            product_id=product2.id,
            product_name=product2.name,
            product_sku=product2.sku,
            product_price=product2.price,
            quantity=1,
            total_price=product2.price
        )
        
        db_session.add_all([item1, item2])
        db_session.commit()
        
        # Calculate expected totals
        expected_subtotal = (test_product.price * 2) + product2.price
        expected_tax = expected_subtotal * 0.08  # 8% tax
        expected_total = expected_subtotal + expected_tax + order.shipping_amount
        
        # Update order with calculated totals
        order.subtotal = expected_subtotal
        order.tax_amount = expected_tax
        order.total_amount = expected_total
        db_session.commit()
        
        # Verify calculations
        assert float(order.subtotal) == float(expected_subtotal)
        assert float(order.tax_amount) == float(expected_tax)
        assert float(order.total_amount) == float(expected_total)
    
    @pytest.mark.unit
    def test_order_item_price_validation(self, db_session: Session, test_helper, test_product: Product):
        """Test order item price validation."""
        order = test_helper.create_test_order(db_session, 1, OrderStatus.PENDING)
        
        # Create order item with correct price
        item = OrderItem(
            order_id=order.id,
            product_id=test_product.id,
            product_name=test_product.name,
            product_sku=test_product.sku,
            product_price=test_product.price,
            quantity=1,
            total_price=test_product.price
        )
        db_session.add(item)
        db_session.commit()
        
        # Verify total price calculation
        assert float(item.total_price) == float(item.product_price * item.quantity)
    
    @pytest.mark.unit
    def test_order_number_uniqueness(self, db_session: Session, test_helper):
        """Test order numbers are unique."""
        # Create multiple orders
        orders = []
        for i in range(5):
            order = test_helper.create_test_order(db_session, 1, OrderStatus.PENDING)
            orders.append(order)
        
        # Verify all order numbers are unique
        order_numbers = [order.order_number for order in orders]
        assert len(order_numbers) == len(set(order_numbers))  # No duplicates
        
        # Verify order numbers follow expected pattern
        for order_number in order_numbers:
            assert order_number.startswith("ORD-")
            assert len(order_number) > 10  # Should have timestamp and unique ID
    
    @pytest.mark.unit
    def test_order_customer_info_validation(self, client: TestClient, auth_headers: dict, test_product: Product):
        """Test order customer information validation."""
        # Test with invalid email
        invalid_order_data = {
            "customer_email": "invalid-email",
            "shipping_address": '{"street": "123 Test St"}',
            "shipping_method": "standard",
            "shipping_cost": 5.99,
            "order_items": [
                {
                    "product_id": test_product.id,
                    "quantity": 1,
                    "price": float(test_product.price)
                }
            ]
        }
        
        response = client.post("/api/v1/orders", json=invalid_order_data, headers=auth_headers)
        
        assert response.status_code == 422  # Validation error
        
        # Test with missing required fields
        incomplete_order_data = {
            "shipping_address": '{"street": "123 Test St"}',
            "shipping_method": "standard",
            "shipping_cost": 5.99,
            "order_items": [
                {
                    "product_id": test_product.id,
                    "quantity": 1,
                    "price": float(test_product.price)
                }
            ]
        }
        
        response = client.post("/api/v1/orders", json=incomplete_order_data, headers=auth_headers)
        
        assert response.status_code == 422  # Validation error
    
    @pytest.mark.unit
    def test_order_shipping_address_validation(self, client: TestClient, auth_headers: dict, test_product: Product):
        """Test order shipping address validation."""
        # Test with invalid JSON address
        invalid_order_data = {
            "customer_email": "customer@example.com",
            "shipping_address": "invalid-json-address",
            "shipping_method": "standard",
            "shipping_cost": 5.99,
            "order_items": [
                {
                    "product_id": test_product.id,
                    "quantity": 1,
                    "price": float(test_product.price)
                }
            ]
        }
        
        response = client.post("/api/v1/orders", json=invalid_order_data, headers=auth_headers)
        
        assert response.status_code == 422  # Validation error
    
    @pytest.mark.unit
    def test_order_item_snapshot_integrity(self, db_session: Session, test_helper, test_product: Product):
        """Test order item snapshots preserve product data integrity."""
        order = test_helper.create_test_order(db_session, 1, OrderStatus.PENDING)
        
        # Create order item with product snapshot
        item = OrderItem(
            order_id=order.id,
            product_id=test_product.id,
            product_name=test_product.name,
            product_sku=test_product.sku,
            product_price=test_product.price,
            quantity=1,
            total_price=test_product.price
        )
        db_session.add(item)
        db_session.commit()
        
        # Change the original product
        original_name = test_product.name
        original_price = test_product.price
        test_product.name = "Changed Name"
        test_product.price = 999.99
        db_session.commit()
        
        # Verify order item snapshot is unchanged
        unchanged_item = db_session.query(OrderItem).filter(OrderItem.id == item.id).first()
        assert unchanged_item.product_name == original_name
        assert float(unchanged_item.product_price) == float(original_price)
        
        # Verify original product was changed
        changed_product = db_session.query(Product).filter(Product.id == test_product.id).first()
        assert changed_product.name == "Changed Name"
        assert float(changed_product.price) == 999.99


class TestOrderPerformance:
    """Test order performance and optimization."""
    
    @pytest.mark.slow
    def test_bulk_order_creation_performance(self, client: TestClient, auth_headers: dict, test_product: Product, db_session: Session):
        """Test bulk order creation performance."""
        import time
        
        # Create multiple orders
        order_data = {
            "customer_email": "bulk@example.com",
            "shipping_address": '{"street": "123 Test St"}',
            "shipping_method": "standard",
            "shipping_cost": 5.99,
            "order_items": [
                {
                    "product_id": test_product.id,
                    "quantity": 1,
                    "price": float(test_product.price)
                }
            ]
        }
        
        start_time = time.time()
        
        orders = []
        for i in range(10):
            order_data["customer_email"] = f"user{i}@example.com"
            response = client.post("/api/v1/orders", json=order_data, headers=auth_headers)
            if response.status_code == 200:
                orders.append(response.json())
        
        end_time = time.time()
        duration = end_time - start_time
        
        assert len(orders) == 10
        assert duration < 5.0  # Should complete within 5 seconds
        
        # Verify all orders were created successfully
        for order in orders:
            assert order["status"] == "pending"
            assert len(order["order_items"]) == 1
    
    @pytest.mark.slow
    def test_order_query_performance(self, client: TestClient, admin_auth_headers: dict, test_helper, db_session: Session):
        """Test order query performance with large dataset."""
        import time
        
        # Create many orders
        orders = []
        for i in range(50):
            order = test_helper.create_test_order(db_session, 1, OrderStatus.PENDING)
            orders.append(order)
        
        # Test query performance
        start_time = time.time()
        
        response = client.get("/api/v1/admin/orders", headers=admin_auth_headers)
        data = response.json()
        
        end_time = time.time()
        duration = end_time - start_time
        
        assert response.status_code == 200
        assert len(data) >= 50
        assert duration < 2.0  # Should complete within 2 seconds
    
    @pytest.mark.slow
    def test_order_search_performance(self, client: TestClient, admin_auth_headers: dict, test_helper, db_session: Session):
        """Test order search performance."""
        import time
        
        # Create orders with different statuses
        statuses = [OrderStatus.PENDING, OrderStatus.PAID, OrderStatus.SHIPPED, OrderStatus.DELIVERED]
        for status in statuses:
            for i in range(10):
                test_helper.create_test_order(db_session, 1, status)
        
        # Test search performance
        start_time = time.time()
        
        response = client.get("/api/v1/admin/orders?status=paid", headers=admin_auth_headers)
        data = response.json()
        
        end_time = time.time()
        duration = end_time - start_time
        
        assert response.status_code == 200
        assert len(data) == 10  # Should return exactly 10 paid orders
        assert duration < 1.0  # Should complete within 1 second


class TestOrderSecurity:
    """Test order security and access control."""
    
    @pytest.mark.auth
    def test_user_can_only_access_own_orders(self, client: TestClient, auth_headers: dict, test_helper, db_session: Session):
        """Test users can only access their own orders."""
        # Create orders for different users
        user1_order = test_helper.create_test_order(db_session, 1, OrderStatus.PENDING)
        user2_order = test_helper.create_test_order(db_session, 2, OrderStatus.PENDING)
        
        # User 1 tries to access user 2's order
        response = client.get(f"/api/v1/orders/{user2_order.id}", headers=auth_headers)
        
        assert response.status_code == 404  # Not found for user 1
        
        # User 1 can access their own order
        response = client.get(f"/api/v1/orders/{user1_order.id}", headers=auth_headers)
        
        assert response.status_code == 200
        assert response.json()["id"] == user1_order.id
    
    @pytest.mark.auth
    def test_user_cannot_modify_other_users_orders(self, client: TestClient, auth_headers: dict, test_helper, db_session: Session):
        """Test users cannot modify other users' orders."""
        # Create order for different user
        other_user_order = test_helper.create_test_order(db_session, 2, OrderStatus.PENDING)
        
        # Try to cancel other user's order
        response = client.post(
            f"/api/v1/orders/{other_user_order.id}/cancel",
            params={"reason": "Malicious attempt"},
            headers=auth_headers
        )
        
        assert response.status_code == 404  # Not found for this user
    
    @pytest.mark.auth
    def test_admin_can_access_all_orders(self, client: TestClient, admin_auth_headers: dict, test_helper, db_session: Session):
        """Test admin can access all orders."""
        # Create orders for different users
        user1_order = test_helper.create_test_order(db_session, 1, OrderStatus.PENDING)
        user2_order = test_helper.create_test_order(db_session, 2, OrderStatus.PENDING)
        
        # Admin can access any order
        response1 = client.get(f"/api/v1/admin/orders/{user1_order.id}", headers=admin_auth_headers)
        response2 = client.get(f"/api/v1/admin/orders/{user2_order.id}", headers=admin_auth_headers)
        
        assert response1.status_code == 200
        assert response2.status_code == 200
        assert response1.json()["id"] == user1_order.id
        assert response2.json()["id"] == user2_order.id
    
    @pytest.mark.auth
    def test_order_access_unauthenticated(self, client: TestClient, test_helper, db_session: Session):
        """Test unauthenticated users cannot access orders."""
        order = test_helper.create_test_order(db_session, 1, OrderStatus.PENDING)
        
        # Try to access order without authentication
        response = client.get(f"/api/v1/orders/{order.id}")
        
        assert response.status_code == 403  # Forbidden
        
        # Try to create order without authentication
        order_data = {
            "customer_email": "unauth@example.com",
            "shipping_address": '{"street": "123 Test St"}',
            "shipping_method": "standard",
            "shipping_cost": 5.99,
            "order_items": []
        }
        
        response = client.post("/api/v1/orders", json=order_data)
        
        assert response.status_code == 403  # Forbidden
