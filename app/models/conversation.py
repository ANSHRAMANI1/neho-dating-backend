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


class ConversationParticipant(BaseModel):
    """Participant in a conversation"""
    user_id: str = Field(..., description="User ID")
    joined_at: datetime = Field(default_factory=datetime.utcnow)
    is_muted: bool = Field(default=False, description="Whether notifications are muted")
    is_blocked: bool = Field(default=False, description="Whether user is blocked")
    last_read_message_id: Optional[str] = Field(None, description="Last message read by this user")
    last_read_at: Optional[datetime] = Field(None, description="When user last read messages")
    unread_count: int = Field(default=0, description="Number of unread messages")
    cleared_at: Optional[datetime] = Field(None, description="When user cleared chat history")


class ConversationModel(BaseModel):
    """Conversation/Chat Thread Model"""

    id: Optional[PyObjectId] = Field(default=None, alias="_id")
    participants: List[ConversationParticipant] = Field(..., description="List of participants")
    conversation_type: str = Field(default="one_to_one", description="Type: one_to_one or group")

    # Group chat specific fields
    group_name: Optional[str] = Field(None, description="Group name (for group chats)")
    group_photo_url: Optional[str] = Field(None, description="Group photo URL")
    group_admin_ids: List[str] = Field(default_factory=list, description="Admin user IDs for group")

    # Last message info (for chat list preview)
    last_message_text: Optional[str] = Field(None, description="Preview of last message")
    last_message_type: Optional[str] = Field(None, description="Type of last message")
    last_message_sender_id: Optional[str] = Field(None, description="Sender of last message")
    last_message_at: Optional[datetime] = Field(None, description="Timestamp of last message")

    # Metadata
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    is_active: bool = Field(default=True, description="Whether conversation is active")

    class Config:
        populate_by_name = True
        arbitrary_types_allowed = True
        json_encoders = {ObjectId: str}
        json_schema_extra = {
            "example": {
                "participants": [
                    {
                        "user_id": "507f1f77bcf86cd799439011",
                        "joined_at": "2024-01-01T00:00:00",
                        "is_muted": False,
                        "is_blocked": False,
                        "unread_count": 5
                    },
                    {
                        "user_id": "507f1f77bcf86cd799439012",
                        "joined_at": "2024-01-01T00:00:00",
                        "is_muted": False,
                        "is_blocked": False,
                        "unread_count": 0
                    }
                ],
                "conversation_type": "one_to_one",
                "last_message_text": "Hey, how are you?",
                "last_message_type": "text",
                "last_message_sender_id": "507f1f77bcf86cd799439011",
                "last_message_at": "2024-01-01T12:00:00",
                "created_at": "2024-01-01T00:00:00",
                "updated_at": "2024-01-01T12:00:00"
            }
        }


class BiDirectionalConversation(BaseModel):
    """
    Bi-directional conversation model - one document per user
    Each user has their own conversation document with the other user's info
    """

    id: Optional[PyObjectId] = Field(default=None, alias="_id")
    conversation_id: str = Field(..., description="Shared conversation ID for both users")
    user_id: str = Field(..., description="Owner of this conversation document")
    other_user_id: str = Field(..., description="The other user in the conversation")

    # Other user's cached info (for quick display)
    other_user_name: Optional[str] = Field(None, description="Other user's name")
    other_user_username: Optional[str] = Field(None, description="Other user's username")
    other_user_photo_url: Optional[str] = Field(None, description="Other user's profile picture")
    other_user_is_online: bool = Field(default=False, description="Other user's online status")
    other_user_last_seen: Optional[datetime] = Field(None, description="Other user's last seen time")
    other_user_is_verified: bool = Field(default=False, description="Other user's verification status (deprecated)")
    other_user_verified_status: str = Field(default="unverified", description="Other user's verification status: unverified, process, verified")

    # Last message info (for chat list preview)
    last_message_text: Optional[str] = Field(None, description="Preview of last message")
    last_message_type: Optional[str] = Field(None, description="Type of last message")
    last_message_sender_id: Optional[str] = Field(None, description="Sender of last message")
    last_message_at: Optional[datetime] = Field(None, description="Timestamp of last message")

    # Messages array (stored in conversation document)
    messages: List[Dict[str, Any]] = Field(default_factory=list, description="Array of messages in this conversation")

    # User-specific settings
    unread_count: int = Field(default=0, description="Number of unread messages")
    is_muted: bool = Field(default=False, description="Whether notifications are muted")
    muted_until: Optional[datetime] = Field(None, description="When mute expires (None = always muted)")
    is_blocked: bool = Field(default=False, description="Whether other user is blocked (bi-directional)")
    blocked_by_me: bool = Field(default=False, description="Whether I blocked the other user")
    is_unmatched: bool = Field(default=False, description="Whether conversation is unmatched")
    is_favorite: bool = Field(default=False, description="Whether conversation is favorited")
    is_pinned: bool = Field(default=False, description="Whether conversation is pinned to top")
    disappearing_messages_duration: str = Field(default="off", description="Disappearing messages duration: 'off', '24_hours', '7_days', '30_days', '90_days'")

    # Metadata
    last_read_message_id: Optional[str] = Field(None, description="Last message read by this user")
    last_read_at: Optional[datetime] = Field(None, description="When user last read messages")
    cleared_at: Optional[datetime] = Field(None, description="When user cleared chat history")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        populate_by_name = True
        arbitrary_types_allowed = True
        json_encoders = {ObjectId: str}
        json_schema_extra = {
            "example": {
                "conversation_id": "conv_507f1f77bcf86cd799439013",
                "user_id": "507f1f77bcf86cd799439011",
                "other_user_id": "507f1f77bcf86cd799439012",
                "other_user_name": "Jane Doe",
                "other_user_username": "janedoe",
                "other_user_photo_url": "https://example.com/photo.jpg",
                "other_user_is_online": True,
                "other_user_last_seen": "2024-01-15T10:30:00",
                "other_user_is_verified": True,
                "last_message_text": "Hey! How are you?",
                "last_message_type": "text",
                "last_message_sender_id": "507f1f77bcf86cd799439011",
                "last_message_at": "2024-01-15T10:30:00",
                "unread_count": 0,
                "is_muted": False,
                "is_blocked": False,
                "blocked_by_me": False,
                "is_unmatched": False,
                "is_favorite": False,
                "disappearing_messages_duration": "off",
                "created_at": "2024-01-15T10:30:00",
                "updated_at": "2024-01-15T10:30:00"
            }
        }

