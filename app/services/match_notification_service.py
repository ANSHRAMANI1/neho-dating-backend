"""
Match notification service for sending notifications when users like each other or match
"""
from typing import Dict, Any, Optional
from motor.motor_asyncio import AsyncIOMotorDatabase
from bson import ObjectId

from app.services.realtime_notification_service import RealtimeNotificationService


async def send_new_like_notification(
    db: AsyncIOMotorDatabase,
    liked_user_id: str,
    liker_user_id: str
):
    """
    Send notification when someone likes a user's profile
    
    Notification format:
    - Title: "New Like Received"
    - Subtitle: "{{Username}} just liked your profile. Tap to see them."
    
    Args:
        db: Database instance
        liked_user_id: User ID who received the like
        liker_user_id: User ID who sent the like
    """
    try:
        print(f"[NEW LIKE NOTIFICATION] Starting notification for user {liked_user_id}")
        
        # Get liked user's notification settings
        liked_user = await db.users.find_one({"_id": ObjectId(liked_user_id)})
        if not liked_user:
            print(f"[NEW LIKE NOTIFICATION] Liked user not found: {liked_user_id}")
            return
        
        notification_settings = liked_user.get("notification_settings", [])
        
        # Find "new_admires" notification setting
        new_admires_setting = None
        for setting in notification_settings:
            if setting.get("name") == "new_admires":
                new_admires_setting = setting
                break
        
        if not new_admires_setting:
            print(f"[NEW LIKE NOTIFICATION] No 'new_admires' notification setting found for user {liked_user_id}")
            return
        
        settings = new_admires_setting.get("settings", {})
        push_enabled = settings.get("push_notifications", False)
        in_app_enabled = settings.get("in_app_notifications", False)
        
        if not push_enabled and not in_app_enabled:
            print(f"[NEW LIKE NOTIFICATION] Both push and in-app notifications are disabled for user {liked_user_id}")
            return
        
        # Get liker's information
        liker = await db.users.find_one({"_id": ObjectId(liker_user_id)})
        if not liker:
            print(f"[NEW LIKE NOTIFICATION] Liker not found: {liker_user_id}")
            return
        
        liker_username = liker.get("username") or liker.get("name") or liker.get("full_name") or "Someone"
        
        # Prepare notification content
        title = "New Like Received"
        subtitle = f"{liker_username} just liked your profile. Tap to see them."
        
        # Send notification using RealtimeNotificationService
        notification_service = RealtimeNotificationService(db)
        
        result = await notification_service.send_notification(
            user_id=liked_user_id,
            notification_type="new_admires",
            body=subtitle,
            sender_user_id=liker_user_id,
            redirection_type="profile",
            redirection_id=liker_user_id,
            custom_title=title,
            custom_subtitle=subtitle
        )
        
        if result.get("push_sent"):
            print(f"[NEW LIKE NOTIFICATION] ✅ Push notification sent to user {liked_user_id}")
        
        if result.get("in_app_created"):
            print(f"[NEW LIKE NOTIFICATION] ✅ In-app notification created for user {liked_user_id}")
        
        if result.get("error"):
            print(f"[NEW LIKE NOTIFICATION] ⚠️ Error: {result.get('error')}")
        
        print(f"[NEW LIKE NOTIFICATION] ✅ Completed notification for user {liked_user_id}")
        
    except Exception as e:
        print(f"[NEW LIKE NOTIFICATION] ❌ Error sending notification: {str(e)}")
        import traceback
        traceback.print_exc()


async def send_mutual_match_notification(
    db: AsyncIOMotorDatabase,
    user_id: str,
    matched_user_id: str
):
    """
    Send notification when two users match (both liked each other)
    
    Notification format:
    - Title: "It's a Match!"
    - Subtitle: "You and {{Username}} liked each other. Tap to chat."
    
    Args:
        db: Database instance
        user_id: First user ID
        matched_user_id: Second user ID (who they matched with)
    """
    try:
        print(f"[MUTUAL MATCH NOTIFICATION] Starting notification for user {user_id}")
        
        # Get user's notification settings
        user = await db.users.find_one({"_id": ObjectId(user_id)})
        if not user:
            print(f"[MUTUAL MATCH NOTIFICATION] User not found: {user_id}")
            return
        
        notification_settings = user.get("notification_settings", [])
        
        # Find "new_matches" notification setting
        new_matches_setting = None
        for setting in notification_settings:
            if setting.get("name") == "new_matches":
                new_matches_setting = setting
                break
        
        if not new_matches_setting:
            print(f"[MUTUAL MATCH NOTIFICATION] No 'new_matches' notification setting found for user {user_id}")
            return
        
        settings = new_matches_setting.get("settings", {})
        push_enabled = settings.get("push_notifications", False)
        in_app_enabled = settings.get("in_app_notifications", False)
        
        if not push_enabled and not in_app_enabled:
            print(f"[MUTUAL MATCH NOTIFICATION] Both push and in-app notifications are disabled for user {user_id}")
            return

        # Get matched user's information
        matched_user = await db.users.find_one({"_id": ObjectId(matched_user_id)})
        if not matched_user:
            print(f"[MUTUAL MATCH NOTIFICATION] Matched user not found: {matched_user_id}")
            return

        matched_username = matched_user.get("username") or matched_user.get("name") or matched_user.get("full_name") or "Someone"

        # Prepare notification content
        title = "It's a Match!"
        subtitle = f"You and {matched_username} liked each other. Tap to chat."

        # Send notification using RealtimeNotificationService
        notification_service = RealtimeNotificationService(db)

        result = await notification_service.send_notification(
            user_id=user_id,
            notification_type="new_matches",
            body=subtitle,
            sender_user_id=matched_user_id,
            redirection_type="chat",
            redirection_id=matched_user_id,  # Will redirect to chat with this user
            custom_title=title,
            custom_subtitle=subtitle
        )

        if result.get("push_sent"):
            print(f"[MUTUAL MATCH NOTIFICATION] ✅ Push notification sent to user {user_id}")

        if result.get("in_app_created"):
            print(f"[MUTUAL MATCH NOTIFICATION] ✅ In-app notification created for user {user_id}")

        if result.get("error"):
            print(f"[MUTUAL MATCH NOTIFICATION] ⚠️ Error: {result.get('error')}")

        print(f"[MUTUAL MATCH NOTIFICATION] ✅ Completed notification for user {user_id}")

    except Exception as e:
        print(f"[MUTUAL MATCH NOTIFICATION] ❌ Error sending notification: {str(e)}")
        import traceback
        traceback.print_exc()

