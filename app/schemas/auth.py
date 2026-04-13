from pydantic import BaseModel, EmailStr, Field
from typing import Optional
from datetime import datetime
from app.schemas.device import DeviceInfo


class TokenResponse(BaseModel):
    """Token response schema"""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    """Token data schema"""
    user_id: Optional[str] = None
    email: Optional[str] = None


class FirebaseAuthRequest(BaseModel):
    """Firebase Authentication request schema (for both Google and Apple Sign-In)"""
    id_token: str = Field(..., description="Firebase ID token from Firebase Authentication")
    device_info: Optional[DeviceInfo] = Field(None, description="Device information")

    class Config:
        json_schema_extra = {
            "example": {
                "id_token": "eyJhbGciOiJSUzI1NiIsImtpZCI6IjFlOWdkazcifQ...",
                "device_info": {
                    "device_id": "550e8400-e29b-41d4-a716-446655440000",
                    "device_type": "ios",
                    "device_name": "iPhone 14 Pro",
                    "device_location": "New York, USA",
                    "fcm_token": "fGcI7vXxQR2:APA91bH..."
                }
            }
        }


class RefreshTokenRequest(BaseModel):
    """Refresh token request schema"""
    refresh_token: str


class AuthResponse(BaseModel):
    """Authentication response schema"""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: dict

    class Config:
        json_schema_extra = {
            "example": {
                "access_token": "eyJhbGciOiJIUzI1NiIs...",
                "refresh_token": "eyJhbGciOiJIUzI1NiIs...",
                "token_type": "bearer",
                "user": {
                    "id": "507f1f77bcf86cd799439011",
                    "email": "user@example.com",
                    "full_name": "John Doe"
                }
            }
        }


class ChangePasswordRequest(BaseModel):
    """Change password request schema"""
    current_password: str
    new_password: str

    class Config:
        json_schema_extra = {
            "example": {
                "current_password": "OldPassword123!",
                "new_password": "NewPassword456!"
            }
        }


class ChangePasswordResponse(BaseModel):
    """Change password response schema"""
    status_code: int
    message: str

    class Config:
        json_schema_extra = {
            "example": {
                "status_code": 200,
                "message": "Password changed successfully"
            }
        }

