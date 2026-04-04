from sqlalchemy import Column, Integer, String, Numeric, DateTime, ForeignKey, Index, Text, Boolean, JSON
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.db.base import Base
import enum


class TransactionType(enum.Enum):
    PAYMENT = "payment"
    REFUND = "refund"
    PARTIAL_REFUND = "partial_refund"


class TransactionStatus(enum.Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class PaymentMethod(enum.Enum):
    CREDIT_CARD = "credit_card"
    CASH_ON_DELIVERY = "cash_on_delivery"
    BANK_TRANSFER = "bank_transfer"
    CRYPTOCURRENCY = "cryptocurrency"


class PaymentTransaction(Base):
    __tablename__ = "payment_transactions"

    id = Column(Integer, primary_key=True, index=True)
    
    # Transaction details
    transaction_id = Column(String(100), unique=True, nullable=False, index=True)  # External payment processor ID
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False, index=True)
    
    # Amount and currency
    amount = Column(Numeric(10, 2), nullable=False)
    currency = Column(String(3), default="USD", nullable=False)
    
    # Transaction metadata
    transaction_type = Column(String(20), nullable=False, index=True)
    status = Column(String(20), nullable=False, index=True)
    payment_method = Column(String(50))
    
    # External processor info
    provider = Column(String(50))  # stripe, paypal, etc.
    provider_response = Column(JSON)  # JSON response from payment processor
    gateway_fee = Column(Numeric(10, 2), default=0)
    
    # Webhook security
    webhook_id = Column(String(100), index=True)  # ID from webhook for idempotency
    webhook_signature = Column(String(500))  # Stored signature for verification
    webhook_processed_at = Column(DateTime(timezone=True))
    
    # Metadata
    description = Column(Text)
    notes = Column(Text)
    
    # User who processed (for manual refunds, etc.)
    processed_by_user_id = Column(Integer, ForeignKey("users.id"))
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    completed_at = Column(DateTime(timezone=True))
    failed_at = Column(DateTime(timezone=True))
    
    # Relationships
    order = relationship("Order", back_populates="payment_transactions")
    processed_by_user = relationship("User")
    
    # Indexes
    __table_args__ = (
        Index('idx_payment_transactions_transaction_id', 'transaction_id'),
        Index('idx_payment_transactions_order', 'order_id'),
        Index('idx_payment_transactions_status', 'status'),
        Index('idx_payment_transactions_type', 'transaction_type'),
        Index('idx_payment_transactions_created_at', 'created_at'),
        Index('idx_payment_transactions_webhook_id', 'webhook_id'),
        Index('idx_payment_transactions_provider', 'provider'),
    )
