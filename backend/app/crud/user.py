from sqlalchemy.orm import Session
from app.models.user import User
from app.core.security import get_password_hash
from typing import Optional


def get_user(db: Session, user_id: int) -> Optional[User]:
    return db.query(User).filter(User.id == user_id).first()


def get_user_by_email(db: Session, email: str) -> Optional[User]:
    return db.query(User).filter(User.email == email).first()


def get_user_by_id(db: Session, user_id: int) -> Optional[User]:
    return db.query(User).filter(User.id == user_id).first()


def create_user(db: Session, email: str, password: str, **kwargs) -> User:
    hashed_password = get_password_hash(password)
    db_user = User(
        email=email,
        password=hashed_password,
        **kwargs
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user


def update_user(db: Session, user_id: int, **kwargs) -> Optional[User]:
    user = get_user(db, user_id)
    if user:
        for key, value in kwargs.items():
            if hasattr(user, key):
                setattr(user, key, value)
        db.commit()
        db.refresh(user)
    return user


def verify_user_age(db: Session, user_id: int) -> Optional[User]:
    user = get_user(db, user_id)
    if user:
        from datetime import datetime
        user.age_verified = True
        user.age_verified_at = datetime.utcnow()
        db.commit()
        db.refresh(user)
    return user


def delete_user(db: Session, user_id: int) -> bool:
    user = get_user(db, user_id)
    if user:
        db.delete(user)
        db.commit()
        return True
    return False
