from pydantic import BaseModel, Field, field_validator
from typing import Optional, List, Dict, Any
from datetime import datetime
from fastapi import UploadFile


# ==================== Message Schemas ====================

class SendMessageRequest(BaseModel):
    """Request to send a message"""
    conversation_id: Optional[str] = Field(None, description="Conversation ID (if existing)")
    recipient_user_id: Optional[str] = Field(None, description="Recipient user ID (for new conversation)")
    message_type: str = Field(..., description="Type: text, image, video, audio, file, location, contact")
    message_text: Optional[str] = Field(None, description="Text content")
    reply_to_message_id: Optional[str] = Field(None, description="Message ID being replied to")
    
    @field_validator('message_type')
    @classmethod
    def validate_message_type(cls, v):
        allowed = ['text', 'image', 'video', 'audio', 'file', 'location', 'contact']
        if v not in allowed:
            raise ValueError(f'message_type must be one of: {", ".join(allowed)}')
        return v
    
    class Config:
        json_schema_extra = {
            "example": {
                "conversation_id": "507f1f77bcf86cd799439013",
                "message_type": "text",
                "message_text": "Hey, how are you?",
                "reply_to_message_id": "507f1f77bcf86cd799439014"
            }
        }


class DeleteMessageRequest(BaseModel):
    """Request to delete a message"""
    delete_type: str = Field(..., description="Type: delete_for_me or delete_for_everyone")
    
    @field_validator('delete_type')
    @classmethod
    def validate_delete_type(cls, v):
        allowed = ['delete_for_me', 'delete_for_everyone']
        if v not in allowed:
            raise ValueError(f'delete_type must be one of: {", ".join(allowed)}')
        return v
    
    class Config:
        json_schema_extra = {
            "example": {
                "delete_type": "delete_for_everyone"
            }
        }


class MessageResponse(BaseModel):
    """Response for a single message"""
    message_id: str
    conversation_id: str
    sender_id: str
    sender_name: Optional[str] = None
    sender_photo_url: Optional[str] = None
    message_type: str
    message_text: Optional[str] = None
    attachments: List[dict] = []
    reply_to: Optional[dict] = None
    reactions: List[dict] = []
    is_deleted_for_everyone: bool = False
    is_edited: bool = False
    is_read: bool = False  # New field: whether message has been read
    edited_at: Optional[datetime] = None
    sent_at: datetime
    delivered_at: Optional[datetime] = None
    read_at: Optional[datetime] = None
    is_sent_by_me: bool = False
    is_deleted_for_me: bool = False
    
    class Config:
        json_schema_extra = {
            "example": {
                "message_id": "507f1f77bcf86cd799439015",
                "conversation_id": "507f1f77bcf86cd799439013",
                "sender_id": "507f1f77bcf86cd799439011",
                "sender_name": "John Doe",
                "sender_photo_url": "https://...",
                "message_type": "text",
                "message_text": "Hey, how are you?",
                "attachments": [],
                "reply_to": {
                    "message_id": "msg_507f1f77bcf86cd799439014",
                    "sender_id": "507f1f77bcf86cd799439012",
                    "sender_name": "Jane Doe",
                    "sender_photo_url": "https://...",
                    "message_type": "text",
                    "message_text": "Hi there!",
                    "attachments": [],
                    "created_at": "2024-01-01T11:55:00"
                },
                "reactions": [{"user_id": "...", "emoji": "❤️"}],
                "is_deleted_for_everyone": False,
                "is_edited": False,
                "sent_at": "2024-01-01T12:00:00",
                "is_sent_by_me": True
            }
        }


# ==================== Conversation Schemas ====================

class StartConversationRequest(BaseModel):
    """Request to start a new conversation"""
    recipient_user_id: str = Field(..., description="User ID to start conversation with")
    initial_message: Optional[str] = Field(None, description="Optional initial message from current user to recipient")
    reply_message: Optional[str] = Field(None, description="Optional reply message from recipient to current user")

    class Config:
        json_schema_extra = {
            "example": {
                "recipient_user_id": "507f1f77bcf86cd799439012",
                "initial_message": "Hi there! I saw your profile and would love to connect.",
                "reply_message": "Thanks for reaching out! I'd love to chat."
            }
        }


