"""
Inventory management tests
"""
import pytest
from sqlalchemy.orm import Session
from unittest.mock import patch

from app.models.product import Product, ProductStatus
from app.models.inventory_log import InventoryLog, InventoryLogType
from app.services.inventory_service import InventoryService
from app.services.inventory_reservation_service import InventoryReservationService


class TestInventoryService:
    """Test inventory management service."""
    
    @pytest.mark.inventory
    def test_adjust_inventory_success(self, db_session: Session, test_product: Product):
        """Test successful inventory adjustment."""
        old_quantity = test_product.stock_quantity
        adjustment = 10
        
        result = InventoryService.adjust_inventory_with_lock(
            db=db_session,
            product_id=test_product.id,
            quantity_change=adjustment,
            adjustment_type=InventoryLogType.RESTOCK,
            user_id=1,
            reason="Test restock"
        )
        
        assert result.stock_quantity == old_quantity + adjustment
        assert result.updated_at is not None
        
        # Verify inventory log was created
        log = db_session.query(InventoryLog).filter(
            InventoryLog.product_id == test_product.id,
            InventoryLog.log_type == InventoryLogType.RESTOCK.value
        ).first()
        
        assert log is not None
        assert log.quantity_change == adjustment
        assert log.quantity_before == old_quantity
        assert log.quantity_after == old_quantity + adjustment
    
    @pytest.mark.inventory
    def test_adjust_inventory_negative_stock(self, db_session: Session, test_product: Product):
        """Test inventory adjustment with negative stock fails."""
        # Set stock to 5
        test_product.stock_quantity = 5
        db_session.commit()
        
        # Try to subtract 10 (would result in negative stock)
        with pytest.raises(ValueError, match="Insufficient inventory"):
            InventoryService.adjust_inventory_with_lock(
                db=db_session,
                product_id=test_product.id,
                quantity_change=-10,
                adjustment_type=InventoryLogType.SALE,
                user_id=1,
                reason="Test sale"
            )
    
    @pytest.mark.inventory
    def test_adjust_inventory_non_tracking_product(self, db_session: Session, test_category: Category):
        """Test inventory adjustment for non-tracking product."""
        # Create product without inventory tracking
        product = Product(
            name="Non Tracking Product",
            description="Does not track inventory",
            sku="NO-TRACK-001",
            price=10.99,
            stock_quantity=0,
            track_inventory=False,
            category_id=test_category.id
        )
        db_session.add(product)
        db_session.commit()
        
        # Should succeed but do nothing
        result = InventoryService.adjust_inventory_with_lock(
            db=db_session,
            product_id=product.id,
            quantity_change=10,
            adjustment_type=InventoryLogType.RESTOCK,
            user_id=1,
            reason="Test restock"
        )
        
        assert result is not None
        assert result.track_inventory is False
    
    @pytest.mark.inventory
    def test_adjust_inventory_nonexistent_product(self, db_session: Session):
        """Test inventory adjustment for non-existent product fails."""
        with pytest.raises(ValueError, match="not found"):
            InventoryService.adjust_inventory_with_lock(
                db=db_session,
                product_id=99999,
                quantity_change=10,
                adjustment_type=InventoryLogType.RESTOCK,
                user_id=1,
                reason="Test"
            )
    
    @pytest.mark.inventory
    def test_bulk_restock_products(self, db_session: Session, test_category: Category):
        """Test bulk restocking multiple products."""
        # Create multiple products
        products = []
        for i in range(3):
            product = Product(
                name=f"Bulk Product {i}",
                description=f"Product {i} for bulk test",
                sku=f"BULK-00{i}",
                price=10.99 + i,
                stock_quantity=10,
                track_inventory=True,
                category_id=test_category.id
            )
            db_session.add(product)
            products.append(product)
        db_session.commit()
        
        # Prepare restock data
        restock_items = [
            {"product_id": products[0].id, "quantity": 5},
            {"product_id": products[1].id, "quantity": 10},
            {"product_id": products[2].id, "quantity": 15}
        ]
        
        result = InventoryService.restock_products(
            db=db_session,
            restock_items=restock_items,
            user_id=1,
            reason="Bulk restock test"
        )
        
        assert len(result) == 3
        assert result[0].stock_quantity == 15  # 10 + 5
        assert result[1].stock_quantity == 20  # 10 + 10
        assert result[2].stock_quantity == 25  # 10 + 15
    
    @pytest.mark.inventory
    def test_check_inventory_availability(self, db_session: Session, test_product: Product):
        """Test inventory availability check."""
        # Test with sufficient stock
        is_available = InventoryService.check_inventory_availability(
            db=db_session,
            product_id=test_product.id,
            required_quantity=test_product.stock_quantity - 1
        )
        assert is_available is True
        
        # Test with insufficient stock
        is_available = InventoryService.check_inventory_availability(
            db=db_session,
            product_id=test_product.id,
            required_quantity=test_product.stock_quantity + 1
        )
        assert is_available is False
    
    @pytest.mark.inventory
    def test_check_inventory_non_tracking_product(self, db_session: Session, test_category: Category):
        """Test inventory availability for non-tracking product."""
        product = Product(
            name="Non Tracking Product",
            description="Does not track inventory",
            sku="NO-TRACK-002",
            price=10.99,
            stock_quantity=0,
            track_inventory=False,
            category_id=test_category.id
        )
        db_session.add(product)
        db_session.commit()
        
        # Should always return True for non-tracking products
        is_available = InventoryService.check_inventory_availability(
            db=db_session,
            product_id=product.id,
            required_quantity=1000
        )
        assert is_available is True
    
    @pytest.mark.inventory
    def test_get_low_stock_products(self, db_session: Session, test_category: Category):
        """Test getting low stock products."""
        # Create products with different stock levels
        normal_stock = Product(
            name="Normal Stock",
            sku="NORMAL-001",
            price=10.99,
            stock_quantity=50,
            low_stock_threshold=5,
            track_inventory=True,
            category_id=test_category.id
        )
        low_stock = Product(
            name="Low Stock",
            sku="LOW-001",
            price=15.99,
            stock_quantity=3,
            low_stock_threshold=5,
            track_inventory=True,
            category_id=test_category.id
        )
        no_stock = Product(
            name="No Stock",
            sku="NOSTOCK-001",
            price=20.99,
            stock_quantity=0,
            low_stock_threshold=5,
            track_inventory=True,
            category_id=test_category.id
        )
        db_session.add_all([normal_stock, low_stock, no_stock])
        db_session.commit()
        
        low_stock_products = InventoryService.get_low_stock_products(db_session)
        
        # Should include low_stock and no_stock products
        product_names = [p.name for p in low_stock_products]
        assert "Low Stock" in product_names
        assert "No Stock" in product_names
        assert "Normal Stock" not in product_names
    
    @pytest.mark.inventory
    def test_get_inventory_report(self, db_session: Session, test_category: Category):
        """Test getting comprehensive inventory report."""
        # Create products with different characteristics
        tracking_product = Product(
            name="Tracking Product",
            sku="TRACK-001",
            price=10.99,
            stock_quantity=100,
            reserved_stock=20,
            track_inventory=True,
            allow_backorder=False,
            category_id=test_category.id
        )
        non_tracking_product = Product(
            name="Non Tracking Product",
            sku="NO-TRACK-003",
            price=15.99,
            stock_quantity=50,
            reserved_stock=0,
            track_inventory=False,
            allow_backorder=True,
            category_id=test_category.id
        )
        backorder_product = Product(
            name="Backorder Product",
            sku="BACKORDER-001",
            price=20.99,
            stock_quantity=0,
            reserved_stock=5,
            track_inventory=True,
            allow_backorder=True,
            category_id=test_category.id
        )
        db_session.add_all([tracking_product, non_tracking_product, backorder_product])
        db_session.commit()
        
        report = InventoryService.get_inventory_report(db_session)
        
        assert len(report) >= 3
        
        # Find our test products in the report
        tracking_report = next((p for p in report if p["sku"] == "TRACK-001"), None)
        backorder_report = next((p for p in report if p["sku"] == "BACKORDER-001"), None)
        
        assert tracking_report is not None
        assert tracking_report["stock_quantity"] == 100
        assert tracking_report["reserved_stock"] == 20
        assert tracking_report["available_stock"] == 80
        assert tracking_report["track_inventory"] is True
        assert tracking_report["allow_backorder"] is False
        
        assert backorder_report is not None
        assert backorder_report["stock_quantity"] == 0
        assert backorder_report["reserved_stock"] == 5
        assert backorder_report["available_stock"] == -5  # Negative due to backorder
        assert backorder_report["allow_backorder"] is True
    
    @pytest.mark.inventory
    def test_bulk_update_stock_with_lock(self, db_session: Session, test_category: Category):
        """Test bulk stock update with proper locking."""
        # Create products
        products = []
        for i in range(3):
            product = Product(
                name=f"Bulk Update Product {i}",
                sku=f"BULK-UPDATE-00{i}",
                price=10.99 + i,
                stock_quantity=100,
                track_inventory=True,
                category_id=test_category.id
            )
            db_session.add(product)
            products.append(product)
        db_session.commit()
        
        # Prepare update data
        stock_updates = [
            {"product_id": products[0].id, "quantity_change": 10},
            {"product_id": products[1].id, "quantity_change": -5},
            {"product_id": products[2].id, "quantity_change": 15}
        ]
        
        result = InventoryService.bulk_update_stock_with_lock(
            db=db_session,
            stock_updates=stock_updates,
            user_id=1
        )
        
        assert len(result) == 3
        assert result[0].stock_quantity == 110  # 100 + 10
        assert result[1].stock_quantity == 95   # 100 - 5
        assert result[2].stock_quantity == 115  # 100 + 15


