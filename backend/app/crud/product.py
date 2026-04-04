from sqlalchemy.orm import Session
from app.models.product import Product
from app.schemas.product import ProductSearch
from typing import Optional, List
from decimal import Decimal


def get_product(db: Session, product_id: int) -> Optional[Product]:
    return db.query(Product).filter(Product.id == product_id).first()


def get_product_by_sku(db: Session, sku: str) -> Optional[Product]:
    return db.query(Product).filter(Product.sku == sku).first()


def get_product_by_slug(db: Session, slug: str) -> Optional[Product]:
    return db.query(Product).filter(Product.slug == slug).first()


def get_products(
    db: Session, 
    skip: int = 0, 
    limit: int = 20,
    active_only: bool = True
) -> List[Product]:
    query = db.query(Product)
    if active_only:
        from app.models.product import ProductStatus
        query = query.filter(Product.status == ProductStatus.ACTIVE)
    return query.offset(skip).limit(limit).all()


def search_products(db: Session, search: ProductSearch) -> List[Product]:
    query = db.query(Product)
    
    # Filter by active status
    if search.is_active:
        from app.models.product import ProductStatus
        query = query.filter(Product.status == ProductStatus.ACTIVE)
    
    # Filter by category
    if search.category_id:
        query = query.filter(Product.category_id == search.category_id)
    
    # Filter by price range
    if search.min_price:
        query = query.filter(Product.price >= search.min_price)
    if search.max_price:
        query = query.filter(Product.price <= search.max_price)
    
    # Filter by featured
    if search.is_featured is not None:
        query = query.filter(Product.is_featured == search.is_featured)
    
    # Search by name/description
    if search.query:
        query = query.filter(
            Product.name.ilike(f"%{search.query}%") |
            Product.description.ilike(f"%{search.query}%")
        )
    
    return query.offset(search.skip).limit(search.limit).all()


def get_featured_products(db: Session, limit: int = 10) -> List[Product]:
    return db.query(Product).filter(
        Product.is_featured == True,
        Product.is_active == True
    ).limit(limit).all()


def create_product(db: Session, **kwargs) -> Product:
    db_product = Product(**kwargs)
    db.add(db_product)
    db.commit()
    db.refresh(db_product)
    return db_product


def update_product(db: Session, product_id: int, **kwargs) -> Optional[Product]:
    product = get_product(db, product_id)
    if product:
        for key, value in kwargs.items():
            if hasattr(product, key):
                setattr(product, key, value)
        db.commit()
        db.refresh(product)
    return product


def update_stock(db: Session, product_id: int, quantity_change: int) -> Optional[Product]:
    product = get_product(db, product_id)
    if product and product.track_inventory:
        product.stock_quantity += quantity_change
        db.commit()
        db.refresh(product)
    return product


def delete_product(db: Session, product_id: int) -> bool:
    product = get_product(db, product_id)
    if product:
        db.delete(product)
        db.commit()
        return True
    return False


def check_inventory(db: Session, product_id: int, quantity: int) -> bool:
    product = get_product(db, product_id)
    if not product:
        return False
    if not product.track_inventory or product.allow_backorder:
        return True
    return product.stock_quantity >= quantity
