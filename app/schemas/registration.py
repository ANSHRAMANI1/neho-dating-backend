from pydantic import BaseModel, EmailStr, Field, field_validator
from typing import Optional
import re
from app.schemas.device import DeviceInfo


class CurrentLocation(BaseModel):
    """Current location schema matching database format"""
    location: str = Field(..., description="Location name (e.g., 'Memnagar, Ahmedabad')")
    latitude: float = Field(..., description="Latitude coordinate")
    longitude: float = Field(..., description="Longitude coordinate")

    class Config:
        json_schema_extra = {
            "example": {
                "location": "Memnagar, Ahmedabad",
                "latitude": 23.04,
                "longitude": 72.53
            }
        }


class RegisterRequest(BaseModel):
    """Registration request schema"""
    email: EmailStr
    password: str = Field(..., min_length=8)
    confirm_password: str
    full_name: Optional[str] = None
    device_info: Optional[DeviceInfo] = Field(None, description="Device information (device_id, device_type, device_name)")
    current_location: Optional[CurrentLocation] = Field(None, description="User's current location")

    @field_validator('password')
    @classmethod
    def validate_password(cls, v):
        """Validate password strength"""
        if len(v) < 8:
            raise ValueError('Password must be at least 8 characters long')
        if not re.search(r'[A-Z]', v):
            raise ValueError('Password must contain at least one uppercase letter')
        if not re.search(r'[a-z]', v):
            raise ValueError('Password must contain at least one lowercase letter')
        if not re.search(r'\d', v):
            raise ValueError('Password must contain at least one digit')
        return v

    @field_validator('confirm_password')
    @classmethod
    def passwords_match(cls, v, info):
        """Validate that passwords match"""
        if 'password' in info.data and v != info.data['password']:
            raise ValueError('Passwords do not match')
        return v

    class Config:
        json_schema_extra = {
            "example": {
                "email": "user@example.com",
                "password": "SecurePass123",
                "confirm_password": "SecurePass123",
                "full_name": "John Doe",
                "device_info": {
                    "device_id": "550e8400-e29b-41d4-a716-446655440000",
                    "device_type": "ios",
                    "device_name": "iPhone 14 Pro",
                    "device_location": "San Francisco, USA",
                    "fcm_token": "fGcI7vXxQR2:APA91bH..."
                },
                "current_location": {
                    "location": "Memnagar, Ahmedabad",
                    "latitude": 23.04,
                    "longitude": 72.53
                }
            }
        }


class RegisterResponse(BaseModel):
    """Registration response schema"""
    message: str
    email: EmailStr
    otp_sent: bool = True
    
    class Config:
        json_schema_extra = {
            "example": {
                "message": "Registration successful. Please verify your email with the OTP sent.",
                "email": "user@example.com",
                "otp_sent": True
            }
        }


class VerifyOTPRequest(BaseModel):
    """Verify OTP request schema"""
    email: EmailStr
    otp_code: str = Field(..., min_length=4, max_length=6)
    
    class Config:
        json_schema_extra = {
            "example": {
                "email": "user@example.com",
                "otp_code": "1234"
            }
        }


class ResendOTPRequest(BaseModel):
    """Resend OTP request schema"""
    email: EmailStr
    purpose: str = Field(..., description="Purpose of OTP: 'registration' or 'password_reset'")

    @field_validator('purpose')
    @classmethod
    def validate_purpose(cls, v):
        """Validate purpose"""
        allowed = ['registration', 'password_reset']
        if v not in allowed:
            raise ValueError(f'Purpose must be one of: {", ".join(allowed)}')
        return v

    class Config:
        json_schema_extra = {
            "example": {
                "email": "user@example.com",
                "purpose": "registration"
            }
        }


class ResendOTPResponse(BaseModel):
    """Resend OTP response schema"""
    message: str
    email: EmailStr
    expires_in_seconds: int
    
    class Config:
        json_schema_extra = {
            "example": {
                "message": "OTP resent successfully",
                "email": "user@example.com",
                "expires_in_seconds": 600
            }
        }


class LoginRequest(BaseModel):
    """Login request schema"""
    email: EmailStr
    password: str
    device_info: Optional[DeviceInfo] = None
    current_location: Optional[CurrentLocation] = Field(None, description="User's current location")

    class Config:
        json_schema_extra = {
            "example": {
                "email": "user@example.com",
                "password": "SecurePass123",
                "device_info": {
                    "device_id": "550e8400-e29b-41d4-a716-446655440000",
                    "device_type": "ios",
                    "device_name": "iPhone 14 Pro",
                    "device_location": "Mumbai, India",
                    "fcm_token": "fGcI7vXxQR2:APA91bH..."
                },
                "current_location": {
                    "location": "Memnagar, Ahmedabad",
                    "latitude": 23.04,
                    "longitude": 72.53
                }
            }
        }


class ForgotPasswordRequest(BaseModel):
    """Forgot password request schema"""
    email: EmailStr

    class Config:
        json_schema_extra = {
            "example": {
                "email": "user@example.com"
            }
        }


class ForgotPasswordResponse(BaseModel):
    """Forgot password response schema"""
    message: str
    email: EmailStr
    otp_sent: bool = True

    class Config:
        json_schema_extra = {
            "example": {
                "message": "Password reset OTP sent to your email",
                "email": "user@example.com",
                "otp_sent": True
            }
        }


class VerifyResetOTPRequest(BaseModel):
    """Verify password reset OTP request schema"""
    email: EmailStr
    otp_code: str = Field(..., min_length=4, max_length=6)

    class Config:
        json_schema_extra = {
            "example": {
                "email": "user@example.com",
                "otp_code": "1234"
            }
        }


class VerifyResetOTPResponse(BaseModel):
    """Verify password reset OTP response schema"""
    message: str
    email: EmailStr
    reset_token: str

    class Config:
        json_schema_extra = {
            "example": {
                "message": "OTP verified successfully. You can now reset your password.",
                "email": "user@example.com",
                "reset_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
            }
        }


class ResetPasswordRequest(BaseModel):
    """Reset password request schema"""
    email: EmailStr
    reset_token: str
    new_password: str = Field(..., min_length=8)
    confirm_password: str

    @field_validator('new_password')
    @classmethod
    def validate_password(cls, v):
        """Validate password strength"""
        if len(v) < 8:
            raise ValueError('Password must be at least 8 characters long')
        if not re.search(r'[A-Z]', v):
            raise ValueError('Password must contain at least one uppercase letter')
        if not re.search(r'[a-z]', v):
            raise ValueError('Password must contain at least one lowercase letter')
        if not re.search(r'\d', v):
            raise ValueError('Password must contain at least one digit')
        return v

    @field_validator('confirm_password')
    @classmethod
    def passwords_match(cls, v, info):
        """Validate that passwords match"""
        if 'new_password' in info.data and v != info.data['new_password']:
            raise ValueError('Passwords do not match')
        return v

    class Config:
        json_schema_extra = {
            "example": {
                "email": "user@example.com",
                "reset_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
                "new_password": "NewSecurePass123",
                "confirm_password": "NewSecurePass123"
            }
        }


class ResetPasswordResponse(BaseModel):
    """Reset password response schema"""
    message: str
    email: EmailStr

    class Config:
        json_schema_extra = {
            "example": {
                "message": "Password reset successfully",
                "email": "user@example.com"
            }
        }

