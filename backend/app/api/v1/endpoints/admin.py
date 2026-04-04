from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from app.db.session import get_db
from app.core.dependencies import get_current_user
from app.models.user import User, UserRole, UserStatus
from typing import Dict, Any
from datetime import datetime, timedelta

router = APIRouter()


@router.get("/users/statistics")
def get_user_statistics(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get user statistics (admin only)."""
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )
    
    # Get total users
    total_users = db.scalar(select(func.count(User.id)))
    
    # Get active users
    active_users = db.scalar(
        select(func.count(User.id))
        .where(User.status == UserStatus.ACTIVE)
    )
    
    # Get verified users (age verified)
    verified_users = db.scalar(
        select(func.count(User.id))
        .where(User.age_verified == True)
    )
    
    # Get users by role
    users_by_role = db.execute(
        select(User.role, func.count(User.id))
        .group_by(User.role)
    ).all()
    
    # Get new users in last 30 days
    thirty_days_ago = datetime.utcnow() - timedelta(days=30)
    new_users_30_days = db.scalar(
        select(func.count(User.id))
        .where(User.created_at >= thirty_days_ago)
    )
    
    # Get admin users count
    admin_users = db.scalar(
        select(func.count(User.id))
        .where(User.role == UserRole.ADMIN)
    )
    
    # Get recent users (last 7 days)
    seven_days_ago = datetime.utcnow() - timedelta(days=7)
    recent_users = db.scalar(
        select(func.count(User.id))
        .where(User.created_at >= seven_days_ago)
    )
    
    # Calculate verification rate
    verification_rate = (verified_users / total_users * 100) if total_users > 0 else 0
    
    return {
        "total_users": total_users,
        "active_users": active_users,
        "verified_users": verified_users,
        "admin_users": admin_users,
        "recent_users": recent_users,
        "verification_rate": round(verification_rate, 2),
        "users_by_role": {role.value: count for role, count in users_by_role},
        "new_users_last_30_days": new_users_30_days
    }


@router.get("/users")
def get_all_users(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    skip: int = 0,
    limit: int = 100
):
    """Get all users (admin only)."""
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )
    
    users = db.execute(
        select(User)
        .offset(skip)
        .limit(limit)
        .order_by(User.created_at.desc())
    ).scalars().all()
    
    return [
        {
            "id": user.id,
            "email": user.email,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "status": user.status.value,
            "role": user.role.value,
            "age_verified": user.age_verified,
            "created_at": user.created_at.isoformat()
        }
        for user in users
    ]


@router.get("/users/admin")
def get_admin_users(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get admin users (admin only)."""
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )
    
    admin_users = db.execute(
        select(User)
        .where(User.role == UserRole.ADMIN)
        .order_by(User.created_at.desc())
    ).scalars().all()
    
    return [
        {
            "id": user.id,
            "email": user.email,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "status": user.status.value,
            "age_verified": user.age_verified,
            "created_at": user.created_at.isoformat()
        }
        for user in admin_users
    ]


@router.put("/users/{user_id}/status")
def update_user_status(
    user_id: int,
    status: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update user status (admin only)."""
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )
    
    # Validate status
    try:
        new_status = UserStatus(status)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid status: {status}"
        )
    
    # Get user to update
    user = db.scalar(select(User).where(User.id == user_id))
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # Update status
    user.status = new_status
    user.updated_at = datetime.utcnow()
    db.commit()
    
    return {
        "id": user.id,
        "email": user.email,
        "status": user.status.value,
        "updated_at": user.updated_at.isoformat()
    }


@router.put("/users/{user_id}/role")
def update_user_role(
    user_id: int,
    role: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update user role (admin only)."""
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )
    
    # Validate role
    try:
        new_role = UserRole(role)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid role: {role}"
        )
    
    # Get user to update
    user = db.scalar(select(User).where(User.id == user_id))
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # Prevent admin from removing their own admin role
    if user.id == current_user.id and new_role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot remove your own admin role"
        )
    
    # Update role
    user.role = new_role
    user.updated_at = datetime.utcnow()
    db.commit()
    
    return {
        "id": user.id,
        "email": user.email,
        "role": user.role.value,
        "updated_at": user.updated_at.isoformat()
    }
