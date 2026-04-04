from sqlalchemy.orm import Session
from sqlalchemy import select, update, func
from app.models.order import Order, OrderStatus, PaymentStatus
from app.models.order_item import OrderItem
from app.models.product import Product, ProductStatus
from app.models.inventory_log import InventoryLog, InventoryLogType
from app.models.audit_log import AuditLog, AuditAction
from app.schemas.order import OrderCreate
from typing import List, Dict, Any
from decimal import Decimal
from datetime import datetime, timezone
import uuid
from contextlib import contextmanager


class OrderService:
    """Senior-level order management with proper transaction handling"""
    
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
    def generate_order_number() -> str:
        """Generate unique order number"""
        timestamp = datetime.now().strftime("%Y%m%d")
        unique_id = str(uuid.uuid4())[:8].upper()
        return f"ORD-{timestamp}-{unique_id}"
    
    @staticmethod
    def calculate_order_totals(items: List[Dict[str, Any]], shipping_cost: Decimal = Decimal('0.00'), tax_rate: Decimal = Decimal('0.08')) -> Dict[str, Decimal]:
        """Calculate order totals with proper decimal handling"""
        subtotal = sum(Decimal(str(item['price'])) * item['quantity'] for item in items)
        tax_amount = subtotal * tax_rate
        total_amount = subtotal + tax_amount + shipping_cost
        
        return {
            'subtotal': subtotal,
            'tax_amount': tax_amount,
            'shipping_amount': shipping_cost,
            'total_amount': total_amount
        }
    
    @staticmethod
    def create_order_with_transaction(
        db: Session, 
        order_data: OrderCreate, 
        user_id: int,
        tax_rate: Decimal = Decimal('0.08')
    ) -> Order:
        """Create order with proper transaction handling and inventory management"""
        
        with OrderService.transaction_scope(db):
            # Generate order number
            order_number = OrderService.generate_order_number()
            
            # Validate and lock products for inventory check
            product_ids = [item.product_id for item in order_data.order_items]
            products = db.execute(
                select(Product).where(
                    Product.id.in_(product_ids),
                    Product.status == ProductStatus.ACTIVE
                ).with_for_update()  # This locks the rows for inventory check
            ).scalars().all()
            
            product_dict = {p.id: p for p in products}
            
            # Validate all products exist and have sufficient inventory
            for item in order_data.order_items:
                product = product_dict.get(item.product_id)
                if not product:
                    raise ValueError(f"Product {item.product_id} not found or inactive")
                
                if product.track_inventory and not product.allow_backorder:
                    if product.stock_quantity < item.quantity:
                        raise ValueError(f"Insufficient stock for product {product.sku}")
            
            # Calculate totals
            items_data = [
                {
                    'price': float(product_dict[item.product_id].price),
                    'quantity': item.quantity
                }
                for item in order_data.order_items
            ]
            
            totals = OrderService.calculate_order_totals(
                items_data, 
                Decimal(str(order_data.shipping_cost)), 
                tax_rate
            )
            
            # Create order
            order = Order(
                order_number=order_number,
                user_id=user_id,
                customer_email=order_data.customer_email,
                customer_phone=order_data.customer_phone,
                shipping_address=order_data.shipping_address,
                shipping_method=order_data.shipping_method,
                shipping_cost=order_data.shipping_cost,
                status=OrderStatus.PENDING,
                payment_status=PaymentStatus.PENDING,
                **totals
            )
            
            db.add(order)
            db.flush()  # Get order ID without committing
            
            # Create order items and update inventory
            for item in order_data.order_items:
                product = product_dict[item.product_id]
                
                # Create order item with product snapshot
                order_item = OrderItem(
                    order_id=order.id,
                    product_id=product.id,
                    product_name=product.name,
                    product_sku=product.sku,
                    product_price=product.price,
                    product_weight=product.weight,
                    quantity=item.quantity,
                    total_price=product.price * item.quantity
                )
                
                db.add(order_item)
                
                # Update inventory if tracking is enabled
                if product.track_inventory:
                    old_quantity = product.stock_quantity
                    new_quantity = old_quantity - item.quantity
                    
                    # Update product stock
                    product.stock_quantity = new_quantity
                    
                    # Create inventory log
                    inventory_log = InventoryLog(
                        product_id=product.id,
                        quantity_change=-item.quantity,
                        quantity_before=old_quantity,
                        quantity_after=new_quantity,
                        log_type=InventoryLogType.SALE.value,
                        reference_id=order.id,
                        reference_type='order',
                        user_id=user_id
                    )
                    
                    db.add(inventory_log)
            
            # Create audit log
            audit_log = AuditLog(
                action=AuditAction.CREATE.value,
                table_name='orders',
                record_id=order.id,
                user_id=user_id,
                description=f"Created order {order_number}",
                new_values=f"{{'order_number': '{order_number}', 'total_amount': {float(totals['total_amount'])}}}"
            )
            
            db.add(audit_log)
            
            # Refresh to get generated values
            db.refresh(order)
            
            return order
    
    @staticmethod
    def update_order_status_with_audit(
        db: Session,
        order_id: int,
        new_status: OrderStatus,
        user_id: int,
        admin_notes: str = None
    ) -> Order:
        """Update order status with proper audit logging"""
        
        with OrderService.transaction_scope(db):
            # Get current order
            order = db.execute(
                select(Order).where(Order.id == order_id).with_for_update()
            ).scalar_one_or_none()
            
            if not order:
                raise ValueError(f"Order {order_id} not found")
            
            old_status = order.status
            
            # Validate status transition
            if not OrderService._is_valid_status_transition(old_status, new_status):
                raise ValueError(f"Invalid status transition from {old_status.value} to {new_status.value}")
            
            # Update order
            order.status = new_status
            if admin_notes:
                order.admin_notes = admin_notes
            
            # Update timestamps based on status
            if new_status == OrderStatus.SHIPPED and not order.shipped_at:
                order.shipped_at = datetime.now(timezone.utc)
            elif new_status == OrderStatus.DELIVERED and not order.delivered_at:
                order.delivered_at = datetime.now(timezone.utc)
            
            # Create audit log
            audit_log = AuditLog(
                action=AuditAction.ORDER_STATUS_CHANGE.value,
                table_name='orders',
                record_id=order.id,
                user_id=user_id,
                description=f"Updated order {order.order_number} status from {old_status.value} to {new_status.value}",
                old_values=f"{{'status': '{old_status.value}'}}",
                new_values=f"{{'status': '{new_status.value}'}}"
            )
            
            db.add(audit_log)
            db.refresh(order)
            
            return order
    
    @staticmethod
    def _is_valid_status_transition(old_status: OrderStatus, new_status: OrderStatus) -> bool:
        """Validate order status transitions with proper business logic"""
        
        valid_transitions = {
            OrderStatus.PENDING: [OrderStatus.AWAITING_PAYMENT, OrderStatus.CANCELLED],
            OrderStatus.AWAITING_PAYMENT: [OrderStatus.PAID, OrderStatus.FAILED, OrderStatus.CANCELLED],
            OrderStatus.CONFIRMED: [OrderStatus.PAID, OrderStatus.CANCELLED],
            OrderStatus.PAID: [OrderStatus.PROCESSING, OrderStatus.CANCELLED],
            OrderStatus.PROCESSING: [OrderStatus.SHIPPED, OrderStatus.CANCELLED],
            OrderStatus.SHIPPED: [OrderStatus.DELIVERED],
            OrderStatus.DELIVERED: [OrderStatus.REFUNDED],
            OrderStatus.FAILED: [OrderStatus.AWAITING_PAYMENT, OrderStatus.CANCELLED],
            OrderStatus.CANCELLED: [OrderStatus.REFUNDED],
            OrderStatus.REFUNDED: [],  # Terminal state
        }
        
        return new_status in valid_transitions.get(old_status, [])
    
    @staticmethod
    def cancel_order_with_restock(
        db: Session,
        order_id: int,
        user_id: int,
        cancellation_reason: str = None
    ) -> Order:
        """Cancel order and restock inventory with proper transaction handling"""
        
        with OrderService.transaction_scope(db):
            # Get order with items
            order = db.execute(
                select(Order).where(Order.id == order_id).with_for_update()
            ).scalar_one_or_none()
            
            if not order:
                raise ValueError(f"Order {order_id} not found")
            
            if order.status not in [OrderStatus.PENDING, OrderStatus.AWAITING_PAYMENT, OrderStatus.CONFIRMED, OrderStatus.PAID]:
                raise ValueError(f"Cannot cancel order in {order.status.value} status")
            
            # Restock inventory
            for item in order.order_items:
                product = db.execute(
                    select(Product).where(Product.id == item.product_id).with_for_update()
                ).scalar_one_or_none()
                
                if product and product.track_inventory:
                    old_quantity = product.stock_quantity
                    new_quantity = old_quantity + item.quantity
                    
                    # Update product stock
                    product.stock_quantity = new_quantity
                    
                    # Create inventory log
                    inventory_log = InventoryLog(
                        product_id=product.id,
                        quantity_change=item.quantity,
                        quantity_before=old_quantity,
                        quantity_after=new_quantity,
                        log_type=InventoryLogType.RETURNED.value,
                        reference_id=order.id,
                        reference_type='order_cancellation',
                        user_id=user_id
                    )
                    
                    db.add(inventory_log)
            
            # Update order
            order.status = OrderStatus.CANCELLED
            order.payment_status = PaymentStatus.REFUNDED if order.payment_status == PaymentStatus.PAID else PaymentStatus.CANCELLED
            order.cancellation_reason = cancellation_reason
            
            # Create audit log
            audit_log = AuditLog(
                action=AuditAction.UPDATE.value,
                table_name='orders',
                record_id=order.id,
                user_id=user_id,
                description=f"Cancelled order {order.order_number}",
                old_values=f"{{'status': 'pending'}}",
                new_values=f"{{'status': 'cancelled', 'cancellation_reason': '{cancellation_reason or ''}'}}"
            )
            
            db.add(audit_log)
            db.refresh(order)
            
            return order
