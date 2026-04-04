from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Index, Text, Boolean
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.db.base import Base
import enum


class AuditAction(enum.Enum):
    CREATE = "create"
    UPDATE = "update"
    DELETE = "delete"
    LOGIN = "login"
    LOGOUT = "logout"
    ORDER_STATUS_CHANGE = "order_status_change"
    PAYMENT_PROCESS = "payment_process"
    INVENTORY_ADJUST = "inventory_adjust"


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    
    # Action details
    action = Column(String(50), nullable=False, index=True)
    table_name = Column(String(50), nullable=False, index=True)
    record_id = Column(Integer, index=True)
    
    # User and session
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    user_email = Column(String(255), index=True)  # Denormalized for user deletion scenarios
    ip_address = Column(String(45))  # IPv6 compatible
    user_agent = Column(Text)
    
    # Changes
    old_values = Column(Text)  # JSON of old values
    new_values = Column(Text)  # JSON of new values
    
    # Metadata
    description = Column(Text)
    success = Column(Boolean, default=True, nullable=False)
    error_message = Column(Text)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    
    # Relationships
    user = relationship("User")
    
    # Indexes
    __table_args__ = (
        Index('idx_audit_logs_user', 'user_id'),
        Index('idx_audit_logs_action', 'action'),
        Index('idx_audit_logs_table', 'table_name'),
        Index('idx_audit_logs_created_at', 'created_at'),
        Index('idx_audit_logs_table_record', 'table_name', 'record_id'),
        Index('idx_audit_logs_success', 'success'),
    )