class TestInventoryReservationService:
    """Test inventory reservation service."""
    
    @pytest.mark.inventory
    def test_reserve_inventory_success(self, db_session: Session, test_product: Product):
        """Test successful inventory reservation."""
        old_reserved = test_product.reserved_stock
        quantity_to_reserve = 5
        
        result = InventoryReservationService.reserve_inventory_with_lock(
            db=db_session,
            product_id=test_product.id,
            quantity=quantity_to_reserve,
            order_id=1,
            user_id=1
        )
        
        assert result.reserved_stock == old_reserved + quantity_to_reserve
        assert result.stock_quantity == test_product.stock_quantity  # Should not change yet
        
        # Verify inventory log was created
        log = db_session.query(InventoryLog).filter(
            InventoryLog.product_id == test_product.id,
            InventoryLog.reference_type == 'order_reservation'
        ).first()
        
        assert log is not None
        assert log.reference_id == 1
    
    @pytest.mark.inventory
    def test_reserve_inventory_insufficient_stock(self, db_session: Session, test_product: Product):
        """Test reservation fails with insufficient stock."""
        # Set low stock
        test_product.stock_quantity = 10
        test_product.reserved_stock = 8  # Only 2 available
        db_session.commit()
        
        with pytest.raises(ValueError, match="Insufficient available stock"):
            InventoryReservationService.reserve_inventory_with_lock(
                db=db_session,
                product_id=test_product.id,
                quantity=5,  # More than available
                order_id=1,
                user_id=1
            )
    
    @pytest.mark.inventory
    def test_reserve_inventory_backorder_allowed(self, db_session: Session, test_product: Product):
        """Test reservation succeeds when backorder is allowed."""
        # Enable backorder and set low stock
        test_product.allow_backorder = True
        test_product.stock_quantity = 5
        test_product.reserved_stock = 5  # No available stock
        db_session.commit()
        
        result = InventoryReservationService.reserve_inventory_with_lock(
            db=db_session,
            product_id=test_product.id,
            quantity=10,  # More than available
            order_id=1,
            user_id=1
        )
        
        assert result.reserved_stock == 15  # 5 + 10
        assert result.allow_backorder is True
    
    @pytest.mark.inventory
    def test_release_reservation_success(self, db_session: Session, test_product: Product):
        """Test successful reservation release."""
        # First reserve some inventory
        InventoryReservationService.reserve_inventory_with_lock(
            db=db_session,
            product_id=test_product.id,
            quantity=10,
            order_id=1,
            user_id=1
        )
        
        old_reserved = test_product.reserved_stock
        
        # Release reservation
        result = InventoryReservationService.release_reservation_with_lock(
            db=db_session,
            product_id=test_product.id,
            quantity=5,
            order_id=1,
            user_id=1,
            reason="Order cancelled"
        )
        
        assert result.reserved_stock == old_reserved - 5
        assert result.stock_quantity == test_product.stock_quantity  # Should not change
    
    @pytest.mark.inventory
    def test_confirm_reservation_success(self, db_session: Session, test_product: Product):
        """Test successful reservation confirmation."""
        old_stock = test_product.stock_quantity
        old_reserved = test_product.reserved_stock
        quantity = 5
        
        # First reserve inventory
        InventoryReservationService.reserve_inventory_with_lock(
            db=db_session,
            product_id=test_product.id,
            quantity=quantity,
            order_id=1,
            user_id=1
        )
        
        # Confirm reservation (convert to actual sale)
        result = InventoryReservationService.confirm_reservation_with_lock(
            db=db_session,
            product_id=test_product.id,
            quantity=quantity,
            order_id=1,
            user_id=1
        )
        
        assert result.stock_quantity == old_stock - quantity
        assert result.reserved_stock == old_reserved - quantity
        
        # Verify inventory log was created for the sale
        log = db_session.query(InventoryLog).filter(
            InventoryLog.product_id == test_product.id,
            InventoryLog.log_type == InventoryLogType.SALE.value
        ).first()
        
        assert log is not None
        assert log.quantity_change == -quantity
        assert log.reference_type == 'order_confirmation'
    
    @pytest.mark.inventory
    def test_confirm_reservation_insufficient_reserved(self, db_session: Session, test_product: Product):
        """Test confirmation fails with insufficient reserved stock."""
        # Reserve only 3 units
        InventoryReservationService.reserve_inventory_with_lock(
            db=db_session,
            product_id=test_product.id,
            quantity=3,
            order_id=1,
            user_id=1
        )
        
        # Try to confirm 5 units
        with pytest.raises(ValueError, match="Insufficient reserved stock"):
            InventoryReservationService.confirm_reservation_with_lock(
                db=db_session,
                product_id=test_product.id,
                quantity=5,
                order_id=1,
                user_id=1
            )
    
    @pytest.mark.inventory
    def test_bulk_reserve_inventory(self, db_session: Session, test_category: Category):
        """Test bulk inventory reservation."""
        # Create products
        products = []
        for i in range(3):
            product = Product(
                name=f"Bulk Reserve Product {i}",
                sku=f"BULK-RESERVE-00{i}",
                price=10.99 + i,
                stock_quantity=100,
                track_inventory=True,
                category_id=test_category.id
            )
            db_session.add(product)
            products.append(product)
        db_session.commit()
        
        # Prepare reservation data
        reservation_items = [
            {"product_id": products[0].id, "quantity": 5},
            {"product_id": products[1].id, "quantity": 10},
            {"product_id": products[2].id, "quantity": 15}
        ]
        
        result = InventoryReservationService.bulk_reserve_inventory(
            db=db_session,
            reservation_items=reservation_items,
            order_id=1,
            user_id=1
        )
        
        assert len(result) == 3
        assert result[0].reserved_stock == 5
        assert result[1].reserved_stock == 10
        assert result[2].reserved_stock == 15
    
    @pytest.mark.inventory
    def test_bulk_release_reservations(self, db_session: Session, test_category: Category):
        """Test bulk reservation release."""
        # Create products and reserve inventory
        products = []
        for i in range(3):
            product = Product(
                name=f"Bulk Release Product {i}",
                sku=f"BULK-RELEASE-00{i}",
                price=10.99 + i,
                stock_quantity=100,
                track_inventory=True,
                category_id=test_category.id
            )
            db_session.add(product)
            products.append(product)
        db_session.commit()
        
        # Reserve inventory first
        reservation_items = [
            {"product_id": products[0].id, "quantity": 5},
            {"product_id": products[1].id, "quantity": 10},
            {"product_id": products[2].id, "quantity": 15}
        ]
        
        InventoryReservationService.bulk_reserve_inventory(
            db=db_session,
            reservation_items=reservation_items,
            order_id=1,
            user_id=1
        )
        
        # Release reservations
        result = InventoryReservationService.bulk_release_reservations(
            db=db_session,
            reservation_items=reservation_items,
            order_id=1,
            user_id=1,
            reason="Bulk cancellation"
        )
        
        assert len(result) == 3
        assert result[0].reserved_stock == 0
        assert result[1].reserved_stock == 0
        assert result[2].reserved_stock == 0
    
    @pytest.mark.inventory
    def test_bulk_confirm_reservations(self, db_session: Session, test_category: Category):
        """Test bulk reservation confirmation."""
        # Create products and reserve inventory
        products = []
        for i in range(3):
            product = Product(
                name=f"Bulk Confirm Product {i}",
                sku=f"BULK-CONFIRM-00{i}",
                price=10.99 + i,
                stock_quantity=100,
                track_inventory=True,
                category_id=test_category.id
            )
            db_session.add(product)
            products.append(product)
        db_session.commit()
        
        # Reserve inventory first
        reservation_items = [
            {"product_id": products[0].id, "quantity": 5},
            {"product_id": products[1].id, "quantity": 10},
            {"product_id": products[2].id, "quantity": 15}
        ]
        
        InventoryReservationService.bulk_reserve_inventory(
            db=db_session,
            reservation_items=reservation_items,
            order_id=1,
            user_id=1
        )
        
        # Confirm reservations
        result = InventoryReservationService.bulk_confirm_reservations(
            db=db_session,
            reservation_items=reservation_items,
            order_id=1,
            user_id=1
        )
        
        assert len(result) == 3
        assert result[0].stock_quantity == 95   # 100 - 5
        assert result[1].stock_quantity == 90   # 100 - 10
        assert result[2].stock_quantity == 85   # 100 - 15
        assert result[0].reserved_stock == 0
        assert result[1].reserved_stock == 0
        assert result[2].reserved_stock == 0
    
    @pytest.mark.inventory
    def test_get_available_stock(self, db_session: Session, test_product: Product):
        """Test getting available stock."""
        # Reserve some inventory
        InventoryReservationService.reserve_inventory_with_lock(
            db=db_session,
            product_id=test_product.id,
            quantity=10,
            order_id=1,
            user_id=1
        )
        
        available_stock = InventoryReservationService.get_available_stock(db_session, test_product.id)
        expected_available = test_product.stock_quantity - test_product.reserved_stock
        
        assert available_stock == expected_available
    
    @pytest.mark.inventory
    def test_get_available_stock_non_tracking(self, db_session: Session, test_category: Category):
        """Test getting available stock for non-tracking product."""
        product = Product(
            name="Non Tracking Available",
            sku="NO-TRACK-AVAILABLE",
            price=10.99,
            stock_quantity=0,
            track_inventory=False,
            category_id=test_category.id
        )
        db_session.add(product)
        db_session.commit()
        
        available_stock = InventoryReservationService.get_available_stock(db_session, product.id)
        
        # Should return unlimited stock for non-tracking products
        assert available_stock == 999999
    
    @pytest.mark.inventory
    def test_check_reservation_availability(self, db_session: Session, test_product: Product):
        """Test checking reservation availability."""
        # Reserve some inventory
        InventoryReservationService.reserve_inventory_with_lock(
            db=db_session,
            product_id=test_product.id,
            quantity=10,
            order_id=1,
            user_id=1
        )
        
        # Should be available
        is_available = InventoryReservationService.check_reservation_availability(
            db=db_session,
            product_id=test_product.id,
            required_quantity=test_product.stock_quantity - test_product.reserved_stock
        )
        assert is_available is True
        
        # Should not be available
        is_available = InventoryReservationService.check_reservation_availability(
            db=db_session,
            product_id=test_product.id,
            required_quantity=test_product.stock_quantity - test_product.reserved_stock + 1
        )
        assert is_available is False
    
    @pytest.mark.inventory
    def test_get_reservation_report(self, db_session: Session, test_category: Category):
        """Test getting reservation report."""
        # Create products with different reservation states
        normal_product = Product(
            name="Normal Reservation",
            sku="NORMAL-RES",
            price=10.99,
            stock_quantity=100,
            reserved_stock=10,
            track_inventory=True,
            category_id=test_category.id
        )
        high_reservation = Product(
            name="High Reservation",
            sku="HIGH-RES",
            price=15.99,
            stock_quantity=50,
            reserved_stock=45,
            track_inventory=True,
            category_id=test_category.id
        )
        db_session.add_all([normal_product, high_reservation])
        db_session.commit()
        
        report = InventoryReservationService.get_reservation_report(db_session)
        
        assert len(report) >= 2
        
        # Find our test products in the report
        normal_report = next((p for p in report if p["sku"] == "NORMAL-RES"), None)
        high_report = next((p for p in report if p["sku"] == "HIGH-RES"), None)
        
        assert normal_report is not None
        assert normal_report["stock_quantity"] == 100
        assert normal_report["reserved_stock"] == 10
        assert normal_report["available_stock"] == 90
        assert normal_report["reservation_ratio"] == 10.0  # 10/100 * 100
        
        assert high_report is not None
        assert high_report["stock_quantity"] == 50
        assert high_report["reserved_stock"] == 45
        assert high_report["available_stock"] == 5
        assert high_report["reservation_ratio"] == 90.0  # 45/50 * 100


