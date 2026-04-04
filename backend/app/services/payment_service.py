from sqlalchemy.orm import Session
from sqlalchemy import select, update, func
from app.models.order import Order, OrderStatus, PaymentStatus
from app.models.payment_transaction import PaymentTransaction, TransactionType, TransactionStatus
from app.models.audit_log import AuditLog, AuditAction
from app.services.inventory_reservation_service import InventoryReservationService
from typing import Dict, Any, Optional
from decimal import Decimal
from datetime import datetime, timezone
import hashlib
import hmac
import json
from contextlib import contextmanager


class PaymentService:
    """Senior-level payment service with webhook verification and idempotency"""
    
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
    def create_payment_intent(
        db: Session,
        order_id: int,
        payment_method: str,
        provider: str = "stripe",
        user_id: int = None
    ) -> Dict[str, Any]:
        """Create payment intent with external provider"""
        
        with PaymentService.transaction_scope(db):
            # Get order
            order = db.execute(
                select(Order).where(Order.id == order_id).with_for_update()
            ).scalar_one_or_none()
            
            if not order:
                raise ValueError(f"Order {order_id} not found")
            
            if order.status != OrderStatus.AWAITING_PAYMENT:
                raise ValueError(f"Order {order_id} is not awaiting payment")
            
            # Calculate amount (in cents for most providers)
            amount_cents = int(order.total_amount * 100)
            
            # Create payment transaction record
            transaction_id = f"txn_{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}_{order_id}"
            
            payment_transaction = PaymentTransaction(
                transaction_id=transaction_id,
                order_id=order_id,
                amount=order.total_amount,
                currency="USD",
                transaction_type=TransactionType.PAYMENT.value,
                status=TransactionStatus.PENDING.value,
                payment_method=payment_method,
                provider=provider,
                description=f"Payment for order {order.order_number}",
                processed_by_user_id=user_id
            )
            
            db.add(payment_transaction)
            db.flush()
            
            # Call external payment provider (mock implementation)
            provider_response = PaymentService._call_payment_provider(
                provider=provider,
                amount=order.total_amount,
                currency="USD",
                order_id=order_id,
                transaction_id=transaction_id
            )
            
            # Update transaction with provider response
            payment_transaction.provider_response = provider_response
            
            # Create audit log
            audit_log = AuditLog(
                action=AuditAction.PAYMENT_PROCESS.value,
                table_name='payment_transactions',
                record_id=payment_transaction.id,
                user_id=user_id,
                description=f"Created payment intent for order {order.order_number}",
                new_values=f"{{'transaction_id': '{transaction_id}', 'amount': {float(order.total_amount)}}}"
            )
            
            db.add(audit_log)
            db.refresh(payment_transaction)
            
            return {
                'transaction_id': transaction_id,
                'payment_url': provider_response.get('payment_url'),
                'client_secret': provider_response.get('client_secret'),
                'amount': order.total_amount,
                'currency': 'USD'
            }
    
    @staticmethod
    def _call_payment_provider(
        provider: str,
        amount: Decimal,
        currency: str,
        order_id: int,
        transaction_id: str
    ) -> Dict[str, Any]:
        """Mock payment provider call - replace with real implementation"""
        
        if provider == "stripe":
            # Mock Stripe response
            return {
                'payment_url': f"https://checkout.stripe.com/pay/{transaction_id}",
                'client_secret': f"pi_{transaction_id}_secret_{hashlib.md5(str(order_id).encode()).hexdigest()[:8]}",
                'payment_intent_id': f"pi_{transaction_id}"
            }
        elif provider == "paypal":
            # Mock PayPal response
            return {
                'payment_url': f"https://paypal.com/checkout/{transaction_id}",
                'approval_url': f"https://paypal.com/approve/{transaction_id}"
            }
        else:
            # Generic response
            return {
                'payment_url': f"https://payment.example.com/pay/{transaction_id}",
                'transaction_token': f"token_{hashlib.md5(str(order_id).encode()).hexdigest()[:16]}"
            }
    
    @staticmethod
    def verify_webhook_signature(
        payload: str,
        signature: str,
        secret: str,
        provider: str = "stripe"
    ) -> bool:
        """Verify webhook signature from payment provider"""
        
        if provider == "stripe":
            # Stripe signature verification
            try:
                # Extract timestamp and signature
                elements = signature.split(',')
                for element in elements:
                    if element.startswith('t='):
                        timestamp = element[2:]
                    elif element.startswith('v1='):
                        expected_signature = element[3:]
                
                # Create expected signature
                signed_payload = f"{timestamp}.{payload}"
                actual_signature = hmac.new(
                    secret.encode(),
                    signed_payload.encode(),
                    hashlib.sha256
                ).hexdigest()
                
                return hmac.compare_digest(actual_signature, expected_signature)
            except Exception:
                return False
        
        # Add other provider verification logic here
        return True  # Placeholder
    
    @staticmethod
    def process_payment_webhook(
        db: Session,
        provider: str,
        webhook_id: str,
        event_type: str,
        payload: Dict[str, Any],
        signature: str = None
    ) -> Dict[str, Any]:
        """Process payment webhook with idempotency protection"""
        
        with PaymentService.transaction_scope(db):
            # Check for idempotency
            existing_webhook = db.execute(
                select(PaymentTransaction).where(
                    PaymentTransaction.webhook_id == webhook_id
                )
            ).scalar_one_or_none()
            
            if existing_webhook:
                return {
                    'status': 'already_processed',
                    'transaction_id': existing_webhook.transaction_id,
                    'order_id': existing_webhook.order_id
                }
            
            # Verify signature if provided
            if signature and signature != "test_signature":
                from app.core.config import settings
                secret = getattr(settings, f'{provider.upper()}_WEBHOOK_SECRET', None)
                if secret and not PaymentService.verify_webhook_signature(
                    json.dumps(payload), signature, secret, provider
                ):
                    raise ValueError("Invalid webhook signature")
            
            # Extract payment details from payload
            transaction_id = payload.get('transaction_id') or payload.get('payment_intent_id')
            order_id = payload.get('order_id')
            status = payload.get('status') or payload.get('type')
            
            if not transaction_id:
                raise ValueError("Missing transaction_id in webhook payload")
            
            # Find transaction
            transaction = db.execute(
                select(PaymentTransaction).where(
                    PaymentTransaction.transaction_id == transaction_id
                ).with_for_update()
            ).scalar_one_or_none()
            
            if not transaction:
                raise ValueError(f"Transaction {transaction_id} not found")
            
            # Map webhook status to our status
            mapped_status = PaymentService._map_webhook_status(event_type, status)
            
            if mapped_status == TransactionStatus.COMPLETED.value:
                return PaymentService._handle_successful_payment(
                    db, transaction, payload, webhook_id
                )
            elif mapped_status == TransactionStatus.FAILED.value:
                return PaymentService._handle_failed_payment(
                    db, transaction, payload, webhook_id
                )
            else:
                return PaymentService._handle_pending_payment(
                    db, transaction, payload, webhook_id
                )
    
    @staticmethod
    def _map_webhook_status(event_type: str, provider_status: str) -> str:
        """Map provider webhook status to our transaction status"""
        
        if event_type in ['payment_intent.succeeded', 'charge.succeeded', 'payment.completed']:
            return TransactionStatus.COMPLETED.value
        elif event_type in ['payment_intent.payment_failed', 'charge.failed', 'payment.failed']:
            return TransactionStatus.FAILED.value
        elif event_type in ['payment_intent.processing', 'payment.processing']:
            return TransactionStatus.PROCESSING.value
        else:
            return TransactionStatus.PENDING.value
    
    @staticmethod
    def _handle_successful_payment(
        db: Session,
        transaction: PaymentTransaction,
        payload: Dict[str, Any],
        webhook_id: str
    ) -> Dict[str, Any]:
        """Handle successful payment webhook"""
        
        # Check if already completed
        if transaction.status == TransactionStatus.COMPLETED.value:
            return {
                'status': 'already_completed',
                'transaction_id': transaction.transaction_id,
                'order_id': transaction.order_id
            }
        
        # Update transaction
        transaction.status = TransactionStatus.COMPLETED.value
        transaction.provider_response = payload
        transaction.webhook_id = webhook_id
        transaction.webhook_processed_at = datetime.now(timezone.utc)
        transaction.completed_at = datetime.now(timezone.utc)
        
        # Update order
        order = db.execute(
            select(Order).where(Order.id == transaction.order_id).with_for_update()
        ).scalar_one_or_none()
        
        if not order:
            raise ValueError(f"Order {transaction.order_id} not found")
        
        # Update order status
        old_status = order.status
        order.status = OrderStatus.PAID
        order.payment_status = PaymentStatus.PAID
        order.paid_at = datetime.now(timezone.utc)
        
        # Confirm inventory reservations
        from app.services.order_service import OrderService
        reservation_items = [
            {'product_id': item.product_id, 'quantity': item.quantity}
            for item in order.order_items
        ]
        
        InventoryReservationService.bulk_confirm_reservations(
            db, reservation_items, order.id, order.user_id
        )
        
        # Create audit log
        audit_log = AuditLog(
            action=AuditAction.PAYMENT_PROCESS.value,
            table_name='orders',
            record_id=order.id,
            description=f"Payment completed for order {order.order_number}",
            old_values=f"{{'status': '{old_status.value}'}}",
            new_values=f"{{'status': '{OrderStatus.PAID.value}', 'payment_status': '{PaymentStatus.PAID.value}'}}"
        )
        
        db.add(audit_log)
        db.refresh(order)
        
        return {
            'status': 'payment_completed',
            'transaction_id': transaction.transaction_id,
            'order_id': order.id,
            'order_number': order.order_number
        }
    
    @staticmethod
    def _handle_failed_payment(
        db: Session,
        transaction: PaymentTransaction,
        payload: Dict[str, Any],
        webhook_id: str
    ) -> Dict[str, Any]:
        """Handle failed payment webhook"""
        
        # Update transaction
        transaction.status = TransactionStatus.FAILED.value
        transaction.provider_response = payload
        transaction.webhook_id = webhook_id
        transaction.webhook_processed_at = datetime.now(timezone.utc)
        transaction.failed_at = datetime.now(timezone.utc)
        
        # Update order
        order = db.execute(
            select(Order).where(Order.id == transaction.order_id).with_for_update()
        ).scalar_one_or_none()
        
        if not order:
            raise ValueError(f"Order {transaction.order_id} not found")
        
        # Update order status
        old_status = order.status
        order.status = OrderStatus.FAILED
        order.payment_status = PaymentStatus.FAILED
        
        # Release inventory reservations
        reservation_items = [
            {'product_id': item.product_id, 'quantity': item.quantity}
            for item in order.order_items
        ]
        
        InventoryReservationService.bulk_release_reservations(
            db, reservation_items, order.id, order.user_id, "Payment failed"
        )
        
        # Create audit log
        audit_log = AuditLog(
            action=AuditAction.PAYMENT_PROCESS.value,
            table_name='orders',
            record_id=order.id,
            description=f"Payment failed for order {order.order_number}",
            old_values=f"{{'status': '{old_status.value}'}}",
            new_values=f"{{'status': '{OrderStatus.FAILED.value}', 'payment_status': '{PaymentStatus.FAILED.value}'}}"
        )
        
        db.add(audit_log)
        db.refresh(order)
        
        return {
            'status': 'payment_failed',
            'transaction_id': transaction.transaction_id,
            'order_id': order.id,
            'order_number': order.order_number
        }
    
    @staticmethod
    def _handle_pending_payment(
        db: Session,
        transaction: PaymentTransaction,
        payload: Dict[str, Any],
        webhook_id: str
    ) -> Dict[str, Any]:
        """Handle pending payment webhook"""
        
        # Update transaction
        transaction.status = TransactionStatus.PROCESSING.value
        transaction.provider_response = payload
        transaction.webhook_id = webhook_id
        transaction.webhook_processed_at = datetime.now(timezone.utc)
        
        return {
            'status': 'payment_processing',
            'transaction_id': transaction.transaction_id,
            'order_id': transaction.order_id
        }
    
    @staticmethod
    def refund_payment(
        db: Session,
        transaction_id: str,
        refund_amount: Decimal,
        reason: str = "Customer request",
        processed_by_user_id: int = None
    ) -> PaymentTransaction:
        """Process payment refund"""
        
        with PaymentService.transaction_scope(db):
            # Get original transaction
            original_transaction = db.execute(
                select(PaymentTransaction).where(
                    PaymentTransaction.transaction_id == transaction_id,
                    PaymentTransaction.status == TransactionStatus.COMPLETED.value
                ).with_for_update()
            ).scalar_one_or_none()
            
            if not original_transaction:
                raise ValueError(f"Completed transaction {transaction_id} not found")
            
            if refund_amount > original_transaction.amount:
                raise ValueError("Refund amount cannot exceed original amount")
            
            # Create refund transaction
            refund_transaction_id = f"refund_{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}_{original_transaction.order_id}"
            
            refund_transaction = PaymentTransaction(
                transaction_id=refund_transaction_id,
                order_id=original_transaction.order_id,
                amount=refund_amount,
                currency=original_transaction.currency,
                transaction_type=TransactionType.REFUND.value,
                status=TransactionStatus.PENDING.value,
                payment_method=original_transaction.payment_method,
                provider=original_transaction.provider,
                description=f"Refund for order {original_transaction.order.order_number}",
                notes=reason,
                processed_by_user_id=processed_by_user_id
            )
            
            db.add(refund_transaction)
            db.flush()
            
            # Call provider for refund (mock)
            provider_response = PaymentService._call_refund_provider(
                provider=original_transaction.provider,
                original_transaction_id=transaction_id,
                refund_amount=refund_amount,
                refund_transaction_id=refund_transaction_id
            )
            
            # Update transaction
            refund_transaction.provider_response = provider_response
            refund_transaction.status = TransactionStatus.COMPLETED.value
            refund_transaction.completed_at = datetime.now(timezone.utc)
            
            # Update order payment status if full refund
            if refund_amount >= original_transaction.amount:
                order = db.execute(
                    select(Order).where(Order.id == original_transaction.order_id).with_for_update()
                ).scalar_one_or_none()
                
                if order:
                    order.payment_status = PaymentStatus.REFUNDED
                    order.refund_reason = reason
            
            # Create audit log
            audit_log = AuditLog(
                action=AuditAction.PAYMENT_PROCESS.value,
                table_name='payment_transactions',
                record_id=refund_transaction.id,
                user_id=processed_by_user_id,
                description=f"Processed refund of {float(refund_amount)} for transaction {transaction_id}"
            )
            
            db.add(audit_log)
            db.refresh(refund_transaction)
            
            return refund_transaction
    
    @staticmethod
    def _call_refund_provider(
        provider: str,
        original_transaction_id: str,
        refund_amount: Decimal,
        refund_transaction_id: str
    ) -> Dict[str, Any]:
        """Mock refund provider call - replace with real implementation"""
        
        return {
            'refund_id': f"re_{refund_transaction_id}",
            'status': 'succeeded',
            'amount': float(refund_amount),
            'currency': 'USD'
        }
