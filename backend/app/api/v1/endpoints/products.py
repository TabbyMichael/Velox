from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List
from app.db.session import get_db
from app.crud.product import (
    get_products, get_product, create_product, update_product, 
    delete_product, search_products, get_featured_products
)
from app.schemas.product import (
    ProductOut, ProductOutWithCategory, ProductCreate, 
    ProductUpdate, ProductSearch
)
from app.core.dependencies import get_current_admin_user, get_age_verified_user
from app.models.user import User

router = APIRouter()


@router.get("/featured", response_model=List[ProductOut])
def get_featured_products_list(
    limit: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db)
):
    return get_featured_products(db, limit=limit)


@router.get("/search", response_model=List[ProductOutWithCategory])
def search_products_list(
    query: str = Query(None),
    category_id: int = Query(None),
    min_price: float = Query(None),
    max_price: float = Query(None),
    is_featured: bool = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    search = ProductSearch(
        query=query,
        category_id=category_id,
        min_price=min_price,
        max_price=max_price,
        is_featured=is_featured,
        skip=skip,
        limit=limit
    )
    return search_products(db, search)


@router.get("/", response_model=List[ProductOut])
def get_products_list(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    active_only: bool = True,
    db: Session = Depends(get_db)
):
    return get_products(db, skip=skip, limit=limit, active_only=active_only)


@router.get("/{product_id}", response_model=ProductOutWithCategory)
def get_product_detail(product_id: int, db: Session = Depends(get_db)):
    product = get_product(db, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return product


@router.post("/", response_model=ProductOut)
def create_new_product(
    product: ProductCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin_user)
):
    return create_product(db, **product.model_dump())


@router.put("/{product_id}", response_model=ProductOut)
def update_existing_product(
    product_id: int,
    product: ProductUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin_user)
):
    updated_product = update_product(db, product_id, **product.model_dump(exclude_unset=True))
    if not updated_product:
        raise HTTPException(status_code=404, detail="Product not found")
    return updated_product


@router.delete("/{product_id}")
def delete_existing_product(
    product_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin_user)
):
    success = delete_product(db, product_id)
    if not success:
        raise HTTPException(status_code=404, detail="Product not found")
    return {"message": "Product deleted successfully"}
