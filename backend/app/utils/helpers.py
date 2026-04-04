import re
from typing import Optional
from slugify import slugify


def generate_slug(name: str) -> str:
    """Generate URL-friendly slug from name"""
    return slugify(name)


def validate_email(email: str) -> bool:
    """Validate email format"""
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email) is not None


def validate_phone(phone: str) -> bool:
    """Validate phone number format (basic validation)"""
    pattern = r'^\+?[\d\s\-\(\)]{10,}$'
    return re.match(pattern, phone) is not None


def format_price(price: float) -> str:
    """Format price with 2 decimal places"""
    return f"${price:.2f}"


def calculate_tax(subtotal: float, tax_rate: float = 0.08) -> float:
    """Calculate tax amount"""
    return round(subtotal * tax_rate, 2)


def generate_order_number() -> str:
    """Generate unique order number"""
    import uuid
    from datetime import datetime
    timestamp = datetime.now().strftime("%Y%m%d")
    unique_id = str(uuid.uuid4())[:8].upper()
    return f"ORD-{timestamp}-{unique_id}"


def sanitize_string(text: str) -> str:
    """Sanitize string for safe storage"""
    if not text:
        return ""
    # Remove potentially harmful characters
    return re.sub(r'[<>"\']', '', text.strip())


def validate_sku(sku: str) -> bool:
    """Validate SKU format"""
    if not sku:
        return False
    # SKU should be alphanumeric with optional hyphens/underscores
    pattern = r'^[a-zA-Z0-9\-_]{3,50}$'
    return re.match(pattern, sku) is not None
