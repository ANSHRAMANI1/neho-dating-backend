from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field, HttpUrl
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


class QRCodeModel(BaseModel):
    """QR Code database model"""
    
    id: Optional[PyObjectId] = Field(default=None, alias="_id")
    user_id: str = Field(..., description="User ID who created the QR code")
    color_hex: str = Field(..., description="Hex color code for QR code (e.g., #000000)")
    scan_url: str = Field(..., description="URL that the QR code will redirect to")
    logo_url: Optional[str] = Field(None, description="URL of the logo image (if provided)")
    qr_code_url: str = Field(..., description="Public URL of the generated QR code in S3")
    has_logo: bool = Field(default=False, description="Whether QR code has a logo")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    
    class Config:
        populate_by_name = True
        arbitrary_types_allowed = True
        json_encoders = {ObjectId: str}
        json_schema_extra = {
            "example": {
                "user_id": "507f1f77bcf86cd799439011",
                "color_hex": "#FF1493",
                "scan_url": "https://www.nehodating.com/profile/johndoe",
                "logo_url": "https://example.com/logo.png",
                "qr_code_url": "https://s3.amazonaws.com/bucket/qr_codes/abc123.png",
                "has_logo": True,
                "created_at": "2024-01-01T00:00:00",
                "updated_at": "2024-01-01T00:00:00"
            }
        }

