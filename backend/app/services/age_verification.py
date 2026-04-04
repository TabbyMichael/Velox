from datetime import datetime, timezone
from typing import Optional


class AgeVerificationService:
    """Service for age verification logic"""
    
    @staticmethod
    def calculate_age(birth_date: datetime) -> int:
        """Calculate age from birth date"""
        today = datetime.now().date()
        birth = birth_date.date()
        
        # Calculate age
        age = today.year - birth.year
        
        # Adjust if birthday hasn't occurred this year yet
        if today.month < birth.month or (today.month == birth.month and today.day < birth.day):
            age -= 1
        
        return age
    
    @staticmethod
    def verify_age(birth_date: datetime, minimum_age: int = 21) -> bool:
        """Verify if user meets minimum age requirement"""
        age = AgeVerificationService.calculate_age(birth_date)
        return age >= minimum_age
    
    @staticmethod
    def validate_birth_date_format(date_string: str) -> Optional[datetime]:
        """Validate and parse birth date string"""
        try:
            return datetime.strptime(date_string, "%Y-%m-%d")
        except ValueError:
            return None
    
    @staticmethod
    def is_valid_birth_date(birth_date: datetime) -> bool:
        """Check if birth date is reasonable (not in future, not too old)"""
        today = datetime.now()
        min_date = today.replace(year=today.year - 120)  # Nobody is older than 120
        
        return min_date <= birth_date <= today


class AdvancedAgeVerificationService:
    """Advanced age verification with third-party services"""
    
    @staticmethod
    async def verify_with_id_service(
        id_number: str,
        id_type: str,
        birth_date: datetime
    ) -> dict:
        """
        Verify age using third-party ID verification service
        Placeholder for integration with services like:
        - Veriff
        - Jumio
        - ID.me
        """
        # TODO: Implement third-party verification
        return {
            "verified": True,
            "service": "mock_verification",
            "confidence": 0.95,
            "verification_id": f"verify_{datetime.now().timestamp()}"
        }
    
    @staticmethod
    def generate_age_verification_token(user_id: int) -> str:
        """Generate token for age verification session"""
        import jwt
        from app.core.config import settings
        
        payload = {
            "sub": str(user_id),
            "type": "age_verification",
            "exp": datetime.now(timezone.utc) + timedelta(hours=24)
        }
        
        return jwt.encode(payload, settings.SECRET_KEY, algorithm="HS256")
