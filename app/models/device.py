from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field
from bson import ObjectId


class PyObjectId(ObjectId):
    """Custom ObjectId type for Pydantic"""
    
    @classmethod
    def __get_validators__(cls):
        yield cls.validate
    
    @classmethod
    def validate(cls, v):
        if not ObjectId.is_valid(v):
            raise ValueError("Invalid ObjectId")
        return ObjectId(v)
    
    @classmethod
    def __get_pydantic_json_schema__(cls, field_schema):
        field_schema.update(type="string")


class DeviceModel(BaseModel):
    """Device information model stored in user's devices array"""

    device_id: str = Field(..., description="Unique device identifier from frontend")
    device_type: str = Field(..., description="Type of device (ios, android, web)")
    device_name: str = Field(..., description="Device name/model")
    device_location: Optional[str] = Field(None, description="Device location (city, country)")
    refresh_token: str = Field(..., description="Refresh token for this device")
    last_active: datetime = Field(default_factory=datetime.utcnow, description="Last activity timestamp")
    login_at: datetime = Field(default_factory=datetime.utcnow, description="Login timestamp")
    ip_address: Optional[str] = Field(None, description="IP address of device")
    user_agent: Optional[str] = Field(None, description="User agent string")

    class Config:
        json_schema_extra = {
            "example": {
                "device_id": "550e8400-e29b-41d4-a716-446655440000",
                "device_type": "ios",
                "device_name": "iPhone 14 Pro",
                "device_location": "San Francisco, USA",
                "refresh_token": "eyJhbGciOiJIUzI1NiIs...",
                "last_active": "2024-01-15T10:30:00",
                "login_at": "2024-01-15T08:00:00",
                "ip_address": "192.168.1.1",
                "user_agent": "Mozilla/5.0..."
            }
        }

