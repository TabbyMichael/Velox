from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Index, Text, Boolean
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.db.base import Base
import enum


class InventoryLogType(enum.Enum):
    SALE = "sale"
    RESTOCK = "restock"
    ADJUSTMENT = "adjustment"
    DAMAGED = "damaged"
    RETURNED = "returned"
    TRANSFER = "transfer"


class InventoryLog(Base):
    __tablename__ = "inventory_logs"

    id = Column(Integer, primary_key=True, index=True)
    
    # Product and quantity
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False, index=True)
    quantity_change = Column(Integer, nullable=False)  # Positive for increase, negative for decrease
    quantity_before = Column(Integer, nullable=False)
    quantity_after = Column(Integer, nullable=False)
    
    # Log metadata
    log_type = Column(String(20), nullable=False, index=True)
    reason = Column(String(100))
    notes = Column(Text)
    
    # Reference to related entity
    reference_id = Column(Integer)  # Order ID, return ID, etc.
    reference_type = Column(String(50))  # 'order', 'return', 'adjustment'
    
    # User who performed the action
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    
    # Relationships
    product = relationship("Product", back_populates="inventory_logs")
    user = relationship("User")
    
    # Indexes
    __table_args__ = (
        Index('idx_inventory_logs_product', 'product_id'),
        Index('idx_inventory_logs_type', 'log_type'),
        Index('idx_inventory_logs_created_at', 'created_at'),
        Index('idx_inventory_logs_reference', 'reference_type', 'reference_id'),
    )
