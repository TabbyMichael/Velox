from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List
from app.db.session import get_db
from app.crud.order import (
    get_orders, get_order, create_order, update_order_status, 
    cancel_order, get_user_orders
)
from app.schemas.order import (
    OrderOut, OrderCreate, OrderUpdate, OrderStatusUpdate
)
from app.core.dependencies import get_current_user, get_current_admin_user
from app.models.user import User

router = APIRouter()


@router.get("/", response_model=List[OrderOut])
def get_orders_list(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    return get_orders(db, skip=skip, limit=limit)


@router.get("/my-orders", response_model=List[OrderOut])
def get_my_orders(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return get_user_orders(db, current_user.id, skip=skip, limit=limit)


@router.get("/{order_id}", response_model=OrderOut)
def get_order_detail(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    order = get_order(db, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    
    # Check if user owns the order or is admin
    if order.user_id != current_user.id and not current_user.is_admin:
        raise HTTPException(status_code=403, detail="Not authorized to view this order")
    
    return order


@router.post("/", response_model=OrderOut)
def create_new_order(
    order: OrderCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Check if user is age verified for age-restricted products
    from app.crud.product import get_product
    age_verification_required = False
    
    for item in order.order_items:
        product = get_product(db, item.product_id)
        if product and product.requires_age_verification:
            age_verification_required = True
            break
    
    if age_verification_required and not current_user.age_verified:
        raise HTTPException(
            status_code=403,
            detail="Age verification required for this order"
        )
    
    # Check inventory
    from app.crud.product import check_inventory
    for item in order.order_items:
        if not check_inventory(db, item.product_id, item.quantity):
            raise HTTPException(
                status_code=400,
                detail=f"Insufficient inventory for product {item.product_id}"
            )
    
    return create_order(db, order, user_id=current_user.id)


@router.put("/{order_id}/status", response_model=OrderOut)
def update_order_status_endpoint(
    order_id: int,
    status_update: OrderStatusUpdate,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db)
):
    updated_order = update_order_status(
        db, order_id, status_update.status, status_update.admin_notes
    )
    if not updated_order:
        raise HTTPException(status_code=404, detail="Order not found")
    return updated_order


@router.post("/{order_id}/cancel", response_model=OrderOut)
def cancel_order_endpoint(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    order = get_order(db, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    
    # Check if user owns the order or is admin
    if order.user_id != current_user.id and not current_user.is_admin:
        raise HTTPException(status_code=403, detail="Not authorized to cancel this order")
    
    cancelled_order = cancel_order(db, order_id)
    if not cancelled_order:
        raise HTTPException(status_code=400, detail="Order cannot be cancelled")
    return cancelled_order
