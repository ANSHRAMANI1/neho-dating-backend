"""
Ticket Management Schemas
"""

from pydantic import BaseModel, Field, EmailStr
from typing import Optional
from datetime import datetime


class CreateTicketRequest(BaseModel):
    """Request schema for creating a support ticket"""
    
    email: EmailStr = Field(..., description="User's email address")
    message: str = Field(..., min_length=10, max_length=2000, description="Ticket message/description")
    
    class Config:
        json_schema_extra = {
            "example": {
                "email": "user@example.com",
                "message": "I'm having trouble uploading my profile picture. The app crashes every time I try to upload an image."
            }
        }


class TicketResponse(BaseModel):
    """Response schema for ticket creation"""
    
    status_code: int = Field(default=201, description="HTTP status code")
    success: bool = Field(..., description="Whether the ticket was created successfully")
    message: str = Field(..., description="Response message")
    ticket_id: str = Field(..., description="Unique ticket ID")
    email: EmailStr = Field(..., description="Email address where confirmation was sent")
    
    class Config:
        json_schema_extra = {
            "example": {
                "status_code": 201,
                "success": True,
                "message": "Support ticket created successfully. Confirmation email sent.",
                "ticket_id": "TKT-20250116-ABC123",
                "email": "user@example.com"
            }
        }


class TicketDetails(BaseModel):
    """Detailed ticket information"""
    
    ticket_id: str = Field(..., description="Unique ticket ID")
    email: EmailStr = Field(..., description="User's email address")
    message: str = Field(..., description="Ticket message/description")
    status: str = Field(default="open", description="Ticket status: open, in_progress, resolved, closed")
    created_at: datetime = Field(..., description="Ticket creation timestamp")
    updated_at: Optional[datetime] = Field(None, description="Last update timestamp")
    resolved_at: Optional[datetime] = Field(None, description="Resolution timestamp")
    admin_response: Optional[str] = Field(None, description="Admin's response to the ticket")
    
    class Config:
        json_schema_extra = {
            "example": {
                "ticket_id": "TKT-20250116-ABC123",
                "email": "user@example.com",
                "message": "I'm having trouble uploading my profile picture.",
                "status": "open",
                "created_at": "2025-01-16T10:30:00Z",
                "updated_at": None,
                "resolved_at": None,
                "admin_response": None
            }
        }


class GetTicketResponse(BaseModel):
    """Response schema for getting ticket details"""
    
    status_code: int = Field(default=200, description="HTTP status code")
    success: bool = Field(..., description="Whether the request was successful")
    ticket: TicketDetails = Field(..., description="Ticket details")
    
    class Config:
        json_schema_extra = {
            "example": {
                "status_code": 200,
                "success": True,
                "ticket": {
                    "ticket_id": "TKT-20250116-ABC123",
                    "email": "user@example.com",
                    "message": "I'm having trouble uploading my profile picture.",
                    "status": "open",
                    "created_at": "2025-01-16T10:30:00Z",
                    "updated_at": None,
                    "resolved_at": None,
                    "admin_response": None
                }
            }
        }

