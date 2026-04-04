from sqlalchemy import Column, Integer, String, Numeric, ForeignKey, DateTime, Index, CheckConstraint, Text, Enum
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.db.base import Base
import enum


class OrderItem(Base):
    __tablename__ = "order_items"

    id = Column(Integer, primary_key=True, index=True)
    
    # Relationships
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False, index=True)
    
    # Product snapshot at time of order (immutable)
    product_name = Column(String(200), nullable=False)
    product_sku = Column(String(50))
    product_price = Column(Numeric(10, 2), nullable=False)
    product_weight = Column(Numeric(8, 3))  # Snapshot for shipping calculations
    
    # Order item details
    quantity = Column(Integer, nullable=False)
    total_price = Column(Numeric(10, 2), nullable=False)
    
    # Status and tracking
    status = Column(String(20), default="ordered")  # ordered, shipped, delivered, cancelled
    tracking_number = Column(String(100))
    shipped_at = Column(DateTime(timezone=True))
    delivered_at = Column(DateTime(timezone=True))
    
    # Notes
    item_notes = Column(Text)
    cancellation_reason = Column(Text)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    order = relationship("Order", back_populates="order_items")
    product = relationship("Product", back_populates="order_items")
    
    # Constraints and indexes
    __table_args__ = (
        CheckConstraint('quantity > 0', name='check_quantity_positive'),
        CheckConstraint('product_price >= 0', name='check_product_price_non_negative'),
        CheckConstraint('total_price >= 0', name='check_total_price_non_negative'),
        CheckConstraint('total_price = quantity * product_price', name='check_total_price_calculation'),
        Index('idx_order_items_order', 'order_id'),
        Index('idx_order_items_product', 'product_id'),
        Index('idx_order_items_sku', 'product_sku'),
        Index('idx_order_items_status', 'status'),
        Index('idx_order_items_created_at', 'created_at'),
    )
