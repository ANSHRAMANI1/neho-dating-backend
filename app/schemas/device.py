from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


class DeviceLocation(BaseModel):
    """Device location information"""
    latitude: Optional[float] = Field(None, description="Device latitude")
    longitude: Optional[float] = Field(None, description="Device longitude")
    city: Optional[str] = Field(None, description="City name")
    country: Optional[str] = Field(None, description="Country name")

    class Config:
        json_schema_extra = {
            "example": {
                "latitude": 37.7749,
                "longitude": -122.4194,
                "city": "San Francisco",
                "country": "United States"
            }
        }


class DeviceInfo(BaseModel):
    """Device information from frontend"""
    device_id: str = Field(..., description="Unique device identifier")
    device_type: str = Field(..., description="Type of device (ios, android, web)")
    device_name: str = Field(..., description="Device name/model")
    device_location: Optional[str] = Field(None, description="Device location (city, country) - optional")
    location: Optional[DeviceLocation] = Field(None, description="Device location (optional)")
    fcm_token: Optional[str] = Field(None, description="Firebase Cloud Messaging token for push notifications")

    class Config:
        json_schema_extra = {
            "example": {
                "device_id": "550e8400-e29b-41d4-a716-446655440000",
                "device_type": "ios",
                "device_name": "iPhone 14 Pro",
                "device_location": "San Francisco, USA",
                "location": {
                    "latitude": 37.7749,
                    "longitude": -122.4194,
                    "city": "San Francisco",
                    "country": "United States"
                },
                "fcm_token": "fGcI7vXxQR2:APA91bH..."
            }
        }


class DeviceResponse(BaseModel):
    """Device information response"""
    device_id: str
    device_type: str
    device_name: str
    device_location: Optional[str] = None
    last_active: datetime
    login_at: datetime
    ip_address: Optional[str] = None
    fcm_token: Optional[str] = None
    is_current: bool = False

    class Config:
        json_schema_extra = {
            "example": {
                "device_id": "550e8400-e29b-41d4-a716-446655440000",
                "device_type": "ios",
                "device_name": "iPhone 14 Pro",
                "device_location": "San Francisco, USA",
                "last_active": "2024-01-15T10:30:00",
                "login_at": "2024-01-15T08:00:00",
                "ip_address": "192.168.1.1",
                "fcm_token": "fGcI7vXxQR2:APA91bH...",
                "is_current": True
            }
        }


class DeviceListResponse(BaseModel):
    """List of user's devices"""
    status_code: int
    message: str
    devices: List[DeviceResponse]
    total_devices: int
    
    class Config:
        json_schema_extra = {
            "example": {
                "status_code": 200,
                "message": "Devices retrieved successfully",
                "devices": [
                    {
                        "device_id": "550e8400-e29b-41d4-a716-446655440000",
                        "device_type": "ios",
                        "device_name": "iPhone 14 Pro",
                        "device_location": "San Francisco, USA",
                        "last_active": "2024-01-15T10:30:00",
                        "login_at": "2024-01-15T08:00:00",
                        "ip_address": "192.168.1.1",
                        "fcm_token": "fGcI7vXxQR2:APA91bH...",
                        "is_current": True
                    }
                ],
                "total_devices": 1
            }
        }


class LogoutResponse(BaseModel):
    """Logout response"""
    status_code: int
    message: str
    
    class Config:
        json_schema_extra = {
            "example": {
                "status_code": 200,
                "message": "Logged out successfully"
            }
        }


class LogoutDeviceRequest(BaseModel):
    """Request to logout from a specific device"""
    device_id: str = Field(..., description="Device ID to logout from")

    class Config:
        json_schema_extra = {
            "example": {
                "device_id": "550e8400-e29b-41d4-a716-446655440000"
            }
        }


class UpdateDeviceLocationRequest(BaseModel):
    """Request to update device location"""
    device_id: str = Field(..., description="Device ID to update location for")
    device_location: str = Field(..., min_length=1, max_length=200, description="Device location (city, country)")

    class Config:
        json_schema_extra = {
            "example": {
                "device_id": "550e8400-e29b-41d4-a716-446655440000",
                "device_location": "Mumbai, India"
            }
        }


class UpdateDeviceLocationResponse(BaseModel):
    """Response for device location update"""
    status_code: int
    message: str
    device_id: str
    device_location: str

    class Config:
        json_schema_extra = {
            "example": {
                "status_code": 200,
                "message": "Device location updated successfully",
                "device_id": "550e8400-e29b-41d4-a716-446655440000",
                "device_location": "Mumbai, India"
            }
        }