class ConversationResponse(BaseModel):
    """Response for a conversation - returns exact database structure"""
    id: Optional[str] = Field(None, alias="_id")
    conversation_id: str
    user_id: str
    other_user_id: str

    # Other user's cached info
    other_user_name: Optional[str] = None
    other_user_username: Optional[str] = None
    other_user_photo_url: Optional[str] = None
    other_user_is_online: bool = False
    other_user_last_seen: Optional[datetime] = None
    other_user_is_verified: bool = False  # Deprecated
    other_user_verified_status: str = "unverified"  # New field: "unverified", "process", "verified"

    # Last message info
    last_message_text: Optional[str] = None
    last_message_type: Optional[str] = None
    last_message_sender_id: Optional[str] = None
    last_message_at: Optional[datetime] = None

    # Messages array (stored in conversation document)
    messages: List[Dict[str, Any]] = Field(default_factory=list)

    # User-specific settings
    unread_count: int = 0
    is_muted: bool = False
    muted_until: Optional[datetime] = None
    is_blocked: bool = False
    blocked_by_me: bool = False
    is_unmatched: bool = False
    is_favorite: bool = False
    is_pinned: bool = False

    # Metadata
    last_read_message_id: Optional[str] = None
    last_read_at: Optional[datetime] = None
    cleared_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        populate_by_name = True
        json_schema_extra = {
            "example": {
                "_id": "507f1f77bcf86cd799439011",
                "conversation_id": "conv_507f1f77bcf86cd799439013",
                "user_id": "507f1f77bcf86cd799439011",
                "other_user_id": "507f1f77bcf86cd799439012",
                "other_user_name": "Jane Doe",
                "other_user_username": "janedoe",
                "other_user_photo_url": "https://...",
                "other_user_is_online": True,
                "other_user_is_verified": True,
                "last_message_text": "See you tomorrow!",
                "last_message_type": "text",
                "last_message_at": "2024-01-01T12:00:00",
                "messages": [],
                "unread_count": 3,
                "is_muted": False,
                "is_blocked": False,
                "blocked_by_me": False,
                "is_unmatched": False,
                "is_favorite": False,
                "created_at": "2024-01-01T00:00:00",
                "updated_at": "2024-01-01T12:00:00"
            }
        }


class ConversationListResponse(BaseModel):
    """Response for list of conversations with cache-based pagination"""
    total: int
    has_more: bool = Field(..., description="Whether there are more results available")
    next_cursor: Optional[str] = Field(None, description="Cursor for next page (pass as 'cursor' parameter)")
    conversations: List[ConversationResponse]

    class Config:
        json_schema_extra = {
            "example": {
                "total": 10,
                "has_more": True,
                "next_cursor": "next",
                "conversations": []
            }
        }


