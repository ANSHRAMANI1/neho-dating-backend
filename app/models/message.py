from datetime import datetime
from typing import Optional, List, Dict, Any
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


class MessageReaction(BaseModel):
    """Reaction to a message"""
    user_id: str = Field(..., description="User who reacted")
    emoji: str = Field(..., description="Emoji reaction")
    reacted_at: datetime = Field(default_factory=datetime.utcnow)


class MessageStatus(BaseModel):
    """Message delivery and read status for each recipient"""
    user_id: str = Field(..., description="Recipient user ID")
    delivered_at: Optional[datetime] = Field(None, description="When message was delivered")
    read_at: Optional[datetime] = Field(None, description="When message was read")
    is_deleted_for_user: bool = Field(default=False, description="Whether user deleted this message")


class ReplyToMessage(BaseModel):
    """Reference to a message being replied to - Full message data"""
    message_id: str = Field(..., description="ID of message being replied to")
    sender_id: str = Field(..., description="Sender of original message")
    sender_name: str = Field(..., description="Name of sender")
    sender_photo_url: Optional[str] = Field(None, description="Photo URL of sender")
    message_type: str = Field(..., description="Type of original message")
    message_text: Optional[str] = Field(None, description="Text of original message")
    attachments: List[Dict[str, Any]] = Field(default_factory=list, description="Attachments of original message")
    created_at: datetime = Field(..., description="When original message was created")


class MessageAttachment(BaseModel):
    """Attachment in a message"""
    file_url: str = Field(..., description="S3 URL of the file")
    file_name: str = Field(..., description="Original filename")
    file_type: str = Field(..., description="MIME type")
    file_size: int = Field(..., description="File size in bytes")
    thumbnail_url: Optional[str] = Field(None, description="Thumbnail URL for images/videos")


class MessageModel(BaseModel):
    """Message Model - Simplified bi-directional format"""

    id: Optional[PyObjectId] = Field(default=None, alias="_id")
    message_id: str = Field(..., description="Unique message ID")
    conversation_id: str = Field(..., description="Shared conversation ID (both users see same messages)")
    sender_id: str = Field(..., description="User ID of sender")
    sender_name: str = Field(..., description="Name of sender (cached)")
    sender_photo_url: Optional[str] = Field(None, description="Profile photo of sender (cached)")

    # Message content
    message_type: str = Field(..., description="Type: text, image, video, audio, file, location, contact")
    message_text: Optional[str] = Field(None, description="Text content of message")
    attachments: List[Dict[str, Any]] = Field(default_factory=list, description="File attachments")

    # Reply functionality
    reply_to: Optional[Dict[str, Any]] = Field(None, description="Message being replied to")

    # Simple flags
    is_deleted: bool = Field(default=False, description="Whether message is deleted")
    is_edited: bool = Field(default=False, description="Whether message was edited")
    is_read: bool = Field(default=False, description="Whether message has been read by recipient")

    # Read status
    read_at: Optional[datetime] = Field(None, description="When message was read by recipient")

    # Metadata
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    
    class Config:
        populate_by_name = True
        arbitrary_types_allowed = True
        json_encoders = {ObjectId: str, datetime: lambda v: v.isoformat()}
        json_schema_extra = {
            "example": {
                "message_id": "msg_507f1f77bcf86cd799439015",
                "conversation_id": "conv_507f1f77bcf86cd799439013",
                "sender_id": "507f1f77bcf86cd799439011",
                "sender_name": "John Doe",
                "sender_photo_url": "https://example.com/photos/john.jpg",
                "message_type": "text",
                "message_text": "Hey, how are you?",
                "attachments": [],
                "reply_to": {
                    "message_id": "msg_507f1f77bcf86cd799439014",
                    "sender_id": "507f1f77bcf86cd799439012",
                    "sender_name": "Jane Doe",
                    "sender_photo_url": "https://example.com/photos/jane.jpg",
                    "message_type": "text",
                    "message_text": "Hi there!",
                    "attachments": [],
                    "created_at": "2024-01-15T10:25:00Z"
                },
                "is_deleted": False,
                "is_edited": False,
                "created_at": "2024-01-15T10:30:00Z",
                "updated_at": "2024-01-15T10:30:00Z"
            }
        }


class BlockedUserModel(BaseModel):
    """Blocked User Model"""
    
    id: Optional[PyObjectId] = Field(default=None, alias="_id")
    blocker_user_id: str = Field(..., description="User who blocked")
    blocked_user_id: str = Field(..., description="User who was blocked")
    blocked_at: datetime = Field(default_factory=datetime.utcnow)
    reason: Optional[str] = Field(None, description="Reason for blocking")
    
    class Config:
        populate_by_name = True
        arbitrary_types_allowed = True
        json_encoders = {ObjectId: str}

