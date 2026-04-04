from pydantic import BaseModel, ConfigDict, field_validator
from datetime import datetime
from typing import Optional
from decimal import Decimal
from app.schemas.category import CategoryOut


class ProductBase(BaseModel):
    name: str
    description: Optional[str] = None
    sku: Optional[str] = None
    price: Decimal
    compare_at_price: Optional[Decimal] = None
    stock_quantity: int = 0
    track_inventory: bool = True
    allow_backorder: bool = False
    weight: Optional[Decimal] = None
    dimensions: Optional[str] = None
    is_active: bool = True
    is_featured: bool = False
    requires_age_verification: bool = True
    slug: Optional[str] = None
    meta_title: Optional[str] = None
    meta_description: Optional[str] = None
    category_id: Optional[int] = None

    @field_validator('price', 'compare_at_price')
    @classmethod
    def validate_price(cls, v):
        if v is not None and v < 0:
            raise ValueError('Price must be non-negative')
        return v

    @field_validator('stock_quantity')
    @classmethod
    def validate_stock(cls, v):
        if v < 0:
            raise ValueError('Stock quantity must be non-negative')
        return v


class ProductCreate(ProductBase):
    pass


class ProductUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    sku: Optional[str] = None
    price: Optional[Decimal] = None
    compare_at_price: Optional[Decimal] = None
    stock_quantity: Optional[int] = None
    track_inventory: Optional[bool] = None
    allow_backorder: Optional[bool] = None
    weight: Optional[Decimal] = None
    dimensions: Optional[str] = None
    is_active: Optional[bool] = None
    is_featured: Optional[bool] = None
    requires_age_verification: Optional[bool] = None
    slug: Optional[str] = None
    meta_title: Optional[str] = None
    meta_description: Optional[str] = None
    category_id: Optional[int] = None


class ProductOut(ProductBase):
    model_config = ConfigDict(from_attributes=True)
    
    id: int
    created_at: datetime
    updated_at: Optional[datetime] = None


class ProductOutWithCategory(ProductOut):
    model_config = ConfigDict(from_attributes=True)
    
    category: Optional[CategoryOut] = None


# Rebuild models to resolve forward references
ProductOutWithCategory.model_rebuild()


class ProductSearch(BaseModel):
    query: Optional[str] = None
    category_id: Optional[int] = None
    min_price: Optional[Decimal] = None
    max_price: Optional[Decimal] = None
    is_featured: Optional[bool] = None
    is_active: bool = True
    skip: int = 0
    limit: int = 20
