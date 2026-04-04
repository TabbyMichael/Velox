from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List
from app.db.session import get_db
from app.crud.category import get_categories, get_category, create_category, update_category, delete_category
from app.schemas.category import CategoryOut, CategoryCreate, CategoryUpdate
from app.core.dependencies import get_current_admin_user
from app.models.user import User

router = APIRouter()


@router.get("/", response_model=List[CategoryOut])
def get_categories_list(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=100),
    active_only: bool = True,
    db: Session = Depends(get_db)
):
    return get_categories(db, skip=skip, limit=limit, active_only=active_only)


@router.get("/{category_id}", response_model=CategoryOut)
def get_category_detail(category_id: int, db: Session = Depends(get_db)):
    category = get_category(db, category_id)
    if not category:
        raise HTTPException(status_code=404, detail="Category not found")
    return category


@router.post("/", response_model=CategoryOut)
def create_new_category(
    category: CategoryCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin_user)
):
    return create_category(db, **category.model_dump())


@router.put("/{category_id}", response_model=CategoryOut)
def update_existing_category(
    category_id: int,
    category: CategoryUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin_user)
):
    updated_category = update_category(db, category_id, **category.model_dump(exclude_unset=True))
    if not updated_category:
        raise HTTPException(status_code=404, detail="Category not found")
    return updated_category


@router.delete("/{category_id}")
def delete_existing_category(
    category_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin_user)
):
    success = delete_category(db, category_id)
    if not success:
        raise HTTPException(status_code=404, detail="Category not found")
    return {"message": "Category deleted successfully"}
