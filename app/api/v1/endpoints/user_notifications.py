from fastapi import APIRouter, Depends, HTTPException, status
from typing import Dict, Any, Optional
from pydantic import BaseModel, Field
from app.api.dependencies import get_current_active_user
from app.core.database import get_database
from bson import ObjectId


router = APIRouter()


class UpdateNotificationRequest(BaseModel):
    """Request model for updating notification settings"""
    notification_id: str = Field(..., description="Notification ID to update")
    is_push_notification: Optional[bool] = Field(None, description="Enable/disable push notifications")
    is_in_app_notification: Optional[bool] = Field(None, description="Enable/disable in-app notifications")
    
    class Config:
        json_schema_extra = {
            "example": {
                "notification_id": "507f1f77bcf86cd799439011",
                "is_push_notification": False,
                "is_in_app_notification": True
            }
        }


class NotificationSettingResponse(BaseModel):
    """Response model for notification setting"""
    notification_id: str
    name: str
    title: str
    subtitle: str
    settings: Dict[str, bool]


class NotificationSettingsListResponse(BaseModel):
    """Response model for list of notification settings"""
    notification_settings: list[NotificationSettingResponse]


class UpdateNotificationResponse(BaseModel):
    """Response model for update notification"""
    status_code: int
    message: str
    notification: NotificationSettingResponse


@router.get(
    "/settings",
    response_model=NotificationSettingsListResponse,
    summary="Get User Notification Settings",
    description="Get all notification settings for the current user"
)
async def get_user_notification_settings(
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Get all notification settings for the current user.

    **Returns:**
    - List of all notification settings with their current values
    - Each notification has push_notifications and in_app_notifications settings

    **Example Response:**
    ```json
    {
        "notification_settings": [
            {
                "notification_id": "507f1f77bcf86cd799439011",
                "name": "new_messages",
                "title": "New Message 💬",
                "subtitle": "You have a new message",
                "settings": {
                    "push_notifications": true,
                    "in_app_notifications": false
                }
            }
        ]
    }
    ```
    """
    db = get_database()
    user_id = str(current_user["_id"])

    # Fetch user from database to get latest notification settings
    user = await db.users.find_one(
        {"_id": ObjectId(user_id)},
        {"notification_settings": 1}
    )

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )

    notification_settings = user.get("notification_settings", [])

    return NotificationSettingsListResponse(
        notification_settings=[
            NotificationSettingResponse(
                notification_id=notif["notification_id"],
                name=notif["name"],
                title=notif.get("title", "Notification"),
                subtitle=notif.get("subtitle", "You have a new notification"),
                settings=notif["settings"]
            )
            for notif in notification_settings
        ]
    )


@router.put(
    "/settings/update",
    response_model=UpdateNotificationResponse,
    summary="Update Notification Setting",
    description="Update push or in-app notification settings for a specific notification"
)
async def update_notification_setting(
    request: UpdateNotificationRequest,
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Update notification settings for a specific notification.
    
    **Request Body:**
    - `notification_id`: ID of the notification to update (required)
    - `is_push_notification`: Enable/disable push notifications (optional)
    - `is_in_app_notification`: Enable/disable in-app notifications (optional)
    
    **Notes:**
    - Only provided fields will be updated
    - If both fields are omitted, no changes will be made
    
    **Example:**
    ```json
    {
        "notification_id": "507f1f77bcf86cd799439011",
        "is_push_notification": false,
        "is_in_app_notification": true
    }
    ```
    """
    db = get_database()
    user_id = str(current_user["_id"])
    
    # Get current notification settings
    notification_settings = current_user.get("notification_settings", [])
    
    # Find the notification to update
    notification_found = False
    updated_notification = None
    
    for notif in notification_settings:
        if notif["notification_id"] == request.notification_id:
            notification_found = True
            
            # Update only provided fields
            if request.is_push_notification is not None:
                notif["settings"]["push_notifications"] = request.is_push_notification
            
            if request.is_in_app_notification is not None:
                notif["settings"]["in_app_notifications"] = request.is_in_app_notification
            
            updated_notification = notif
            break
    
    if not notification_found:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Notification with ID {request.notification_id} not found"
        )
    
    # Update user in database
    result = await db.users.update_one(
        {"_id": ObjectId(user_id)},
        {"$set": {"notification_settings": notification_settings}}
    )
    
    if result.modified_count == 0 and result.matched_count == 0:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update notification settings"
        )
    
    return UpdateNotificationResponse(
        status_code=200,
        message="Notification settings updated successfully",
        notification=NotificationSettingResponse(
            notification_id=updated_notification["notification_id"],
            name=updated_notification["name"],
            title=updated_notification.get("title", "Notification"),
            subtitle=updated_notification.get("subtitle", "You have a new notification"),
            settings=updated_notification["settings"]
        )
    )

