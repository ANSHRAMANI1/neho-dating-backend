from fastapi import APIRouter, Depends, HTTPException, status, Body
from typing import Dict, Any
from app.api.dependencies import get_current_active_user
from app.schemas.push_notification import SendAgoreNotificationRequest, SendNotificationRequest, SendNotificationResponse
from app.services.push_notification_service import PushNotificationService


router = APIRouter()


@router.post(
    "/send-notification",
    response_model=SendNotificationResponse,
    summary="Send Notification",
    description="Send notification to multiple devices asynchronously (iOS & Android supported)"
)
async def send_notification(
    request: SendNotificationRequest = Body(...),
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Send notification to multiple devices asynchronously (iOS & Android supported).

    This endpoint sends a push notification via Firebase Cloud Messaging (FCM) using Firebase Admin SDK.
    It accepts a list of FCM tokens and sends notifications to all devices simultaneously.

    **Request Body:**
    - `fcm_tokens`: List of FCM tokens of the target devices (required, min 1 token)
    - `notification`: Notification data object (required)
        - `title`: Notification title (required)
        - `body`: Notification body/message (required)
        - `image`: Image URL for notification (optional)
        - `data`: Additional custom data as key-value pairs (optional)
        - `android_channel_id`: Android notification channel ID (optional, default: "default")
        - `android_priority`: Android priority - "high" or "normal" (optional, default: "high")
        - `ios_badge`: iOS badge count (optional)
        - `ios_sound`: iOS notification sound (optional, default: "default")
        - `android_sound`: Android notification sound (optional, default: "default")

    **Returns:**
    - `success`: Whether at least one notification was sent successfully
    - `success_count`: Number of devices that received the notification successfully
    - `failure_count`: Number of devices that failed to receive the notification
    - `total_count`: Total number of devices targeted
    - `message`: Response message
    - `failed_tokens`: List of FCM tokens that failed (if any)

    **Example Request:**
    ```json
    {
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
    ```

    **Example Response:**
    ```json
    {
        "success": true,
        "success_count": 2,
        "failure_count": 1,
        "total_count": 3,
        "message": "Notification sent to 2 out of 3 devices successfully",
        "failed_tokens": ["eKcL9xZzUT4:APA91bM..."]
    }
    ```

    **Notes:**
    - Requires Firebase Admin SDK to be initialized
    - Supports both iOS (APNS) and Android (FCM) platforms
    - Automatically handles platform-specific configurations
    - Sends notifications to all devices asynchronously for better performance
    - Duplicate tokens are automatically removed
    - Returns detailed success/failure statistics

    Requires authentication.
    """
    # Initialize push notification service
    push_service = PushNotificationService()

    # Send notification to all devices asynchronously
    result = await push_service.send_multicast_notification(
        fcm_tokens=request.fcm_tokens,
        title=request.notification.title,
        body=request.notification.body,
        image=request.notification.image,
        data=request.notification.data,
        android_channel_id=request.notification.android_channel_id,
        android_priority=request.notification.android_priority,
        ios_badge=request.notification.ios_badge,
        ios_sound=request.notification.ios_sound,
        android_sound=request.notification.android_sound
    )

    # Check if at least one notification was sent successfully
    if result["success_count"] == 0:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to send notification to all {result['total_count']} devices"
        )

    return SendNotificationResponse(
        success=result["success"],
        success_count=result["success_count"],
        failure_count=result["failure_count"],
        total_count=result["total_count"],
        message=result["message"],
        failed_tokens=result.get("failed_tokens")
    )


@router.post(
    "/send-agore-notification",
    response_model=SendNotificationResponse,
    summary="Send Agore Notification",
    description="Send Agora notification to multiple devices asynchronously (iOS & Android supported)"
)
async def send_notification(
    request: SendAgoreNotificationRequest = Body(...),
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    # Initialize push notification service
    push_service = PushNotificationService()

    # Send notification to all devices asynchronously
    result = await push_service.send_agore_multicast_notification(
        fcm_tokens=request.to,
        data=request.data
    )

    # Check if at least one notification was sent successfully
    if result["success_count"] == 0:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to send notification to all {result['total_count']} devices"
        )

    return SendNotificationResponse(
        success=result["success"],
        success_count=result["success_count"],
        failure_count=result["failure_count"],
        total_count=result["total_count"],
        message=result["message"],
        failed_tokens=result.get("failed_tokens")
    )

