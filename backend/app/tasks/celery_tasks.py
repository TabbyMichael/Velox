from celery import Celery
from app.core.config import settings
from app.services.email_service import EmailService
from app.services.inventory_service import InventoryService
from app.db.session import SessionLocal
import logging

logger = logging.getLogger(__name__)

# Create Celery app
celery_app = Celery(
    "smokeshop_tasks",
    broker=settings.REDIS_URL or "redis://localhost:6379/0",
    backend=settings.REDIS_URL or "redis://localhost:6379/0"
)

# Configure Celery
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=30 * 60,  # 30 minutes
    task_soft_time_limit=25 * 60,  # 25 minutes
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=1000,
)


@celery_app.task(bind=True, max_retries=3)
def send_order_confirmation_email(self, order_id: int, customer_email: str):
    """Send order confirmation email"""
    try:
        db = SessionLocal()
        try:
            from app.crud.order import get_order
            order = get_order(db, order_id)
            
            if order:
                order_details = {
                    'order_number': order.order_number,
                    'total_amount': float(order.total_amount),
                    'items': [
                        {
                            'product_name': item.product_name,
                            'quantity': item.quantity,
                            'price': float(item.product_price)
                        }
                        for item in order.order_items
                    ]
                }
                
                success = EmailService.send_order_confirmation(
                    customer_email=customer_email,
                    order_number=order.order_number,
                    order_details=order_details
                )
                
                if success:
                    logger.info(f"Order confirmation email sent for order {order_id}")
                else:
                    logger.error(f"Failed to send order confirmation email for order {order_id}")
                    
        finally:
            db.close()
            
    except Exception as exc:
        logger.error(f"Error sending order confirmation email: {exc}")
        # Retry with exponential backoff
        raise self.retry(exc=exc, countdown=60 * (2 ** self.request.retries))


@celery_app.task(bind=True, max_retries=3)
def send_payment_failed_email(self, order_id: int, customer_email: str):
    """Send payment failed email"""
    try:
        db = SessionLocal()
        try:
            from app.crud.order import get_order
            order = get_order(db, order_id)
            
            if order:
                success = EmailService.send_order_confirmation(
                    customer_email=customer_email,
                    order_number=order.order_number,
                    order_details={
                        'order_number': order.order_number,
                        'total_amount': float(order.total_amount),
                        'status': 'payment_failed',
                        'message': 'Your payment could not be processed. Please try again or contact support.'
                    }
                )
                
                if success:
                    logger.info(f"Payment failed email sent for order {order_id}")
                else:
                    logger.error(f"Failed to send payment failed email for order {order_id}")
                    
        finally:
            db.close()
            
    except Exception as exc:
        logger.error(f"Error sending payment failed email: {exc}")
        raise self.retry(exc=exc, countdown=60 * (2 ** self.request.retries))


@celery_app.task(bind=True, max_retries=3)
def send_order_shipped_email(self, order_id: int, customer_email: str, tracking_number: str):
    """Send order shipped email"""
    try:
        db = SessionLocal()
        try:
            from app.crud.order import get_order
            order = get_order(db, order_id)
            
            if order:
                success = EmailService.send_order_confirmation(
                    customer_email=customer_email,
                    order_number=order.order_number,
                    order_details={
                        'order_number': order.order_number,
                        'tracking_number': tracking_number,
                        'status': 'shipped',
                        'message': f'Your order has been shipped! Tracking number: {tracking_number}'
                    }
                )
                
                if success:
                    logger.info(f"Order shipped email sent for order {order_id}")
                else:
                    logger.error(f"Failed to send order shipped email for order {order_id}")
                    
        finally:
            db.close()
            
    except Exception as exc:
        logger.error(f"Error sending order shipped email: {exc}")
        raise self.retry(exc=exc, countdown=60 * (2 ** self.request.retries))


@celery_app.task
def update_low_stock_alerts():
    """Check for low stock and send alerts"""
    try:
        db = SessionLocal()
        try:
            low_stock_products = InventoryService.get_low_stock_products(db)
            
            if low_stock_products:
                # TODO: Send alert to admin
                logger.warning(f"Low stock alert for {len(low_stock_products)} products")
                
                for product in low_stock_products:
                    logger.warning(
                        f"Low stock: {product.name} (SKU: {product.sku}) - "
                        f"Stock: {product.stock_quantity}"
                    )
                    
        finally:
            db.close()
            
    except Exception as exc:
        logger.error(f"Error updating low stock alerts: {exc}")


@celery_app.task
def generate_daily_sales_report():
    """Generate daily sales report"""
    try:
        db = SessionLocal()
        try:
            from datetime import date, timedelta
            from app.crud.order import get_orders
            
            today = date.today()
            yesterday = today - timedelta(days=1)
            
            # Get yesterday's orders
            orders = get_orders(db, skip=0, limit=1000)
            yesterday_orders = [
                order for order in orders 
                if order.created_at.date() == yesterday
            ]
            
            total_sales = sum(order.total_amount for order in yesterday_orders)
            total_orders = len(yesterday_orders)
            
            report = {
                'date': yesterday.isoformat(),
                'total_orders': total_orders,
                'total_sales': float(total_sales),
                'average_order_value': float(total_sales / total_orders) if total_orders > 0 else 0
            }
            
            logger.info(f"Daily sales report for {yesterday}: {report}")
            
            # TODO: Send report to admin
            
        finally:
            db.close()
            
    except Exception as exc:
        logger.error(f"Error generating daily sales report: {exc}")


@celery_app.task
def cleanup_expired_reservations():
    """Clean up expired inventory reservations"""
    try:
        db = SessionLocal()
        try:
            from datetime import datetime, timedelta
            from app.models.order import Order, OrderStatus
            
            # Find orders awaiting payment for more than 30 minutes
            cutoff_time = datetime.utcnow() - timedelta(minutes=30)
            
            expired_orders = db.execute(
                select(Order).where(
                    Order.status == OrderStatus.AWAITING_PAYMENT,
                    Order.created_at < cutoff_time
                )
            ).scalars().all()
            
            for order in expired_orders:
                # Cancel expired order
                from app.services.checkout_service import CheckoutService
                CheckoutService.cancel_checkout(
                    db, order.id, order.user_id, "Payment timeout"
                )
                
                logger.info(f"Cancelled expired order {order.order_number}")
                
        finally:
            db.close()
            
    except Exception as exc:
        logger.error(f"Error cleaning up expired reservations: {exc}")


# Schedule periodic tasks
from celery.schedules import crontab

celery_app.conf.beat_schedule = {
    'update-low-stock-alerts': {
        'task': 'app.tasks.celery_tasks.update_low_stock_alerts',
        'schedule': crontab(minute=0, hour='*/6'),  # Every 6 hours
    },
    'daily-sales-report': {
        'task': 'app.tasks.celery_tasks.generate_daily_sales_report',
        'schedule': crontab(minute=0, hour=1),  # 1 AM daily
    },
    'cleanup-expired-reservations': {
        'task': 'app.tasks.celery_tasks.cleanup_expired_reservations',
        'schedule': crontab(minute='*/10'),  # Every 10 minutes
    },
}
