"""
Authentication and user management tests
"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.user import User, UserRole, UserStatus
from app.core.security import verify_password, decode_token


class TestAuthentication:
    """Test authentication endpoints and functionality."""
    
    @pytest.mark.auth
    def test_user_registration_success(self, client: TestClient, db_session: Session):
        """Test successful user registration."""
        user_data = {
            "email": "newuser@example.com",
            "password": "StrongPass123!",
            "first_name": "New",
            "last_name": "User",
            "phone": "+1234567890"
        }
        
        response = client.post("/api/v1/auth/register", json=user_data)
        data = response.json()
        
        assert response.status_code == 200
        assert data["email"] == user_data["email"]
        assert data["first_name"] == user_data["first_name"]
        assert data["last_name"] == user_data["last_name"]
        assert data["is_active"] is True
        assert data["is_admin"] is False
        assert data["age_verified"] is False
        assert "id" in data
        assert "created_at" in data
        
        # Verify user was created in database
        user = db_session.query(User).filter(User.email == user_data["email"]).first()
        assert user is not None
        assert verify_password(user_data["password"], user.password)
    
    @pytest.mark.auth
    def test_user_registration_duplicate_email(self, client: TestClient, test_user: User):
        """Test registration with duplicate email fails."""
        user_data = {
            "email": test_user.email,
            "password": "StrongPassword123!",
            "first_name": "Duplicate",
            "last_name": "User"
        }
        
        response = client.post("/api/v1/auth/register", json=user_data)
        
        assert response.status_code == 400
        assert "already registered" in response.json()["detail"]
    
    @pytest.mark.auth
    def test_user_registration_invalid_email(self, client: TestClient):
        """Test registration with invalid email fails."""
        user_data = {
            "email": "invalid-email",
            "password": "StrongPassword123!",
            "first_name": "Invalid",
            "last_name": "Email"
        }
        
        response = client.post("/api/v1/auth/register", json=user_data)
        
        assert response.status_code == 422  # Validation error
    
    @pytest.mark.auth
    def test_user_login_success(self, client: TestClient, test_user: User):
        """Test successful user login."""
        login_data = {
            "email": test_user.email,
            "password": "testpassword123"
        }
        
        response = client.post("/api/v1/auth/login", json=login_data)
        data = response.json()
        
        assert response.status_code == 200
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"
        
        # Verify token is valid
        token_payload = decode_token(data["access_token"])
        assert token_payload is not None
        assert str(test_user.id) == token_payload["sub"]
    
    @pytest.mark.auth
    def test_user_login_invalid_credentials(self, client: TestClient, test_user: User):
        """Test login with invalid credentials fails."""
        login_data = {
            "email": test_user.email,
            "password": "wrongpassword"
        }
        
        response = client.post("/api/v1/auth/login", json=login_data)
        
        assert response.status_code == 401
        assert "Incorrect email or password" in response.json()["detail"]
    
    @pytest.mark.auth
    def test_user_login_nonexistent_user(self, client: TestClient):
        """Test login with nonexistent user fails."""
        login_data = {
            "email": "nonexistent@example.com",
            "password": "password123"
        }
        
        response = client.post("/api/v1/auth/login", json=login_data)
        
        assert response.status_code == 401
        assert "Incorrect email or password" in response.json()["detail"]
    
    @pytest.mark.auth
    def test_token_refresh_success(self, client: TestClient, test_user: User):
        """Test successful token refresh."""
        # First login to get tokens
        login_data = {
            "email": test_user.email,
            "password": "testpassword123"
        }
        login_response = client.post("/api/v1/auth/login", json=login_data)
        tokens = login_response.json()
        
        # Use refresh token to get new access token
        refresh_data = {
            "refresh_token": tokens["refresh_token"]
        }
        
        response = client.post("/api/v1/auth/refresh", json=refresh_data)
        data = response.json()
        
        assert response.status_code == 200
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"
        
        # Verify new token is valid
        token_payload = decode_token(data["access_token"])
        assert token_payload is not None
        assert str(test_user.id) == token_payload["sub"]
    
    @pytest.mark.auth
    def test_token_refresh_invalid_token(self, client: TestClient):
        """Test token refresh with invalid token fails."""
        refresh_data = {
            "refresh_token": "invalid_refresh_token"
        }
        
        response = client.post("/api/v1/auth/refresh", json=refresh_data)
        
        assert response.status_code == 401
        assert "Invalid refresh token" in response.json()["detail"]
    
    @pytest.mark.auth
    def test_get_current_user_success(self, client: TestClient, auth_headers: dict):
        """Test getting current user info with valid token."""
        response = client.get("/api/v1/auth/me", headers=auth_headers)
        data = response.json()
        
        assert response.status_code == 200
        assert "id" in data
        assert "email" in data
        assert "first_name" in data
        assert "last_name" in data
        assert "age_verified" in data
        assert "created_at" in data
    
    @pytest.mark.auth
    def test_get_current_user_invalid_token(self, client: TestClient):
        """Test getting current user info with invalid token fails."""
        headers = {"Authorization": "Bearer invalid_token"}
        
        response = client.get("/api/v1/auth/me", headers=headers)
        
        assert response.status_code == 401
        assert "Could not validate credentials" in response.json()["detail"]
    
    @pytest.mark.auth
    def test_get_current_user_no_token(self, client: TestClient):
        """Test getting current user info without token fails."""
        response = client.get("/api/v1/auth/me")
        
        assert response.status_code == 401
        assert "Not authenticated" in response.json()["detail"]
    
    @pytest.mark.auth
    def test_age_verification_success(self, client: TestClient, test_unverified_user: User):
        """Test successful age verification."""
        # Login as unverified user
        login_data = {
            "email": test_unverified_user.email,
            "password": "testpassword123"
        }
        login_response = client.post("/api/v1/auth/login", json=login_data)
        tokens = login_response.json()
        
        headers = {"Authorization": f"Bearer {tokens['access_token']}"}
        
        # Verify age
        age_data = {
            "birth_date": "1990-01-01",
            "confirm_age": True
        }
        
        response = client.post("/api/v1/auth/verify-age", json=age_data, headers=headers)
        
        assert response.status_code == 200
        assert "Age verification successful" in response.json()["message"]
        
        # Check user is now verified
        user_response = client.get("/api/v1/auth/me", headers=headers)
        user_data = user_response.json()
        assert user_data["age_verified"] is True
    
    @pytest.mark.auth
    def test_age_verification_underage(self, client: TestClient, test_unverified_user: User):
        """Test age verification fails for underage user."""
        # Login as unverified user
        login_data = {
            "email": test_unverified_user.email,
            "password": "testpassword123"
        }
        login_response = client.post("/api/v1/auth/login", json=login_data)
        tokens = login_response.json()
        
        headers = {"Authorization": f"Bearer {tokens['access_token']}"}
        
        # Try to verify with underage birth date
        age_data = {
            "birth_date": "2010-01-01",  # Under 21
            "confirm_age": True
        }
        
        response = client.post("/api/v1/auth/verify-age", json=age_data, headers=headers)
        
        assert response.status_code == 403
        assert "must be at least 21 years old" in response.json()["detail"]
    
    @pytest.mark.auth
    def test_age_verification_invalid_date_format(self, client: TestClient, test_unverified_user: User):
        """Test age verification fails with invalid date format."""
        # Login as unverified user
        login_data = {
            "email": test_unverified_user.email,
            "password": "testpassword123"
        }
        login_response = client.post("/api/v1/auth/login", json=login_data)
        tokens = login_response.json()
        
        headers = {"Authorization": f"Bearer {tokens['access_token']}"}
        
        # Try to verify with invalid date format
        age_data = {
            "birth_date": "invalid-date",
            "confirm_age": True
        }
        
        response = client.post("/api/v1/auth/verify-age", json=age_data, headers=headers)
        
        assert response.status_code == 400
        assert "Invalid date format" in response.json()["detail"]


class TestUserManagement:
    """Test user management endpoints."""
    
    @pytest.mark.auth
    def test_get_user_profile_success(self, client: TestClient, auth_headers: dict, test_user: User):
        """Test getting user profile."""
        response = client.get("/api/v1/users/me", headers=auth_headers)
        data = response.json()
        
        assert response.status_code == 200
        assert data["email"] == test_user.email
        assert data["first_name"] == test_user.first_name
        assert data["last_name"] == test_user.last_name
        assert data["age_verified"] == test_user.age_verified
    
    @pytest.mark.auth
    def test_update_user_profile_success(self, client: TestClient, auth_headers: dict, test_user: User):
        """Test updating user profile."""
        update_data = {
            "first_name": "Updated",
            "last_name": "Name",
            "phone": "+1987654321"
        }
        
        response = client.put("/api/v1/users/me", json=update_data, headers=auth_headers)
        data = response.json()
        
        assert response.status_code == 200
        assert data["first_name"] == update_data["first_name"]
        assert data["last_name"] == update_data["last_name"]
        assert data["phone"] == update_data["phone"]
        assert data["email"] == test_user.email  # Email should not change
    
    @pytest.mark.auth
    def test_update_user_profile_partial(self, client: TestClient, auth_headers: dict, test_user: User):
        """Test partial user profile update."""
        update_data = {
            "first_name": "Partially"
        }
        
        response = client.put("/api/v1/users/me", json=update_data, headers=auth_headers)
        data = response.json()
        
        assert response.status_code == 200
        assert data["first_name"] == update_data["first_name"]
        assert data["last_name"] == test_user.last_name  # Should remain unchanged
        assert data["phone"] == test_user.phone  # Should remain unchanged
    
    @pytest.mark.auth
    def test_update_user_profile_unauthorized(self, client: TestClient):
        """Test updating profile without authentication fails."""
        update_data = {
            "first_name": "Unauthorized"
        }
        
        response = client.put("/api/v1/users/me", json=update_data)
        
        assert response.status_code == 401
    
    @pytest.mark.auth
    def test_get_user_statistics_admin_only(self, client: TestClient, admin_auth_headers: dict):
        """Test getting user statistics (admin only)."""
        response = client.get("/api/v1/admin/users/statistics", headers=admin_auth_headers)
        data = response.json()
        
        assert response.status_code == 200
        assert "total_users" in data
        assert "active_users" in data
        assert "verified_users" in data
        assert "admin_users" in data
        assert "recent_users" in data
        assert "verification_rate" in data
        
        # Verify data types
        assert isinstance(data["total_users"], int)
        assert isinstance(data["active_users"], int)
        assert isinstance(data["verified_users"], int)
        assert isinstance(data["admin_users"], int)
        assert isinstance(data["recent_users"], int)
        assert isinstance(data["verification_rate"], (int, float))
    
    @pytest.mark.auth
    def test_get_user_statistics_regular_user_forbidden(self, client: TestClient, auth_headers: dict):
        """Test getting user statistics as regular user fails."""
        response = client.get("/api/v1/admin/users/statistics", headers=auth_headers)
        
        assert response.status_code == 403  # Admin access required
    
    @pytest.mark.auth
    def test_get_admin_users_admin_only(self, client: TestClient, admin_auth_headers: dict, test_admin_user: User):
        """Test getting admin users list (admin only)."""
        response = client.get("/api/v1/admin/users", headers=admin_auth_headers)
        data = response.json()
        
        assert response.status_code == 200
        assert isinstance(data, list)
        
        # Should include our test admin user
        admin_emails = [user["email"] for user in data]
        assert test_admin_user.email in admin_emails
    
    @pytest.mark.auth
    def test_get_admin_users_regular_user_forbidden(self, client: TestClient, auth_headers: dict):
        """Test getting admin users as regular user fails."""
        response = client.get("/api/v1/admin/users", headers=auth_headers)
        
        assert response.status_code == 403  # Admin access required


class TestUserSecurity:
    """Test user security features."""
    
    @pytest.mark.auth
    def test_password_hashing(self, test_user: User):
        """Test password is properly hashed."""
        assert test_user.password != "testpassword123"
        assert len(test_user.password) >= 60  # bcrypt hash length
        assert verify_password("testpassword123", test_user.password)
        assert not verify_password("wrongpassword", test_user.password)
    
    @pytest.mark.auth
    def test_token_structure(self, auth_headers: dict):
        """Test JWT token structure."""
        token = auth_headers["Authorization"].split(" ")[1]
        payload = decode_token(token)
        
        assert payload is not None
        assert "sub" in payload
        assert "exp" in payload
        assert "type" in payload
        assert payload["type"] == "access"
    
    @pytest.mark.auth
    def test_inactive_user_login(self, client: TestClient, db_session: Session):
        """Test login with inactive user fails."""
        # Create inactive user
        from app.models.user import User, UserRole, UserStatus
        from app.core.security import get_password_hash
        
        inactive_user = User(
            email="inactive@example.com",
            password=get_password_hash("password123"),
            status=UserStatus.INACTIVE,
            role=UserRole.CUSTOMER
        )
        db_session.add(inactive_user)
        db_session.commit()
        
        login_data = {
            "email": "inactive@example.com",
            "password": "password123"
        }
        
        response = client.post("/api/v1/auth/login", json=login_data)
        
        assert response.status_code == 400
        assert "Inactive user" in response.json()["detail"]
    
    @pytest.mark.auth
    def test_token_expiration(self, client: TestClient, test_user: User):
        """Test token expiration logic."""
        # This test would require mocking time or using very short expiration
        # For now, we'll just verify the token structure includes exp
        login_data = {
            "email": test_user.email,
            "password": "testpassword123"
        }
        
        response = client.post("/api/v1/auth/login", json=login_data)
        tokens = response.json()
        
        token = tokens["access_token"]
        payload = decode_token(token)
        
        assert "exp" in payload
        assert payload["exp"] > 0  # Expiration timestamp should be in the future
