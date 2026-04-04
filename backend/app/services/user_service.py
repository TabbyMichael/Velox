from sqlalchemy.orm import Session
from sqlalchemy import select, and_, or_
from app.models.user import User, UserRole, UserStatus
from app.models.audit_log import AuditLog, AuditAction
from app.core.security import get_password_hash
from typing import List, Optional, Dict, Any
from datetime import datetime, timezone


class UserService:
    """Senior-level user management with proper audit logging"""
    
    @staticmethod
    def create_user_with_audit(
        db: Session,
        email: str,
        password: str,
        role: UserRole = UserRole.CUSTOMER,
        **kwargs
    ) -> User:
        """Create user with proper audit logging"""
        
        # Check if user already exists
        existing_user = db.execute(
            select(User).where(User.email == email)
        ).scalar_one_or_none()
        
        if existing_user:
            raise ValueError(f"User with email {email} already exists")
        
        # Create user
        hashed_password = get_password_hash(password)
        user = User(
            email=email,
            password=hashed_password,
            role=role,
            **kwargs
        )
        
        db.add(user)
        db.flush()  # Get user ID without committing
        
        # Create audit log
        audit_log = AuditLog(
            action=AuditAction.CREATE.value,
            table_name='users',
            record_id=user.id,
            user_id=user.id,  # Self-created
            description=f"Created user account for {email}",
            new_values=f"{{'email': '{email}', 'role': '{role.value}'}}"
        )
        
        db.add(audit_log)
        db.commit()
        db.refresh(user)
        
        return user
    
    @staticmethod
    def update_user_with_audit(
        db: Session,
        user_id: int,
        updated_by_user_id: int,
        **kwargs
    ) -> Optional[User]:
        """Update user with proper audit logging"""
        
        user = db.execute(
            select(User).where(User.id == user_id)
        ).scalar_one_or_none()
        
        if not user:
            return None
        
        # Store old values for audit
        old_values = {}
        new_values = {}
        
        for key, value in kwargs.items():
            if hasattr(user, key):
                old_value = getattr(user, key)
                if old_value != value:
                    old_values[key] = str(old_value) if old_value is not None else None
                    new_values[key] = str(value) if value is not None else None
                    setattr(user, key, value)
        
        if not new_values:
            return user  # No changes made
        
        user.updated_at = datetime.now(timezone.utc)
        
        # Create audit log
        audit_log = AuditLog(
            action=AuditAction.UPDATE.value,
            table_name='users',
            record_id=user.id,
            user_id=updated_by_user_id,
            description=f"Updated user {user.email}",
            old_values=str(old_values),
            new_values=str(new_values)
        )
        
        db.add(audit_log)
        db.commit()
        db.refresh(user)
        
        return user
    
    @staticmethod
    def soft_delete_user_with_audit(
        db: Session,
        user_id: int,
        deleted_by_user_id: int,
        reason: str = None
    ) -> bool:
        """Soft delete user with audit logging"""
        
        user = db.execute(
            select(User).where(User.id == user_id)
        ).scalar_one_or_none()
        
        if not user:
            return False
        
        user.deleted_at = datetime.now(timezone.utc)
        user.status = UserStatus.INACTIVE
        user.updated_at = datetime.now(timezone.utc)
        
        # Create audit log
        audit_log = AuditLog(
            action=AuditAction.DELETE.value,
            table_name='users',
            record_id=user.id,
            user_id=deleted_by_user_id,
            description=f"Soft deleted user {user.email}",
            old_values=f"{{'status': '{user.status.value}'}}",
            new_values=f"{{'status': 'inactive', 'deleted_at': '{datetime.now(timezone.utc)}'}}",
            success=True
        )
        
        if reason:
            audit_log.description += f" - Reason: {reason}"
        
        db.add(audit_log)
        db.commit()
        
        return True
    
    @staticmethod
    def get_user_activity(
        db: Session,
        user_id: int,
        limit: int = 50
    ) -> List[AuditLog]:
        """Get user activity from audit logs"""
        
        return db.execute(
            select(AuditLog)
            .where(AuditLog.user_id == user_id)
            .order_by(AuditLog.created_at.desc())
            .limit(limit)
        ).scalars().all()
    
    @staticmethod
    def verify_user_age_with_audit(
        db: Session,
        user_id: int,
        verified_by_user_id: int = None,
        verification_method: str = "self_attestation"
    ) -> Optional[User]:
        """Verify user age with audit logging"""
        
        user = db.execute(
            select(User).where(User.id == user_id)
        ).scalar_one_or_none()
        
        if not user:
            return None
        
        if user.age_verified:
            return user  # Already verified
        
        user.age_verified = True
        user.age_verified_at = datetime.now(timezone.utc)
        user.updated_at = datetime.now(timezone.utc)
        
        # Create audit log
        audit_log = AuditLog(
            action=AuditAction.UPDATE.value,
            table_name='users',
            record_id=user.id,
            user_id=verified_by_user_id or user_id,
            description=f"Age verified for user {user.email} via {verification_method}",
            old_values="{'age_verified': False}",
            new_values="{'age_verified': True}"
        )
        
        db.add(audit_log)
        db.commit()
        db.refresh(user)
        
        return user
    
    @staticmethod
    def get_admin_users(db: Session) -> List[User]:
        """Get all admin users"""
        
        return db.execute(
            select(User).where(
                User.role.in_([UserRole.ADMIN, UserRole.STAFF]),
                User.deleted_at.is_(None),
                User.status == UserStatus.ACTIVE
            ).order_by(User.email)
        ).scalars().all()
    
    @staticmethod
    def get_user_statistics(db: Session) -> Dict[str, Any]:
        """Get user statistics for admin dashboard"""
        
        total_users = db.execute(
            select(func.count(User.id)).where(User.deleted_at.is_(None))
        ).scalar() or 0
        
        active_users = db.execute(
            select(func.count(User.id)).where(
                User.deleted_at.is_(None),
                User.status == UserStatus.ACTIVE
            )
        ).scalar() or 0
        
        verified_users = db.execute(
            select(func.count(User.id)).where(
                User.deleted_at.is_(None),
                User.age_verified == True
            )
        ).scalar() or 0
        
        admin_users = db.execute(
            select(func.count(User.id)).where(
                User.deleted_at.is_(None),
                User.role.in_([UserRole.ADMIN, UserRole.STAFF])
            )
        ).scalar() or 0
        
        recent_users = db.execute(
            select(func.count(User.id)).where(
                User.deleted_at.is_(None),
                User.created_at >= datetime.now(timezone.utc) - timedelta(days=30)
            )
        ).scalar() or 0
        
        return {
            'total_users': total_users,
            'active_users': active_users,
            'verified_users': verified_users,
            'admin_users': admin_users,
            'recent_users': recent_users,
            'verification_rate': (verified_users / total_users * 100) if total_users > 0 else 0
        }
