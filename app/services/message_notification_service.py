"""
Message notification service for sending notifications when new messages are sent
"""
from typing import Dict, Any, Optional
from motor.motor_asyncio import AsyncIOMotorDatabase
from bson import ObjectId

from app.services.realtime_notification_service import RealtimeNotificationService


async def send_message_notification_background(
    db: AsyncIOMotorDatabase,
    conversation_id: str,
    sender_id: str,
    message_text: Optional[str],
    message_type: str
):
    """
    Background task to send notification when a new message is sent
    
    This task:
    1. Gets the conversation to find the recipient user
    2. Checks recipient's notification settings for "new_messages"
    3. If push_notifications or in_app_notifications are enabled, sends notification
    4. Uses sender's name in the notification
    
    Args:
        db: Database instance
        conversation_id: Conversation ID (shared conv_xxx or document _id)
        sender_id: User ID who sent the message
        message_text: Text content of the message
        message_type: Type of message (text, file, etc.)
    """
    try:
        print(f"[MESSAGE NOTIFICATION] Starting notification for conversation {conversation_id}")
        
        # Get conversation to find recipient
        # Try to find by conversation_id field first (shared conv_xxx)
        conversation = await db.conversations.find_one({
            "conversation_id": conversation_id,
            "user_id": {"$ne": sender_id}  # Get the OTHER user's conversation document
        })
        
        # If not found, try by _id (document ID)
        if not conversation:
            try:
                conversation = await db.conversations.find_one({
                    "_id": ObjectId(conversation_id),
                    "user_id": {"$ne": sender_id}
                })
            except:
                pass
        
        if not conversation:
            print(f"[MESSAGE NOTIFICATION] Conversation not found for {conversation_id}")
            return
        
        recipient_user_id = conversation.get("user_id")
        if not recipient_user_id:
            print(f"[MESSAGE NOTIFICATION] Recipient user ID not found")
            return
        
        # Check if conversation is muted
        is_muted = conversation.get("is_muted", False)
        if is_muted:
            print(f"[MESSAGE NOTIFICATION] Conversation is muted for user {recipient_user_id}")
            return
        
        # Get sender's information
        sender = await db.users.find_one({"_id": ObjectId(sender_id)})
        if not sender:
            print(f"[MESSAGE NOTIFICATION] Sender not found: {sender_id}")
            return
        
        sender_name = sender.get("name") or sender.get("full_name") or "Someone"
        
        # Get recipient's notification settings
        recipient = await db.users.find_one({"_id": ObjectId(recipient_user_id)})
        if not recipient:
            print(f"[MESSAGE NOTIFICATION] Recipient not found: {recipient_user_id}")
            return
        
        notification_settings = recipient.get("notification_settings", [])
        
        # Find "new_messages" notification setting
        new_messages_setting = None
        for setting in notification_settings:
            if setting.get("name") == "new_messages":
                new_messages_setting = setting
                break
        
        if not new_messages_setting:
            print(f"[MESSAGE NOTIFICATION] No 'new_messages' notification setting found for user {recipient_user_id}")
            return
        
        settings = new_messages_setting.get("settings", {})
        push_enabled = settings.get("push_notifications", False)
        in_app_enabled = settings.get("in_app_notifications", False)
        
        if not push_enabled and not in_app_enabled:
            print(f"[MESSAGE NOTIFICATION] Both push and in-app notifications are disabled for user {recipient_user_id}")
            return
        
        # Prepare notification content
        title = f"{sender_name} sent you a message!"
        
        # Create message preview
        if message_type == "text" and message_text:
            # Truncate message to 100 characters for preview
            message_preview = message_text[:100] + "..." if len(message_text) > 100 else message_text
            subtitle = f"{sender_name}: {message_preview}"
        elif message_type == "file":
            subtitle = f"{sender_name}: Sent a file"
        elif message_type == "text+file":
            if message_text:
                message_preview = message_text[:80] + "..." if len(message_text) > 80 else message_text
                subtitle = f"{sender_name}: {message_preview} [File attached]"
            else:
                subtitle = f"{sender_name}: Sent a file"
        else:
            subtitle = f"{sender_name}: Sent a message"
        
        # Send notification using RealtimeNotificationService
        notification_service = RealtimeNotificationService(db)
        
        result = await notification_service.send_notification(
            user_id=recipient_user_id,
            notification_type="new_messages",
            body=subtitle,
            sender_user_id=sender_id,
            redirection_type="chat",
            redirection_id=conversation_id,
            custom_title=title,
            custom_subtitle=subtitle
        )
        
        if result.get("push_sent"):
            print(f"[MESSAGE NOTIFICATION] ✅ Push notification sent to user {recipient_user_id}")
        
        if result.get("in_app_created"):
            print(f"[MESSAGE NOTIFICATION] ✅ In-app notification created for user {recipient_user_id}")
        
        if result.get("error"):
            print(f"[MESSAGE NOTIFICATION] ⚠️ Error: {result.get('error')}")
        
        print(f"[MESSAGE NOTIFICATION] ✅ Completed notification for conversation {conversation_id}")
        
    except Exception as e:
        print(f"[MESSAGE NOTIFICATION] ❌ Error sending notification: {str(e)}")
        import traceback
        traceback.print_exc()

