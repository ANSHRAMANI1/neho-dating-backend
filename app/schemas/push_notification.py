from pydantic import BaseModel, Field, field_validator
from typing import Optional, Dict, List


class NotificationData(BaseModel):
    """Notification data model"""
    title: str = Field(..., description="Notification title")
    body: str = Field(..., description="Notification body/message")
    image: Optional[str] = Field(None, description="Image URL for notification")
    data: Optional[Dict[str, str]] = Field(None, description="Additional custom data")
    # Platform-specific options
    android_channel_id: Optional[str] = Field("default", description="Android notification channel ID")
    android_priority: Optional[str] = Field("high", description="Android priority (high, normal)")
    ios_badge: Optional[int] = Field(None, description="iOS badge count")
    ios_sound: Optional[str] = Field("default", description="iOS notification sound")
    android_sound: Optional[str] = Field("default", description="Android notification sound")


class SendNotificationRequest(BaseModel):
    """Request model for sending notification to multiple devices"""
    fcm_tokens: List[str] = Field(..., description="List of FCM tokens of the target devices", min_length=1)
    notification: NotificationData = Field(..., description="Notification data")

    @field_validator('fcm_tokens')
    @classmethod
    def validate_fcm_tokens(cls, v):
        if not v:
            raise ValueError('fcm_tokens list cannot be empty')
        # Remove duplicates while preserving order
        seen = set()
        unique_tokens = []
        for token in v:
            if token and token not in seen:
                seen.add(token)
                unique_tokens.append(token)
        if not unique_tokens:
            raise ValueError('fcm_tokens list must contain at least one valid token')
        return unique_tokens

    class Config:
        json_schema_extra = {
            "example": {
                "fcm_tokens": [
                    "fGcI7vXxQR2:APA91bH...",
                    "dHbJ8wYyTS3:APA91bK...",
                    "eKcL9xZzUT4:APA91bM..."
                ],
                "notification": {
                    "title": "New Match! 💫",
                    "body": "Sarah liked you back! Start chatting now.",
                    "image": "https://example.com/logo.png",
                    "data": {
                        "redirection_type": "profile",
                        "redirection_id": "507f1f77bcf86cd799439012"
                    },
                    "android_channel_id": "default",
                    "android_priority": "high",
                    "ios_badge": 1,
                    "ios_sound": "default",
                    "android_sound": "default"
                }
            }
        }

class SendAgoreNotificationRequest(BaseModel):
    """Request model for sending notification to multiple devices"""
    to: List[str] = Field(..., description="List of FCM tokens of the target devices", min_length=1)
    data: Optional[Dict[str, str]]

    @field_validator('to')
    @classmethod
    def validate_to(cls, v):
        if not v:
            raise ValueError('to list cannot be empty')
        # Remove duplicates while preserving order
        seen = set()
        unique_tokens = []
        for token in v:
            if token and token not in seen:
                seen.add(token)
                unique_tokens.append(token)
        if not unique_tokens:
            raise ValueError('to list must contain at least one valid token')
        return unique_tokens

    class Config:
        json_schema_extra = {
            "example": {
                "to": [
                    "fGcI7vXxQR2:APA91bH...",
                    "dHbJ8wYyTS3:APA91bK...",
                    "eKcL9xZzUT4:APA91bM..."
                ],
                "data": {
                    "redirection_type": "profile",
                    "redirection_id": "507f1f77bcf86cd799439012"
                }
            }
        }


class SendNotificationResponse(BaseModel):
    """Response model for send notification"""
    success: bool = Field(..., description="Whether the notification was sent successfully")
    success_count: int = Field(..., description="Number of devices that received the notification successfully")
    failure_count: int = Field(..., description="Number of devices that failed to receive the notification")
    total_count: int = Field(..., description="Total number of devices targeted")
    message: str = Field(..., description="Response message")
    failed_tokens: Optional[List[str]] = Field(None, description="List of FCM tokens that failed")

    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "success_count": 2,
                "failure_count": 1,
                "total_count": 3,
                "message": "Notification sent to 2 out of 3 devices successfully",
                "failed_tokens": ["eKcL9xZzUT4:APA91bM..."]
            }
        }

