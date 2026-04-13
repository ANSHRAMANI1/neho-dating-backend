"""
Notification model for in-app notifications
"""
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
from bson import ObjectId


class InAppNotification(BaseModel):
    """In-app notification model"""
    notification_sent_id: str = Field(default_factory=lambda: str(ObjectId()))
    user_id: str = Field(..., description="User ID who receives the notification")
    notification_type: str = Field(..., description="Type of notification (e.g., new_admires, new_matches)")
    title: str = Field(..., description="Notification title")
    subtitle: str = Field(..., description="Notification subtitle")
    body: Optional[str] = Field(None, description="Notification body/message")
    is_read: bool = Field(default=False, description="Whether notification has been read")
    is_deleted: bool = Field(default=False, description="Whether notification has been deleted")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    # Additional metadata
    sender_user_id: Optional[str] = Field(None, description="User ID who triggered the notification")
    redirection_type: Optional[str] = Field(None, description="Type of redirection (profile, chat, match, etc.)")
    redirection_id: Optional[str] = Field(None, description="ID for redirection")
    data: Optional[dict] = Field(None, description="Additional custom data")
    
    class Config:
        json_schema_extra = {
            "example": {
                "notification_sent_id": "507f1f77bcf86cd799439011",
                "user_id": "507f1f77bcf86cd799439012",
                "notification_type": "new_admires",
                "title": "Someone likes you! ❤️",
                "subtitle": "You have a new admirer",
                "body": "Sarah liked your profile",
                "is_read": False,
                "is_deleted": False,
                "created_at": "2024-01-15T10:30:00Z",
                "sender_user_id": "507f1f77bcf86cd799439013",
                "redirection_type": "profile",
                "redirection_id": "507f1f77bcf86cd799439013"
            }
        }

