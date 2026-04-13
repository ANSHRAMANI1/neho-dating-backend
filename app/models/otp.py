from datetime import datetime, timedelta
from typing import Optional
from pydantic import BaseModel, EmailStr, Field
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


class OTPModel(BaseModel):
    """OTP database model"""
    
    id: Optional[PyObjectId] = Field(default=None, alias="_id")
    email: EmailStr
    otp_code: str
    purpose: str  # "registration", "password_reset", etc.
    is_verified: bool = False
    attempts: int = 0
    max_attempts: int = 5
    created_at: datetime = Field(default_factory=datetime.utcnow)
    expires_at: datetime = Field(default_factory=lambda: datetime.utcnow() + timedelta(minutes=10))
    
    class Config:
        populate_by_name = True
        arbitrary_types_allowed = True
        json_encoders = {ObjectId: str}
        json_schema_extra = {
            "example": {
                "email": "user@example.com",
                "otp_code": "1234",
                "purpose": "registration",
                "is_verified": False,
                "attempts": 0
            }
        }

