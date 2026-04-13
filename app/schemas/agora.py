"""
Agora RTC Schemas

Request and response schemas for Agora voice/video call token generation
"""

from pydantic import BaseModel, Field, field_validator
from typing import Literal, List


class GenerateCallTokenRequest(BaseModel):
    """Request schema for generating Agora call token"""
    
    conversation_id: str = Field(
        ...,
        description="Conversation ID (used as Agora channel name)",
        min_length=1
    )
    matched_user_id: str = Field(
        ...,
        description="ID of the user you're calling",
        min_length=1
    )
    call_type: Literal["video", "audio"] = Field(
        default="video",
        description="Type of call: 'video' or 'audio'"
    )
    expiration_time_seconds: int = Field(
        default=3600,
        description="Token validity duration in seconds (default: 1 hour)",
        ge=60,  # Minimum 1 minute
        le=86400  # Maximum 24 hours
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "conversation_id": "conv_694651dd81a646099f44a038_694651e181a646099f44a03a",
                "matched_user_id": "694651e181a646099f44a03a",
                "call_type": "video",
                "expiration_time_seconds": 3600
            }
        }


class CallTokenResponse(BaseModel):
    """Response schema for Agora call token"""

    channel_name: str = Field(..., description="Agora channel name (conversation_id)")
    token: str = Field(..., description="Agora RTC token")
    uid: int = Field(..., description="User ID (0 = auto-assigned by Agora)")
    call_type: str = Field(..., description="Type of call: 'video' or 'audio'")
    expires_at: int = Field(..., description="Token expiration timestamp (Unix timestamp)")
    expiration_time_seconds: int = Field(..., description="Token validity duration in seconds")
    current_user_id: str = Field(..., description="Current user's ID")
    matched_user_id: str = Field(..., description="Matched user's ID")
    fcm_tokens: List[str] = Field(default=[], description="List of current user's FCM tokens from all devices")
    
    class Config:
        json_schema_extra = {
            "example": {
                "app_id": "your_agora_app_id",
                "channel_name": "conv_694651dd81a646099f44a038_694651e181a646099f44a03a",
                "token": "007eJxTYBBbsNP3xR7Pz4YL9y3a...",
                "uid": 0,
                "call_type": "video",
                "expires_at": 1735654321,
                "expiration_time_seconds": 3600,
                "current_user_id": "694651dd81a646099f44a038",
                "matched_user_id": "694651e181a646099f44a03a"
            }
        }


class GenerateCallTokenResponse(BaseModel):
    """Wrapper response for call token generation"""
    
    status_code: int = Field(200, description="HTTP status code")
    message: str = Field(..., description="Response message")
    data: CallTokenResponse = Field(..., description="Call token data")
    
    class Config:
        json_schema_extra = {
            "example": {
                "status_code": 200,
                "message": "Call token generated successfully",
                "data": {
                    "channel_name": "conv_694651dd81a646099f44a038_694651e181a646099f44a03a",
                    "token": "007eJxTYBBbsNP3xR7Pz4YL9y3a...",
                    "uid": 0,
                    "call_type": "video",
                    "expires_at": 1735654321,
                    "expiration_time_seconds": 3600,
                    "current_user_id": "694651dd81a646099f44a038",
                    "matched_user_id": "694651e181a646099f44a03a",
                    "fcm_tokens": [
                        "fGcI7vXxQR2:APA91bH...",
                        "dHbJ8wYyTS3:APA91bK..."
                    ]
                }
            }
        }

