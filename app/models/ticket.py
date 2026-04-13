"""
Ticket model for support tickets
"""
from pydantic import BaseModel, Field, EmailStr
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


class TicketModel(BaseModel):
    """Ticket model for storing support tickets in MongoDB"""
    
    id: Optional[PyObjectId] = Field(default=None, alias="_id")
    ticket_id: str = Field(..., description="Unique ticket ID (e.g., TKT-20250116-ABC123)")
    email: EmailStr = Field(..., description="User's email address")
    message: str = Field(..., description="Ticket message/description")
    status: str = Field(default="open", description="Ticket status: open, in_progress, resolved, closed")
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = Field(None, description="Last update timestamp")
    resolved_at: Optional[datetime] = Field(None, description="Resolution timestamp")
    
    # Admin fields
    admin_response: Optional[str] = Field(None, description="Admin's response to the ticket")
    assigned_to: Optional[str] = Field(None, description="Admin user ID assigned to this ticket")
    priority: str = Field(default="normal", description="Ticket priority: low, normal, high, urgent")
    category: Optional[str] = Field(None, description="Ticket category: technical, billing, account, other")
    
    class Config:
        populate_by_name = True
        arbitrary_types_allowed = True
        json_encoders = {ObjectId: str, datetime: lambda v: v.isoformat()}
        json_schema_extra = {
            "example": {
                "ticket_id": "TKT-20250116-ABC123",
                "email": "user@example.com",
                "message": "I'm having trouble uploading my profile picture. The app crashes every time I try to upload an image.",
                "status": "open",
                "created_at": "2025-01-16T10:30:00Z",
                "updated_at": None,
                "resolved_at": None,
                "admin_response": None,
                "assigned_to": None,
                "priority": "normal",
                "category": "technical"
            }
        }

