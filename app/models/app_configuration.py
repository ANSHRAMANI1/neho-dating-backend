from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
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


class AppConfigurationModel(BaseModel):
    """App Configuration database model"""
    
    id: Optional[PyObjectId] = Field(default=None, alias="_id")
    app_current_version: str = Field(..., description="Current app version (e.g., '1.0.0')")
    last_supported_version: str = Field(..., description="Last supported app version (e.g., '0.9.0')")
    maintenance: bool = Field(default=False, description="Maintenance mode flag")
    maintenance_message: Optional[str] = Field(None, description="Message to display during maintenance")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    
    class Config:
        populate_by_name = True
        arbitrary_types_allowed = True
        json_encoders = {ObjectId: str}
        json_schema_extra = {
            "example": {
                "app_current_version": "1.0.0",
                "last_supported_version": "0.9.0",
                "maintenance": False,
                "maintenance_message": None
            }
        }