class ConversationDetailResponse(BaseModel):
    """Detailed conversation info - returns exact database structure with additional user details"""
    id: Optional[str] = Field(None, alias="_id")
    conversation_id: str
    user_id: str
    other_user_id: str

    # Other user's cached info
    other_user_name: Optional[str] = None
    other_user_username: Optional[str] = None
    other_user_photo_url: Optional[str] = None
    other_user_is_online: bool = False
    other_user_last_seen: Optional[datetime] = None
    other_user_is_verified: bool = False  # Deprecated
    other_user_verified_status: str = "unverified"  # New field: "unverified", "process", "verified"

    # Additional user details (fetched fresh for detail view)
    other_user_email: Optional[str] = None
    other_user_bio: Optional[str] = None

    # Last message info
    last_message_text: Optional[str] = None
    last_message_type: Optional[str] = None
    last_message_sender_id: Optional[str] = None
    last_message_at: Optional[datetime] = None

    # Messages array (stored in conversation document)
    messages: List[Dict[str, Any]] = Field(default_factory=list)

    # User-specific settings
    unread_count: int = 0
    is_muted: bool = False
    muted_until: Optional[datetime] = None
    is_blocked: bool = False
    blocked_by_me: bool = False
    is_blocked_by_other: bool = False
    is_unmatched: bool = False
    is_favorite: bool = False
    is_pinned: bool = False

    # Media shared in conversation
    shared_media_count: int = 0
    shared_docs_count: int = 0
    shared_links_count: int = 0
    shared_media: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Shared media, docs, and links in conversation"
    )

    # Disappearing messages
    disappearing_messages_duration: Optional[str] = Field(
        default="off",
        description="Disappearing messages duration: 'off', '24_hours', '7_days', '30_days', '90_days'"
    )
    other_user_is_verified: Optional[bool] = Field(default=False, description="Whether other user is verified")

    # Metadata
    last_read_message_id: Optional[str] = None
    last_read_at: Optional[datetime] = None
    cleared_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        populate_by_name = True
        json_schema_extra = {
            "example": {
                "_id": "507f1f77bcf86cd799439011",
                "conversation_id": "conv_507f1f77bcf86cd799439013",
                "user_id": "507f1f77bcf86cd799439011",
                "other_user_id": "507f1f77bcf86cd799439012",
                "other_user_name": "Hasti Sharma",
                "other_user_username": "@hasti_sharma_0101",
                "other_user_photo_url": "https://...",
                "other_user_bio": "Love traveling and photography",
                "other_user_is_verified": True,
                "other_user_is_online": False,
                "other_user_last_seen": "2024-01-01T11:30:00",
                "messages": [],
                "is_muted": False,
                "is_blocked": False,
                "is_unmatched": False,
                "is_favorite": False,
                "disappearing_messages_duration": "off",
                "shared_media_count": 24,
                "shared_docs_count": 5,
                "shared_links_count": 12,
                "shared_media": {
                    "media": [
                        {
                            "message_id": "msg_123",
                            "message_type": "image",
                            "file_url": "https://example.com/image.jpg",
                            "file_name": "photo.jpg",
                            "sent_at": "2024-01-01T10:00:00"
                        }
                    ],
                    "docs": [
                        {
                            "message_id": "msg_456",
                            "message_type": "file",
                            "file_url": "https://example.com/doc.pdf",
                            "file_name": "Biodata.PDF",
                            "sent_at": "2024-01-01T09:00:00"
                        }
                    ],
                    "links": [
                        {
                            "message_id": "msg_789",
                            "message_type": "text",
                            "message_text": "Check this: https://example.com",
                            "sent_at": "2024-01-01T08:00:00"
                        }
                    ]
                },
                "created_at": "2024-01-01T00:00:00",
                "updated_at": "2024-01-01T12:00:00"
            }
        }


# ==================== Action Schemas ====================

class MuteConversationRequest(BaseModel):
    """Request to mute conversation with duration"""
    duration: str = Field(..., description="Mute duration: '8_hours', '1_week', 'always'")

    @field_validator('duration')
    @classmethod
    def validate_duration(cls, v):
        allowed = ['8_hours', '1_week', 'always']
        if v not in allowed:
            raise ValueError(f"Duration must be one of: {', '.join(allowed)}")
        return v

    class Config:
        json_schema_extra = {
            "example": {
                "duration": "1_week"
            }
        }


class BlockUserRequest(BaseModel):
    """Request to block a user"""
    user_id: str = Field(..., description="User ID to block")
    reason: Optional[str] = Field(None, description="Reason for blocking")

    class Config:
        json_schema_extra = {
            "example": {
                "user_id": "507f1f77bcf86cd799439012",
                "reason": "Inappropriate behavior"
            }
        }


class DisappearingMessagesRequest(BaseModel):
    """Request to update disappearing messages duration"""
    duration: str = Field(..., description="Duration: 'off', '24_hours', '7_days', '30_days', '90_days'")

    @field_validator('duration')
    @classmethod
    def validate_duration(cls, v):
        allowed = ['off', '24_hours', '7_days', '30_days', '90_days']
        if v not in allowed:
            raise ValueError(f"Duration must be one of: {', '.join(allowed)}")
        return v

    class Config:
        json_schema_extra = {
            "example": {
                "duration": "24_hours"
            }
        }


class SearchMessagesRequest(BaseModel):
    """Request to search messages in a conversation"""
    query: str = Field(..., description="Search query")
    
    class Config:
        json_schema_extra = {
            "example": {
                "query": "meeting tomorrow"
            }
        }


class GetMessagesResponse(BaseModel):
    """Response for getting messages"""
    total: int
    messages: List[MessageResponse]
    has_more: bool = False
    
    class Config:
        json_schema_extra = {
            "example": {
                "total": 50,
                "messages": [],
                "has_more": True
            }
        }

