from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from app.models.order import Order
from app.models.order_item import OrderItem
from app.schemas.order import OrderCreate
from typing import Optional, List
from decimal import Decimal
import uuid
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


def get_order(db: Session, order_id: int) -> Optional[Order]:
    return db.query(Order).filter(Order.id == order_id).first()


def get_order_by_number(db: Session, order_number: str) -> Optional[Order]:
    return db.query(Order).filter(Order.order_number == order_number).first()


def get_orders(
    db: Session, 
    skip: int = 0, 
    limit: int = 100,
    user_id: Optional[int] = None
) -> List[Order]:
    query = db.query(Order)
    if user_id:
        query = query.filter(Order.user_id == user_id)
    return query.order_by(Order.created_at.desc()).offset(skip).limit(limit).all()


def create_order(db: Session, order: OrderCreate, user_id: Optional[int] = None) -> Order:
    """FORTIFIED: Create order with proper transaction handling and inventory locking."""
    # FORTIFIED: Use context manager for automatic rollback on failure
    try:
        # Generate unique order number
        order_number = f"ORD-{datetime.now().strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}"
        
        # FORTIFIED: Use Decimal for all monetary calculations to avoid float precision errors
        subtotal = Decimal('0')
        for item in order.order_items:
            subtotal += item.product_price * item.quantity
        
        tax_amount = subtotal * Decimal('0.08')  # 8% tax rate
        total_amount = subtotal + tax_amount + order.shipping_cost
        
        # Create order
        db_order = Order(
            order_number=order_number,
            user_id=user_id,
            customer_email=order.customer_email,
            customer_phone=order.customer_phone,
            shipping_address=order.shipping_address,
            shipping_method=order.shipping_method,
            shipping_cost=order.shipping_cost,
            subtotal=subtotal,
            tax_amount=tax_amount,
            total_amount=total_amount,
            order_notes=order.order_notes
        )
        
        db.add(db_order)
        db.flush()  # Get the order ID without committing
        
        # FORTIFIED: Process order items with inventory locking
        for item_data in order.order_items:
            # FORTIFIED: Lock product row to prevent concurrent overselling
            from app.crud.product import get_product_for_update
            product = get_product_for_update(db, item_data.product_id)
            
            if not product:
                raise ValueError(f"Product {item_data.product_id} not found")
            
            # FORTIFIED: Check inventory under lock to prevent race condition
            if product.track_inventory and not product.allow_backorder:
                if product.stock_quantity < item_data.quantity:
                    raise ValueError(
                        f"Insufficient inventory for product {product.name}. "
                        f"Requested: {item_data.quantity}, Available: {product.stock_quantity}"
                    )
                product.stock_quantity -= item_data.quantity
            
            # Create order item with product snapshot
            order_item = OrderItem(
                order_id=db_order.id,
                product_id=item_data.product_id,
                product_name=product.name,
                product_sku=product.sku,
                product_price=item_data.product_price,
                quantity=item_data.quantity,
                total_price=item_data.product_price * item_data.quantity
            )
            db.add(order_item)
        
        # FORTIFIED: Single atomic commit - all or nothing
        db.commit()
        db.refresh(db_order)
        return db_order
        
    except Exception as e:
        # FORTIFIED: Always rollback on error to prevent partial state
        db.rollback()
        logger.error(f"Order creation failed: {e}")
        raise


def update_order_status(db: Session, order_id: int, status: str, admin_notes: Optional[str] = None) -> Optional[Order]:
    order = get_order(db, order_id)
    if order:
        order.status = status
        if admin_notes:
            order.admin_notes = admin_notes
        db.commit()
        db.refresh(order)
    return order


def update_payment_status(db: Session, order_id: int, payment_status: str, payment_method: Optional[str] = None) -> Optional[Order]:
    order = get_order(db, order_id)
    if order:
        order.payment_status = payment_status
        if payment_method:
            order.payment_method = payment_method
        db.commit()
        db.refresh(order)
    return order


def cancel_order(db: Session, order_id: int) -> Optional[Order]:
    """FORTIFIED: Cancel order with proper transaction handling and inventory restoration."""
    try:
        order = get_order(db, order_id)
        if order and order.status not in ["shipped", "delivered"]:
            # FORTIFIED: Restore inventory with proper locking
            for item in order.order_items:
                from app.crud.product import get_product_for_update
                product = get_product_for_update(db, item.product_id)
                if product and product.track_inventory:
                    product.stock_quantity += item.quantity
            
            order.status = "cancelled"
            order.payment_status = "refunded" if order.payment_status == "paid" else "cancelled"
            db.commit()
            db.refresh(order)
        return order
    except Exception as e:
        db.rollback()
        logger.error(f"Order cancellation failed: {e}")
        raise


def get_user_orders(db: Session, user_id: int, skip: int = 0, limit: int = 50) -> List[Order]:
    return db.query(Order).filter(
        Order.user_id == user_id
    ).order_by(Order.created_at.desc()).offset(skip).limit(limit).all()
