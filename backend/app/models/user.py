from sqlalchemy import Column, Integer, String, Boolean, DateTime, Index, Enum
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.db.base import Base
import enum


class UserStatus(enum.Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    SUSPENDED = "suspended"


class UserRole(enum.Enum):
    CUSTOMER = "customer"
    ADMIN = "admin"
    STAFF = "staff"


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    password = Column(String(255), nullable=False)
    
    # Profile fields
    first_name = Column(String(100))
    last_name = Column(String(100))
    phone = Column(String(20))
    
    # Status and roles
    status = Column(Enum(UserStatus), default=UserStatus.ACTIVE, nullable=False)
    role = Column(Enum(UserRole), default=UserRole.CUSTOMER, nullable=False)
    
    # Verification flags
    email_verified = Column(Boolean, default=False)
    email_verified_at = Column(DateTime(timezone=True))
    age_verified = Column(Boolean, default=False)
    age_verified_at = Column(DateTime(timezone=True))
    
    # Soft delete
    deleted_at = Column(DateTime(timezone=True))
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    orders = relationship("Order", back_populates="user", cascade="all, delete-orphan")
    
    # Properties for schema compatibility
    @property
    def is_active(self) -> bool:
        return self.status == UserStatus.ACTIVE
    
    @property
    def is_admin(self) -> bool:
        return self.role == UserRole.ADMIN
    
    # Indexes
    __table_args__ = (
        Index('idx_users_email', 'email'),
        Index('idx_users_status', 'status'),
        Index('idx_users_created_at', 'created_at'),
        # FORTIFIED: Soft delete index for efficient filtering of active users
        Index('idx_users_deleted_at', 'deleted_at'),
    )
