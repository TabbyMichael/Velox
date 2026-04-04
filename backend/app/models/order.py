from sqlalchemy import Column, Integer, String, Boolean, Text, DateTime, Numeric, ForeignKey, Index, CheckConstraint, Enum
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.db.base import Base
import enum


class OrderStatus(enum.Enum):
    PENDING = "pending"
    AWAITING_PAYMENT = "awaiting_payment"
    CONFIRMED = "confirmed"
    PAID = "paid"
    PROCESSING = "processing"
    SHIPPED = "shipped"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"
    REFUNDED = "refunded"
    FAILED = "failed"


class PaymentStatus(enum.Enum):
    PENDING = "pending"
    PAID = "paid"
    FAILED = "failed"
    REFUNDED = "refunded"
    PARTIALLY_REFUNDED = "partially_refunded"


class PaymentMethod(enum.Enum):
    CREDIT_CARD = "credit_card"
    CASH_ON_DELIVERY = "cash_on_delivery"
    BANK_TRANSFER = "bank_transfer"
    CRYPTOCURRENCY = "cryptocurrency"


class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, index=True)
    order_number = Column(String(50), unique=True, nullable=False, index=True)
    
    # Customer information
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    customer_email = Column(String(255), nullable=False, index=True)
    customer_phone = Column(String(20))
    customer_first_name = Column(String(100))
    customer_last_name = Column(String(100))
    
    # Shipping information
    shipping_address = Column(Text, nullable=False)  # JSON string
    shipping_method = Column(String(50))
    shipping_cost = Column(Numeric(10, 2), default=0, nullable=False)
    tracking_number = Column(String(100))
    shipped_at = Column(DateTime(timezone=True))
    delivered_at = Column(DateTime(timezone=True))
    
    # Order status
    status = Column(Enum(OrderStatus), default=OrderStatus.PENDING, nullable=False, index=True)
    payment_status = Column(Enum(PaymentStatus), default=PaymentStatus.PENDING, nullable=False, index=True)
    payment_method = Column(Enum(PaymentMethod))
    
    # Pricing
    subtotal = Column(Numeric(10, 2), nullable=False)
    tax_amount = Column(Numeric(10, 2), default=0, nullable=False)
    shipping_amount = Column(Numeric(10, 2), default=0, nullable=False)
    discount_amount = Column(Numeric(10, 2), default=0, nullable=False)
    total_amount = Column(Numeric(10, 2), nullable=False)
    
    # Notes and metadata
    order_notes = Column(Text)
    admin_notes = Column(Text)
    cancellation_reason = Column(Text)
    refund_reason = Column(Text)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    confirmed_at = Column(DateTime(timezone=True))
    paid_at = Column(DateTime(timezone=True))
    
    # Relationships
    user = relationship("User", back_populates="orders")
    order_items = relationship("OrderItem", back_populates="order", cascade="all, delete-orphan")
    payment_transactions = relationship("PaymentTransaction", back_populates="order")
    
    # Constraints and indexes
    __table_args__ = (
        CheckConstraint('subtotal >= 0', name='check_subtotal_non_negative'),
        CheckConstraint('tax_amount >= 0', name='check_tax_non_negative'),
        CheckConstraint('shipping_amount >= 0', name='check_shipping_non_negative'),
        CheckConstraint('discount_amount >= 0', name='check_discount_non_negative'),
        CheckConstraint('total_amount >= 0', name='check_total_non_negative'),
        Index('idx_orders_number', 'order_number'),
        Index('idx_orders_user', 'user_id'),
        Index('idx_orders_customer_email', 'customer_email'),
        Index('idx_orders_status', 'status'),
        Index('idx_orders_payment_status', 'payment_status'),
        Index('idx_orders_created_at', 'created_at'),
        Index('idx_orders_status_created', 'status', 'created_at'),
    )
