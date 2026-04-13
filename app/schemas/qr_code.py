from pydantic import BaseModel, Field, field_validator, HttpUrl
from typing import Optional
from datetime import datetime
import re


class GenerateQRCodeRequest(BaseModel):
    """Request schema for generating QR code"""
    color_hex: str = Field(..., description="Hex color code for QR code (e.g., #000000 or #FF1493)")
    scan_url: str = Field(..., description="URL that the QR code will redirect to")
    logo_url: Optional[str] = Field(None, description="URL of the logo image (optional)")
    
    @field_validator('color_hex')
    @classmethod
    def validate_color_hex(cls, v):
        """Validate hex color code"""
        # Remove # if present
        color = v.strip()
        if not color.startswith('#'):
            color = f'#{color}'
        
        # Validate hex format
        if not re.match(r'^#[0-9A-Fa-f]{6}$', color):
            raise ValueError('Invalid hex color code. Must be in format #RRGGBB (e.g., #FF1493)')
        
        return color.upper()
    
    @field_validator('scan_url')
    @classmethod
    def validate_scan_url(cls, v):
        """Validate scan URL"""
        if not v:
            raise ValueError('scan_url cannot be empty')
        
        # Add https:// if no protocol specified
        if not v.startswith(('http://', 'https://')):
            v = f'https://{v}'
        
        return v
    
    @field_validator('logo_url')
    @classmethod
    def validate_logo_url(cls, v):
        """Validate logo URL"""
        if v is None:
            return v
        
        if not v:
            return None
        
        # Add https:// if no protocol specified
        if not v.startswith(('http://', 'https://')):
            v = f'https://{v}'
        
        return v
    
    class Config:
        json_schema_extra = {
            "example": {
                "color_hex": "#FF1493",
                "scan_url": "https://www.nehodating.com/profile/johndoe",
                "logo_url": "https://example.com/logo.png"
            }
        }


class QRCodeResponse(BaseModel):
    """Response schema for QR code generation"""
    qr_code_id: str = Field(..., description="Unique ID of the QR code")
    user_id: str = Field(..., description="User ID who created the QR code")
    color_hex: str = Field(..., description="Hex color code used")
    scan_url: str = Field(..., description="URL that the QR code redirects to")
    logo_url: Optional[str] = Field(None, description="URL of the logo image")
    qr_code_url: str = Field(..., description="Public URL of the generated QR code")
    has_logo: bool = Field(..., description="Whether QR code has a logo")
    created_at: datetime = Field(..., description="Creation timestamp")
    
    class Config:
        json_schema_extra = {
            "example": {
                "qr_code_id": "507f1f77bcf86cd799439011",
                "user_id": "507f1f77bcf86cd799439012",
                "color_hex": "#FF1493",
                "scan_url": "https://www.nehodating.com/profile/johndoe",
                "logo_url": "https://example.com/logo.png",
                "qr_code_url": "https://s3.amazonaws.com/bucket/qr_codes/abc123.png",
                "has_logo": True,
                "created_at": "2024-01-01T00:00:00"
            }
        }


class GetQRCodeResponse(BaseModel):
    """Response schema for getting QR code details"""
    qr_code_id: str
    user_id: str
    color_hex: str
    scan_url: str
    logo_url: Optional[str]
    qr_code_url: str
    has_logo: bool
    created_at: datetime
    updated_at: datetime
    
    class Config:
        json_schema_extra = {
            "example": {
                "qr_code_id": "507f1f77bcf86cd799439011",
                "user_id": "507f1f77bcf86cd799439012",
                "color_hex": "#FF1493",
                "scan_url": "https://www.nehodating.com/profile/johndoe",
                "logo_url": "https://example.com/logo.png",
                "qr_code_url": "https://s3.amazonaws.com/bucket/qr_codes/abc123.png",
                "has_logo": True,
                "created_at": "2024-01-01T00:00:00",
                "updated_at": "2024-01-01T00:00:00"
            }
        }


class QRCodeListResponse(BaseModel):
    """Response schema for listing QR codes"""
    total: int
    qr_codes: list[GetQRCodeResponse]
    
    class Config:
        json_schema_extra = {
            "example": {
                "total": 1,
                "qr_codes": [
                    {
                        "qr_code_id": "507f1f77bcf86cd799439011",
                        "user_id": "507f1f77bcf86cd799439012",
                        "color_hex": "#FF1493",
                        "scan_url": "https://www.nehodating.com/profile/johndoe",
                        "logo_url": "https://example.com/logo.png",
                        "qr_code_url": "https://s3.amazonaws.com/bucket/qr_codes/abc123.png",
                        "has_logo": True,
                        "created_at": "2024-01-01T00:00:00",
                        "updated_at": "2024-01-01T00:00:00"
                    }
                ]
            }
        }

