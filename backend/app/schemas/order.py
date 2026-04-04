from pydantic import BaseModel, ConfigDict, field_validator
from datetime import datetime
from typing import Optional, List
from decimal import Decimal


class OrderItemBase(BaseModel):
    product_id: int
    quantity: int
    product_price: Decimal

    @field_validator('quantity')
    @classmethod
    def validate_quantity(cls, v):
        if v <= 0:
            raise ValueError('Quantity must be positive')
        return v


class OrderItemCreate(OrderItemBase):
    pass


class OrderItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    id: int
    product_id: int
    product_name: str
    product_sku: Optional[str] = None
    product_price: Decimal
    quantity: int
    total_price: Decimal
    created_at: datetime


class OrderBase(BaseModel):
    customer_email: str
    customer_phone: Optional[str] = None
    shipping_address: str  # JSON string
    shipping_method: Optional[str] = None
    shipping_cost: Decimal = Decimal('0.00')
    order_notes: Optional[str] = None


class OrderCreate(OrderBase):
    order_items: List[OrderItemCreate]


class OrderUpdate(BaseModel):
    status: Optional[str] = None
    payment_status: Optional[str] = None
    payment_method: Optional[str] = None
    admin_notes: Optional[str] = None


class OrderOut(OrderBase):
    model_config = ConfigDict(from_attributes=True)
    
    id: int
    order_number: str
    user_id: Optional[int] = None
    status: str
    payment_status: str
    payment_method: Optional[str] = None
    subtotal: Decimal
    tax_amount: Decimal
    total_amount: Decimal
    created_at: datetime
    updated_at: Optional[datetime] = None
    order_items: List[OrderItemOut] = []


class OrderStatusUpdate(BaseModel):
    status: str
    admin_notes: Optional[str] = None


class CartItem(BaseModel):
    product_id: int
    quantity: int


class CartUpdate(BaseModel):
    items: List[CartItem]
