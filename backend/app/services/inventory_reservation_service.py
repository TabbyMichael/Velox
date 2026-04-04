from sqlalchemy.orm import Session
from sqlalchemy import select, update, func
from app.models.product import Product, ProductStatus
from app.models.inventory_log import InventoryLog, InventoryLogType
from app.models.audit_log import AuditLog, AuditAction
from typing import List, Dict, Any, Optional
from decimal import Decimal
from datetime import datetime, timezone
from contextlib import contextmanager


class InventoryReservationService:
    """Senior-level inventory reservation with race condition protection"""
    
    @staticmethod
    @contextmanager
    def transaction_scope(db: Session):
        """Context manager for database transactions"""
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
    
    @staticmethod
    def reserve_inventory_with_lock(
        db: Session,
        product_id: int,
        quantity: int,
        order_id: int,
        user_id: int
    ) -> Product:
        """Reserve inventory for an order with proper row locking"""
        
        with InventoryReservationService.transaction_scope(db):
            # Lock the product row for update
            product = db.execute(
                select(Product).where(Product.id == product_id).with_for_update()
            ).scalar_one_or_none()
            
            if not product:
                raise ValueError(f"Product {product_id} not found")
            
            if product.status != ProductStatus.ACTIVE:
                raise ValueError(f"Product {product.sku} is not active")
            
            if not product.track_inventory:
                # No inventory tracking needed
                return product
            
            available_stock = product.stock_quantity - product.reserved_stock
            
            if not product.allow_backorder and available_stock < quantity:
                raise ValueError(
                    f"Insufficient available stock for product {product.sku}. "
                    f"Available: {available_stock}, Requested: {quantity}"
                )
            
            # Update reservation
            old_reserved = product.reserved_stock
            new_reserved = old_reserved + quantity
            product.reserved_stock = new_reserved
            product.updated_at = datetime.now(timezone.utc)
            
            # Create inventory log
            inventory_log = InventoryLog(
                product_id=product_id,
                quantity_change=0,  # No actual stock change yet
                quantity_before=product.stock_quantity,
                quantity_after=product.stock_quantity,
                log_type=InventoryLogType.ADJUSTMENT.value,
                reason=f"Reserved {quantity} units for order {order_id}",
                reference_id=order_id,
                reference_type='order_reservation',
                user_id=user_id
            )
            
            db.add(inventory_log)
            
            # Create audit log
            audit_log = AuditLog(
                action=AuditAction.INVENTORY_ADJUST.value,
                table_name='products',
                record_id=product_id,
                user_id=user_id,
                description=f"Reserved {quantity} units of product {product.sku} for order {order_id}",
                old_values=f"{{'reserved_stock': {old_reserved}}}",
                new_values=f"{{'reserved_stock': {new_reserved}}}"
            )
            
            db.add(audit_log)
            db.refresh(product)
            
            return product
    
    @staticmethod
    def release_reservation_with_lock(
        db: Session,
        product_id: int,
        quantity: int,
        order_id: int,
        user_id: int,
        reason: str = "Order cancelled"
    ) -> Product:
        """Release reserved inventory when order fails or is cancelled"""
        
        with InventoryReservationService.transaction_scope(db):
            # Lock the product row for update
            product = db.execute(
                select(Product).where(Product.id == product_id).with_for_update()
            ).scalar_one_or_none()
            
            if not product:
                raise ValueError(f"Product {product_id} not found")
            
            if not product.track_inventory:
                return product
            
            # Update reservation
            old_reserved = product.reserved_stock
            new_reserved = max(0, old_reserved - quantity)  # Prevent negative
            product.reserved_stock = new_reserved
            product.updated_at = datetime.now(timezone.utc)
            
            # Create inventory log
            inventory_log = InventoryLog(
                product_id=product_id,
                quantity_change=0,  # No actual stock change yet
                quantity_before=product.stock_quantity,
                quantity_after=product.stock_quantity,
                log_type=InventoryLogType.ADJUSTMENT.value,
                reason=f"Released {quantity} units for order {order_id}: {reason}",
                reference_id=order_id,
                reference_type='order_cancellation',
                user_id=user_id
            )
            
            db.add(inventory_log)
            
            # Create audit log
            audit_log = AuditLog(
                action=AuditAction.INVENTORY_ADJUST.value,
                table_name='products',
                record_id=product_id,
                user_id=user_id,
                description=f"Released {quantity} units of product {product.sku} for order {order_id}",
                old_values=f"{{'reserved_stock': {old_reserved}}}",
                new_values=f"{{'reserved_stock': {new_reserved}}}"
            )
            
            db.add(audit_log)
            db.refresh(product)
            
            return product
    
    @staticmethod
    def confirm_reservation_with_lock(
        db: Session,
        product_id: int,
        quantity: int,
        order_id: int,
        user_id: int
    ) -> Product:
        """Confirm reservation - convert reserved stock to actual sale"""
        
        with InventoryReservationService.transaction_scope(db):
            # Lock the product row for update
            product = db.execute(
                select(Product).where(Product.id == product_id).with_for_update()
            ).scalar_one_or_none()
            
            if not product:
                raise ValueError(f"Product {product_id} not found")
            
            if not product.track_inventory:
                return product
            
            # Validate reservation exists
            if product.reserved_stock < quantity:
                raise ValueError(
                    f"Insufficient reserved stock for product {product.sku}. "
                    f"Reserved: {product.reserved_stock}, Required: {quantity}"
                )
            
            # Update both actual stock and reservation
            old_stock = product.stock_quantity
            old_reserved = product.reserved_stock
            
            new_stock = old_stock - quantity
            new_reserved = old_reserved - quantity
            
            product.stock_quantity = new_stock
            product.reserved_stock = new_reserved
            product.updated_at = datetime.now(timezone.utc)
            
            # Create inventory log
            inventory_log = InventoryLog(
                product_id=product_id,
                quantity_change=-quantity,
                quantity_before=old_stock,
                quantity_after=new_stock,
                log_type=InventoryLogType.SALE.value,
                reason=f"Confirmed sale of {quantity} units for order {order_id}",
                reference_id=order_id,
                reference_type='order_confirmation',
                user_id=user_id
            )
            
            db.add(inventory_log)
            
            # Create audit log
            audit_log = AuditLog(
                action=AuditAction.INVENTORY_ADJUST.value,
                table_name='products',
                record_id=product_id,
                user_id=user_id,
                description=f"Confirmed sale of {quantity} units of product {product.sku} for order {order_id}",
                old_values=f"{{'stock_quantity': {old_stock}, 'reserved_stock': {old_reserved}}}",
                new_values=f"{{'stock_quantity': {new_stock}, 'reserved_stock': {new_reserved}}}"
            )
            
            db.add(audit_log)
            db.refresh(product)
            
            return product
    
    @staticmethod
    def bulk_reserve_inventory(
        db: Session,
        reservation_items: List[Dict[str, Any]],
        order_id: int,
        user_id: int
    ) -> List[Product]:
        """Reserve multiple products in a single transaction"""
        
        with InventoryReservationService.transaction_scope(db):
            reserved_products = []
            
            for item in reservation_items:
                product = InventoryReservationService.reserve_inventory_with_lock(
                    db=db,
                    product_id=item['product_id'],
                    quantity=item['quantity'],
                    order_id=order_id,
                    user_id=user_id
                )
                reserved_products.append(product)
            
            return reserved_products
    
    @staticmethod
    def bulk_release_reservations(
        db: Session,
        reservation_items: List[Dict[str, Any]],
        order_id: int,
        user_id: int,
        reason: str = "Order cancelled"
    ) -> List[Product]:
        """Release multiple reservations in a single transaction"""
        
        with InventoryReservationService.transaction_scope(db):
            released_products = []
            
            for item in reservation_items:
                product = InventoryReservationService.release_reservation_with_lock(
                    db=db,
                    product_id=item['product_id'],
                    quantity=item['quantity'],
                    order_id=order_id,
                    user_id=user_id,
                    reason=reason
                )
                released_products.append(product)
            
            return released_products
    
    @staticmethod
    def bulk_confirm_reservations(
        db: Session,
        reservation_items: List[Dict[str, Any]],
        order_id: int,
        user_id: int
    ) -> List[Product]:
        """Confirm multiple reservations in a single transaction"""
        
        with InventoryReservationService.transaction_scope(db):
            confirmed_products = []
            
            for item in reservation_items:
                product = InventoryReservationService.confirm_reservation_with_lock(
                    db=db,
                    product_id=item['product_id'],
                    quantity=item['quantity'],
                    order_id=order_id,
                    user_id=user_id
                )
                confirmed_products.append(product)
            
            return confirmed_products
    
    @staticmethod
    def get_available_stock(db: Session, product_id: int) -> int:
        """Get available stock (actual - reserved)"""
        
        product = db.execute(
            select(Product.stock_quantity, Product.reserved_stock, Product.track_inventory)
            .where(Product.id == product_id)
        ).first()
        
        if not product:
            raise ValueError(f"Product {product_id} not found")
        
        stock_quantity, reserved_stock, track_inventory = product
        
        if not track_inventory:
            return 999999  # Unlimited stock for non-tracked items
        
        return max(0, stock_quantity - reserved_stock)
    
    @staticmethod
    def check_reservation_availability(
        db: Session,
        product_id: int,
        required_quantity: int
    ) -> bool:
        """Check if product has sufficient available stock for reservation"""
        
        try:
            available_stock = InventoryReservationService.get_available_stock(db, product_id)
            return available_stock >= required_quantity
        except ValueError:
            return False
    
    @staticmethod
    def get_reservation_report(db: Session) -> List[Dict[str, Any]]:
        """Get comprehensive reservation report"""
        
        results = db.execute(
            select(
                Product.id,
                Product.name,
                Product.sku,
                Product.stock_quantity,
                Product.reserved_stock,
                Product.track_inventory,
                Product.allow_backorder,
                (Product.stock_quantity - Product.reserved_stock).label('available_stock')
            ).where(
                Product.status == ProductStatus.ACTIVE,
                Product.track_inventory == True
            ).order_by(
                Product.reserved_stock.desc()
            )
        ).all()
        
        return [
            {
                'id': row.id,
                'name': row.name,
                'sku': row.sku,
                'stock_quantity': row.stock_quantity,
                'reserved_stock': row.reserved_stock,
                'available_stock': row.available_stock,
                'track_inventory': row.track_inventory,
                'allow_backorder': row.allow_backorder,
                'reservation_ratio': (row.reserved_stock / row.stock_quantity * 100) if row.stock_quantity > 0 else 0
            }
            for row in results
        ]
