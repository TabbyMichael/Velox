from sqlalchemy import Column, Integer, String, Boolean, Text, DateTime, Numeric, ForeignKey, Index, CheckConstraint, Enum
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.db.base import Base
import enum


class ProductStatus(enum.Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    DRAFT = "draft"
    ARCHIVED = "archived"


class Product(Base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False, index=True)
    description = Column(Text)
    sku = Column(String(50), unique=True, nullable=False, index=True)
    
    # Pricing with constraints
    price = Column(Numeric(10, 2), nullable=False)
    compare_at_price = Column(Numeric(10, 2))
    cost_price = Column(Numeric(10, 2))  # For profit calculations
    
    # Inventory with constraints
    stock_quantity = Column(Integer, default=0, nullable=False)
    reserved_stock = Column(Integer, default=0, nullable=False)  # Reserved for pending orders
    track_inventory = Column(Boolean, default=True, nullable=False)
    allow_backorder = Column(Boolean, default=False, nullable=False)
    low_stock_threshold = Column(Integer, default=5)  # Alert when below this
    
    # Physical attributes
    weight = Column(Numeric(8, 3))  # in grams, max 999.999kg
    dimensions = Column(String(100))  # JSON: {"length": 10, "width": 5, "height": 3}
    
    # Status and flags
    status = Column(Enum(ProductStatus), default=ProductStatus.ACTIVE, nullable=False)
    is_featured = Column(Boolean, default=False, nullable=False)
    requires_age_verification = Column(Boolean, default=True, nullable=False)
    
    # SEO and marketing
    slug = Column(String(200), unique=True, index=True)
    meta_title = Column(String(300))
    meta_description = Column(Text)
    tags = Column(Text)  # JSON array of tags
    
    # External references
    category_id = Column(Integer, ForeignKey("categories.id"), index=True)
    
    # Soft delete
    deleted_at = Column(DateTime(timezone=True))
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    category = relationship("Category", back_populates="products")
    order_items = relationship("OrderItem", back_populates="product")
    inventory_logs = relationship("InventoryLog", back_populates="product")
    
    # Constraints and indexes
    __table_args__ = (
        CheckConstraint('price >= 0', name='check_price_non_negative'),
        CheckConstraint('stock_quantity >= 0', name='check_stock_non_negative'),
        CheckConstraint('reserved_stock >= 0', name='check_reserved_stock_non_negative'),
        CheckConstraint('weight >= 0', name='check_weight_non_negative'),
        # FORTIFIED: Standard indexes
        Index('idx_products_sku', 'sku'),
        Index('idx_products_category', 'category_id'),
        Index('idx_products_status', 'status'),
        Index('idx_products_featured', 'is_featured'),
        Index('idx_products_slug', 'slug'),
        Index('idx_products_price', 'price'),
        Index('idx_products_stock', 'stock_quantity'),
        Index('idx_products_created_at', 'created_at'),
        Index('idx_products_active_featured', 'status', 'is_featured'),
        # FORTIFIED: Soft delete index for efficient filtering of active products
        Index('idx_products_deleted_at', 'deleted_at'),
        # FORTIFIED: Partial index for active products only - reduces index size and improves query performance
        Index('idx_products_active_only', 'id', postgresql_where=(deleted_at.is_(None))),
    )