class TestInventoryRaceConditions:
    """Test inventory race condition protection."""
    
    @pytest.mark.inventory
    def test_concurrent_reservation_race_condition(self, db_session: Session, test_product: Product):
        """Test concurrent reservation race condition protection."""
        # Set limited stock
        test_product.stock_quantity = 10
        test_product.reserved_stock = 0
        db_session.commit()
        
        # Simulate concurrent reservations
        import threading
        import time
        
        results = []
        errors = []
        
        def reserve_product(thread_id):
            try:
                result = InventoryReservationService.reserve_inventory_with_lock(
                    db=db_session,
                    product_id=test_product.id,
                    quantity=5,
                    order_id=thread_id,
                    user_id=1
                )
                results.append(thread_id)
            except ValueError as e:
                errors.append(str(e))
        
        # Create multiple threads trying to reserve the same inventory
        threads = []
        for i in range(3):
            thread = threading.Thread(target=reserve_product, args=(i+1,))
            threads.append(thread)
        
        # Start all threads
        for thread in threads:
            thread.start()
        
        # Wait for all threads to complete
        for thread in threads:
            thread.join()
        
        # Only one or two threads should succeed (10 stock / 5 per reservation = max 2)
        assert len(results) <= 2
        assert len(errors) >= 1
        
        # Verify final state
        final_product = db_session.query(Product).filter(Product.id == test_product.id).first()
        assert final_product.reserved_stock <= 10
        assert final_product.stock_quantity == 10  # Should not change during reservation
    
    @pytest.mark.inventory
    def test_concurrent_confirmation_race_condition(self, db_session: Session, test_product: Product):
        """Test concurrent confirmation race condition protection."""
        # Reserve inventory first
        InventoryReservationService.reserve_inventory_with_lock(
            db=db_session,
            product_id=test_product.id,
            quantity=10,
            order_id=1,
            user_id=1
        )
        
        # Simulate concurrent confirmations
        import threading
        
        results = []
        errors = []
        
        def confirm_product(thread_id):
            try:
                result = InventoryReservationService.confirm_reservation_with_lock(
                    db=db_session,
                    product_id=test_product.id,
                    quantity=5,
                    order_id=thread_id,
                    user_id=1
                )
                results.append(thread_id)
            except ValueError as e:
                errors.append(str(e))
        
        # Create multiple threads trying to confirm the same reservation
        threads = []
        for i in range(3):
            thread = threading.Thread(target=confirm_product, args=(i+2,))
            threads.append(thread)
        
        # Start all threads
        for thread in threads:
            thread.start()
        
        # Wait for all threads to complete
        for thread in threads:
            thread.join()
        
        # Only one thread should succeed (10 reserved / 5 per confirmation = max 2, but only 10 available)
        assert len(results) <= 2
        assert len(errors) >= 1
        
        # Verify final state
        final_product = db_session.query(Product).filter(Product.id == test_product.id).first()
        assert final_product.stock_quantity >= 90  # Should not go below 90
        assert final_product.reserved_stock >= 0
