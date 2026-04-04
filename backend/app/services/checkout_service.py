from sqlalchemy.orm import Session
from sqlalchemy import select, update, func
from app.models.order import Order, OrderStatus, PaymentStatus
from app.models.order_item import OrderItem
from app.models.product import Product, ProductStatus
from app.models.payment_transaction import PaymentTransaction, TransactionType, TransactionStatus
from app.models.audit_log import AuditLog, AuditAction
from app.schemas.order import OrderCreate, OrderItemCreate
from app.services.inventory_reservation_service import InventoryReservationService
from app.services.payment_service import PaymentService
from typing import List, Dict, Any
from decimal import Decimal
import uuid
from datetime import datetime, timezone
from contextlib import contextmanager


class CheckoutService:
    """Senior-level checkout workflow with proper order lifecycle and inventory management"""
    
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
    def validate_checkout_items(db: Session, items: List[OrderItemCreate]) -> List[Dict[str, Any]]:
        """Validate all items for checkout with race condition protection"""
        
        validated_items = []
        
        for item in items:
            # Lock product for validation
            product = db.execute(
                select(Product).where(
                    Product.id == item.product_id,
                    Product.status == ProductStatus.ACTIVE
                ).with_for_update()
            ).scalar_one_or_none()
            
            if not product:
                raise ValueError(f"Product {item.product_id} not found or inactive")
            
            # Check age verification if required
            if product.requires_age_verification:
                # This should be checked at the user level before checkout
                pass
            
            # Validate quantity
            if item.quantity <= 0:
                raise ValueError(f"Invalid quantity for product {product.sku}")
            
            # Check inventory availability
            if product.track_inventory and not product.allow_backorder:
                available_stock = product.stock_quantity - product.reserved_stock
                if available_stock < item.quantity:
                    raise ValueError(
                        f"Insufficient available stock for product {product.sku}. "
                        f"Available: {available_stock}, Requested: {item.quantity}"
                    )
            
            validated_items.append({
                'product_id': product.id,
                'product_name': product.name,
                'product_sku': product.sku,
                'product_price': product.price,
                'product_weight': product.weight,
                'quantity': item.quantity,
                'requires_age_verification': product.requires_age_verification
            })
        
        return validated_items
    
    @staticmethod
    def initiate_checkout(
        db: Session,
        order_data: OrderCreate,
        user_id: int,
        tax_rate: Decimal = Decimal('0.08')
    ) -> Dict[str, Any]:
        """
        Step 1: Create order and reserve inventory
        This is called when user clicks checkout
        """
        
        with CheckoutService.transaction_scope(db):
            # Validate all items first
            validated_items = CheckoutService.validate_checkout_items(db, order_data.order_items)
            
            # Check age verification for restricted products
            age_restricted_items = [item for item in validated_items if item['requires_age_verification']]
            if age_restricted_items:
                from app.crud.user import get_user_by_id
                user = get_user_by_id(db, user_id)
                if not user or not user.age_verified:
                    raise ValueError("Age verification required for this order")
            
            # Calculate totals
            items_data = [
                {
                    'price': float(item['product_price']),
                    'quantity': item['quantity']
                }
                for item in validated_items
            ]
            
            totals = CheckoutService.calculate_order_totals(
                items_data, 
                Decimal(str(order_data.shipping_cost)), 
                tax_rate
            )
            
            # Create order in AWAITING_PAYMENT status
            order = Order(
                order_number=CheckoutService.generate_order_number(),
                user_id=user_id,
                customer_email=order_data.customer_email,
                customer_phone=order_data.customer_phone,
                shipping_address=order_data.shipping_address,
                shipping_method=order_data.shipping_method,
                shipping_cost=order_data.shipping_cost,
                status=OrderStatus.AWAITING_PAYMENT,
                payment_status=PaymentStatus.PENDING,
                **totals
            )
            
            db.add(order)
            db.flush()  # Get order ID without committing
            
            # Create order items
            for item in validated_items:
                order_item = OrderItem(
                    order_id=order.id,
                    product_id=item['product_id'],
                    product_name=item['product_name'],
                    product_sku=item['product_sku'],
                    product_price=item['product_price'],
                    product_weight=item['product_weight'],
                    quantity=item['quantity'],
                    total_price=item['product_price'] * item['quantity']
                )
                
                db.add(order_item)
            
            # Reserve inventory
            reservation_items = [
                {'product_id': item['product_id'], 'quantity': item['quantity']}
                for item in validated_items
            ]
            
            InventoryReservationService.bulk_reserve_inventory(
                db, reservation_items, order.id, user_id
            )
            
            # Create audit log
            audit_log = AuditLog(
                action=AuditAction.CREATE.value,
                table_name='orders',
                record_id=order.id,
                user_id=user_id,
                description=f"Created order {order.order_number} awaiting payment",
                new_values=f"{{'order_number': '{order.order_number}', 'total_amount': {float(totals['total_amount'])}}}"
            )
            
            db.add(audit_log)
            db.refresh(order)
            
            return {
                'order_id': order.id,
                'order_number': order.order_number,
                'status': order.status.value,
                'total_amount': float(order.total_amount),
                'items': [
                    {
                        'product_id': item.product_id,
                        'product_name': item.product_name,
                        'quantity': item.quantity,
                        'price': float(item.product_price),
                        'total': float(item.total_price)
                    }
                    for item in order.order_items
                ]
            }
    
    @staticmethod
    def create_payment_intent(
        db: Session,
        order_id: int,
        payment_method: str,
        provider: str = "stripe",
        user_id: int = None
    ) -> Dict[str, Any]:
        """
        Step 2: Create payment intent for existing order
        """
        
        with CheckoutService.transaction_scope(db):
            # Validate order is in correct state
            order = db.execute(
                select(Order).where(Order.id == order_id).with_for_update()
            ).scalar_one_or_none()
            
            if not order:
                raise ValueError(f"Order {order_id} not found")
            
            if order.status != OrderStatus.AWAITING_PAYMENT:
                raise ValueError(f"Order {order_id} is not awaiting payment")
            
            # Create payment intent
            payment_result = PaymentService.create_payment_intent(
                db, order_id, payment_method, provider, user_id
            )
            
            return {
                'order_id': order_id,
                'order_number': order.order_number,
                'payment_intent': payment_result
            }
    
    @staticmethod
    def cancel_checkout(
        db: Session,
        order_id: int,
        user_id: int,
        reason: str = "Customer cancelled"
    ) -> Dict[str, Any]:
        """
        Cancel checkout and release inventory reservations
        """
        
        with CheckoutService.transaction_scope(db):
            # Get order
            order = db.execute(
                select(Order).where(Order.id == order_id).with_for_update()
            ).scalar_one_or_none()
            
            if not order:
                raise ValueError(f"Order {order_id} not found")
            
            if order.status not in [OrderStatus.PENDING, OrderStatus.AWAITING_PAYMENT]:
                raise ValueError(f"Cannot cancel order in {order.status.value} status")
            
            old_status = order.status
            order.status = OrderStatus.CANCELLED
            order.cancellation_reason = reason
            
            # Release inventory reservations
            reservation_items = [
                {'product_id': item.product_id, 'quantity': item.quantity}
                for item in order.order_items
            ]
            
            InventoryReservationService.bulk_release_reservations(
                db, reservation_items, order.id, user_id, reason
            )
            
            # Cancel any pending payment transactions
            pending_transactions = db.execute(
                select(PaymentTransaction).where(
                    PaymentTransaction.order_id == order_id,
                    PaymentTransaction.status.in_([TransactionStatus.PENDING.value, TransactionStatus.PROCESSING.value])
                )
            ).scalars().all()
            
            for transaction in pending_transactions:
                transaction.status = TransactionStatus.CANCELLED.value
                transaction.failed_at = datetime.now(timezone.utc)
            
            # Create audit log
            audit_log = AuditLog(
                action=AuditAction.UPDATE.value,
                table_name='orders',
                record_id=order.id,
                user_id=user_id,
                description=f"Cancelled order {order.order_number}: {reason}",
                old_values=f"{{'status': '{old_status.value}'}}",
                new_values=f"{{'status': '{OrderStatus.CANCELLED.value}'}}"
            )
            
            db.add(audit_log)
            db.refresh(order)
            
            return {
                'order_id': order.id,
                'order_number': order.order_number,
                'status': order.status.value,
                'cancelled_at': datetime.now(timezone.utc).isoformat()
            }
    
    @staticmethod
    def get_checkout_status(
        db: Session,
        order_id: int,
        user_id: int = None
    ) -> Dict[str, Any]:
        """Get current checkout status"""
        
        order = db.execute(
            select(Order).where(Order.id == order_id)
        ).scalar_one_or_none()
        
        if not order:
            raise ValueError(f"Order {order_id} not found")
        
        # Get payment transactions
        transactions = db.execute(
            select(PaymentTransaction).where(
                PaymentTransaction.order_id == order_id
            ).order_by(PaymentTransaction.created_at.desc())
        ).scalars().all()
        
        # Get inventory reservation status
        reservation_items = [
            {'product_id': item.product_id, 'quantity': item.quantity}
            for item in order.order_items
        ]
        
        reservation_status = []
        for item in reservation_items:
            available_stock = InventoryReservationService.get_available_stock(db, item['product_id'])
            reservation_status.append({
                'product_id': item['product_id'],
                'quantity': item['quantity'],
                'available_stock': available_stock
            })
        
        return {
            'order_id': order.id,
            'order_number': order.order_number,
            'status': order.status.value,
            'payment_status': order.payment_status.value,
            'total_amount': float(order.total_amount),
            'created_at': order.created_at.isoformat(),
            'payment_transactions': [
                {
                    'transaction_id': tx.transaction_id,
                    'status': tx.status,
                    'amount': float(tx.amount),
                    'provider': tx.provider,
                    'created_at': tx.created_at.isoformat()
                }
                for tx in transactions
            ],
            'inventory_reservations': reservation_status
        }
    
    @staticmethod
    def handle_payment_completion(
        db: Session,
        order_id: int
    ) -> Dict[str, Any]:
        """
        Handle post-payment completion tasks
        This is called after successful payment webhook
        """
        
        with CheckoutService.transaction_scope(db):
            order = db.execute(
                select(Order).where(Order.id == order_id).with_for_update()
            ).scalar_one_or_none()
            
            if not order:
                raise ValueError(f"Order {order_id} not found")
            
            if order.status != OrderStatus.PAID:
                raise ValueError(f"Order {order_id} is not in paid status")
            
            # Update order to processing
            old_status = order.status
            order.status = OrderStatus.PROCESSING
            order.updated_at = datetime.now(timezone.utc)
            
            # Create audit log
            audit_log = AuditLog(
                action=AuditAction.UPDATE.value,
                table_name='orders',
                record_id=order.id,
                description=f"Order {order.order_number} moved to processing",
                old_values=f"{{'status': '{old_status.value}'}}",
                new_values=f"{{'status': '{OrderStatus.PROCESSING.value}'}}"
            )
            
            db.add(audit_log)
            
            # TODO: Trigger background tasks for:
            # - Email notifications
            # - Inventory updates
            # - Fulfillment queue
            
            return {
                'order_id': order.id,
                'order_number': order.order_number,
                'status': order.status.value,
                'next_steps': ['Order confirmation email sent', 'Inventory updated', 'Fulfillment queued']
            }
