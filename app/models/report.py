"""
Report model for user reports
"""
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


class ReportModel(BaseModel):
    """Report model for storing user reports in MongoDB"""
    
    id: Optional[PyObjectId] = Field(default=None, alias="_id")
    report_id: str = Field(default_factory=lambda: str(ObjectId()), description="Unique report ID")
    reporter_user_id: str = Field(..., description="User ID who is reporting")
    reported_user_id: str = Field(..., description="User ID being reported")
    report_message: str = Field(..., description="Report message/reason")
    report_type: Optional[str] = Field(default="user_report", description="Type of report")
    status: str = Field(default="pending", description="Report status: pending, reviewed, resolved, dismissed")
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    reviewed_at: Optional[datetime] = Field(None, description="When report was reviewed by admin")
    
    # Admin fields
    reviewed_by: Optional[str] = Field(None, description="Admin user ID who reviewed the report")
    admin_notes: Optional[str] = Field(None, description="Admin notes on the report")
    action_taken: Optional[str] = Field(None, description="Action taken by admin")
    
    class Config:
        populate_by_name = True
        arbitrary_types_allowed = True
        json_encoders = {ObjectId: str, datetime: lambda v: v.isoformat()}
        json_schema_extra = {
            "example": {
                "report_id": "507f1f77bcf86cd799439011",
                "reporter_user_id": "507f1f77bcf86cd799439012",
                "reported_user_id": "507f1f77bcf86cd799439013",
                "report_message": "This user is sending inappropriate messages",
                "report_type": "user_report",
                "status": "pending",
                "created_at": "2025-01-11T10:30:00Z",
                "updated_at": "2025-01-11T10:30:00Z"
            }
        }

