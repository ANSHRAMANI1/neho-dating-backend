"""
Real-time notification service for push and in-app notifications

This service:
1. Checks user's notification preferences
2. Sends push notifications if enabled
3. Creates in-app notifications if enabled
4. Handles all notification types from the notification settings
"""

from motor.motor_asyncio import AsyncIOMotorDatabase
from typing import Optional, Dict, Any, List
from datetime import datetime
from bson import ObjectId
import logging

from app.services.push_notification_service import PushNotificationService
from app.models.notification import InAppNotification

logger = logging.getLogger(__name__)


class RealtimeNotificationService:
    """Service for sending real-time push and in-app notifications"""

    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db
        self.users_collection = db.users
        self.notifications_collection = db.notifications
        self.push_service = PushNotificationService()

    async def get_user_fcm_tokens(self, user_id: str) -> List[Dict[str, str]]:
        """
        Get all FCM tokens for a user's devices

        Args:
            user_id: User ID to get FCM tokens for

        Returns:
            List of dicts with device_id and fcm_token
        """
        try:
            user = await self.users_collection.find_one(
                {"_id": ObjectId(user_id)},
                {"devices": 1}
            )

            if not user:
                return []

            devices = user.get("devices", [])
            fcm_tokens = []

            for device in devices:
                fcm_token = device.get("fcm_token")
                if fcm_token:
                    fcm_tokens.append({
                        "device_id": device.get("device_id"),
                        "fcm_token": fcm_token
                    })

            return fcm_tokens
        except Exception as e:
            logger.error(f"Error getting FCM tokens for user {user_id}: {e}")
            return []
    
    async def get_notification_settings(self, user_id: str, notification_type: str) -> Optional[Dict[str, Any]]:
        """
        Get notification settings for a specific notification type
        
        Args:
            user_id: User ID
            notification_type: Type of notification (e.g., 'new_admires', 'new_matches')
            
        Returns:
            Notification settings dict or None if not found
        """
        user = await self.users_collection.find_one(
            {"_id": ObjectId(user_id)},
            {"notification_settings": 1}
        )
        
        if not user:
            return None
        
        notification_settings = user.get("notification_settings", [])
        
        # Find the specific notification type
        for notif in notification_settings:
            if notif.get("name") == notification_type:
                return notif
        
        return None
    
    async def send_notification(
        self,
        user_id: str,
        notification_type: str,
        body: str,
        sender_user_id: Optional[str] = None,
        redirection_type: Optional[str] = None,
        redirection_id: Optional[str] = None,
        data: Optional[Dict[str, Any]] = None,
        custom_title: Optional[str] = None,
        custom_subtitle: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Send real-time notification (push and/or in-app) based on user preferences
        
        Args:
            user_id: User ID to send notification to
            notification_type: Type of notification (must match notification_settings name)
            body: Notification body/message
            sender_user_id: User ID who triggered the notification (optional)
            redirection_type: Type of redirection (optional)
            redirection_id: ID for redirection (optional)
            data: Additional custom data (optional)
            custom_title: Override default title (optional)
            custom_subtitle: Override default subtitle (optional)
            
        Returns:
            Dict with push_sent, in_app_created, and details
        """
        result = {
            "push_sent": False,
            "in_app_created": False,
            "push_details": None,
            "in_app_details": None,
            "error": None
        }
        
        try:
            # Get notification settings for this type
            notif_settings = await self.get_notification_settings(user_id, notification_type)
            
            if not notif_settings:
                result["error"] = f"Notification type '{notification_type}' not found in user settings"
                logger.warning(f"Notification type '{notification_type}' not found for user {user_id}")
                return result
            
            # Get title and subtitle from settings (or use custom)
            title = custom_title or notif_settings.get("title", "Notification")
            subtitle = custom_subtitle or notif_settings.get("subtitle", "You have a new notification")
            settings = notif_settings.get("settings", {})
            
            # Check if push notifications are enabled
            if settings.get("push_notifications", False):
                # Get user's FCM tokens
                fcm_tokens = await self.get_user_fcm_tokens(user_id)

                if fcm_tokens:
                    # Prepare data payload
                    data_payload = data or {}
                    if redirection_type:
                        data_payload["redirection_type"] = redirection_type
                    if redirection_id:
                        data_payload["redirection_id"] = redirection_id

                    # Extract FCM tokens from token_info list
                    token_list = [token_info["fcm_token"] for token_info in fcm_tokens]

                    # Send notification to all devices asynchronously using multicast
                    push_result = await self.push_service.send_multicast_notification(
                        fcm_tokens=token_list,
                        title=title,
                        body=body,
                        image=None,  # Can be added if needed
                        data=data_payload
                    )

                    result["push_sent"] = push_result.get("success_count", 0) > 0
                    result["push_details"] = {
                        "success_count": push_result.get("success_count", 0),
                        "failure_count": push_result.get("failure_count", 0),
                        "total_devices": push_result.get("total_count", len(fcm_tokens)),
                        "failed_tokens": push_result.get("failed_tokens")
                    }
                    logger.info(f"Push notification sent to user {user_id}: {notification_type} ({push_result.get('success_count', 0)}/{len(fcm_tokens)} devices)")
                else:
                    logger.info(f"No FCM tokens found for user {user_id}")
            else:
                logger.info(f"Push notifications disabled for user {user_id}: {notification_type}")
            
            # Check if in-app notifications are enabled
            if settings.get("in_app_notifications", False):
                in_app_notif = InAppNotification(
                    user_id=user_id,
                    notification_type=notification_type,
                    title=title,
                    subtitle=subtitle,
                    body=body,
                    sender_user_id=sender_user_id,
                    redirection_type=redirection_type,
                    redirection_id=redirection_id,
                    data=data
                )
                
                # Insert into notifications collection
                notif_dict = in_app_notif.model_dump(by_alias=True)
                insert_result = await self.notifications_collection.insert_one(notif_dict)
                
                result["in_app_created"] = insert_result.inserted_id is not None
                result["in_app_details"] = {
                    "notification_sent_id": notif_dict["notification_sent_id"],
                    "created_at": notif_dict["created_at"]
                }
                logger.info(f"In-app notification created for user {user_id}: {notification_type}")
            else:
                logger.info(f"In-app notifications disabled for user {user_id}: {notification_type}")

            return result

        except Exception as e:
            result["error"] = str(e)
            logger.error(f"Error sending notification to user {user_id}: {str(e)}")
            return result

    # ==================== Specific Notification Triggers ====================

    async def send_new_admires_notification(
        self,
        user_id: str,
        admirer_user_id: str,
        admirer_name: str
    ) -> Dict[str, Any]:
        """
        Send notification when someone likes the user's profile

        Format:
        - Title: "New Like Received"
        - Subtitle: "{{Username}} just liked your profile. Tap to see them."

        Args:
            user_id: User who received the like
            admirer_user_id: User who sent the like
            admirer_name: Name of the admirer
        """
        title = "New Like Received"
        subtitle = f"{admirer_name} just liked your profile. Tap to see them."

        return await self.send_notification(
            user_id=user_id,
            notification_type="new_admires",
            body=subtitle,
            sender_user_id=admirer_user_id,
            redirection_type="profile",
            redirection_id=admirer_user_id,
            custom_title=title,
            custom_subtitle=subtitle
        )

    async def send_new_matches_notification(
        self,
        user_id: str,
        match_user_id: str,
        match_name: str,
        cosmic_score: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Send notification when user gets a new match (mutual like)

        Format:
        - Title: "It's a Match!"
        - Subtitle: "You and {{Username}} liked each other. Tap to chat."

        Args:
            user_id: User who got the match
            match_user_id: Matched user ID
            match_name: Name of the matched user
            cosmic_score: Cosmic compatibility score (optional)
        """
        title = "It's a Match!"
        subtitle = f"You and {match_name} liked each other. Tap to chat."
        data = {"cosmic_score": cosmic_score} if cosmic_score else None

        return await self.send_notification(
            user_id=user_id,
            notification_type="new_matches",
            body=subtitle,
            sender_user_id=match_user_id,
            redirection_type="chat",
            redirection_id=match_user_id,
            custom_title=title,
            custom_subtitle=subtitle,
            data=data
        )

    async def send_new_message_notification(
        self,
        user_id: str,
        sender_user_id: str,
        sender_name: str,
        message_preview: str,
        chat_id: str
    ) -> Dict[str, Any]:
        """
        Send notification when user receives a new message

        Args:
            user_id: User who receives the message
            sender_user_id: User who sent the message
            sender_name: Name of the sender
            message_preview: Preview of the message
            chat_id: Chat ID for redirection
        """
        return await self.send_notification(
            user_id=user_id,
            notification_type="new_messages",
            body=f"{sender_name}: {message_preview}",
            sender_user_id=sender_user_id,
            redirection_type="chat",
            redirection_id=chat_id
        )

    async def send_expiring_matches_notification(
        self,
        user_id: str,
        match_user_id: str,
        match_name: str,
        hours_remaining: int
    ) -> Dict[str, Any]:
        """
        Send notification when a match is about to expire

        Args:
            user_id: User ID
            match_user_id: Matched user ID
            match_name: Name of the matched user
            hours_remaining: Hours until match expires
        """
        return await self.send_notification(
            user_id=user_id,
            notification_type="expiring_matches",
            body=f"Your match with {match_name} expires in {hours_remaining} hours",
            sender_user_id=match_user_id,
            redirection_type="match",
            redirection_id=match_user_id,
            data={"hours_remaining": hours_remaining}
        )

    async def send_profile_tips_notification(
        self,
        user_id: str,
        tip_message: str
    ) -> Dict[str, Any]:
        """Send profile improvement tips"""
        return await self.send_notification(
            user_id=user_id,
            notification_type="profile_tips",
            body=tip_message,
            redirection_type="profile",
            redirection_id=user_id
        )

    async def send_daily_reward_notification(
        self,
        user_id: str,
        reward_type: str,
        reward_amount: int
    ) -> Dict[str, Any]:
        """Send daily reward reminder"""
        return await self.send_notification(
            user_id=user_id,
            notification_type="daily_reward_reminders",
            body=f"Your daily {reward_type} is ready to claim!",
            redirection_type="rewards",
            data={"reward_type": reward_type, "amount": reward_amount}
        )

    async def send_bonus_reward_notification(
        self,
        user_id: str,
        reward_type: str,
        reward_amount: int
    ) -> Dict[str, Any]:
        """Send bonus reward notification"""
        return await self.send_notification(
            user_id=user_id,
            notification_type="bonus_reward_drops",
            body=f"You've earned {reward_amount} {reward_type}!",
            redirection_type="rewards",
            data={"reward_type": reward_type, "amount": reward_amount}
        )

    async def send_milestone_reward_notification(
        self,
        user_id: str,
        milestone_name: str,
        reward_description: str
    ) -> Dict[str, Any]:
        """Send milestone achievement notification"""
        return await self.send_notification(
            user_id=user_id,
            notification_type="milestone_rewards",
            body=f"{milestone_name}: {reward_description}",
            redirection_type="rewards",
            data={"milestone": milestone_name}
        )

    async def send_free_boost_notification(
        self,
        user_id: str,
        boost_type: str
    ) -> Dict[str, Any]:
        """Send free boost/gift notification"""
        return await self.send_notification(
            user_id=user_id,
            notification_type="free_boosts_or_gifts",
            body=f"You have a free {boost_type} available!",
            redirection_type="boosts"
        )

    async def send_purchase_confirmation_notification(
        self,
        user_id: str,
        item_name: str,
        amount: float
    ) -> Dict[str, Any]:
        """Send purchase confirmation"""
        return await self.send_notification(
            user_id=user_id,
            notification_type="purchase_confirmations",
            body=f"Purchase confirmed: {item_name} - ${amount}",
            redirection_type="purchases",
            data={"item": item_name, "amount": amount}
        )

    async def send_subscription_activation_notification(
        self,
        user_id: str,
        plan_name: str
    ) -> Dict[str, Any]:
        """Send subscription activation notification"""
        return await self.send_notification(
            user_id=user_id,
            notification_type="subscription_activation",
            body=f"Your {plan_name} subscription is now active!",
            redirection_type="subscription",
            data={"plan": plan_name}
        )

    async def send_subscription_renewal_reminder_notification(
        self,
        user_id: str,
        plan_name: str,
        days_until_renewal: int
    ) -> Dict[str, Any]:
        """Send subscription renewal reminder"""
        return await self.send_notification(
            user_id=user_id,
            notification_type="subscription_renewal_reminders",
            body=f"Your {plan_name} subscription renews in {days_until_renewal} days",
            redirection_type="subscription",
            data={"plan": plan_name, "days_remaining": days_until_renewal}
        )

    async def send_renewal_status_notification(
        self,
        user_id: str,
        success: bool,
        plan_name: str
    ) -> Dict[str, Any]:
        """Send renewal success/failure notification"""
        if success:
            body = f"Your {plan_name} subscription has been renewed successfully"
        else:
            body = f"Failed to renew your {plan_name} subscription. Please update payment method"

        return await self.send_notification(
            user_id=user_id,
            notification_type="renewal_success_failed_renewal",
            body=body,
            redirection_type="subscription",
            data={"success": success, "plan": plan_name}
        )

    async def send_payment_issue_notification(
        self,
        user_id: str,
        issue_description: str
    ) -> Dict[str, Any]:
        """Send payment method issue notification"""
        return await self.send_notification(
            user_id=user_id,
            notification_type="payment_method_issues",
            body=issue_description,
            redirection_type="payment"
        )

    async def send_invoice_notification(
        self,
        user_id: str,
        invoice_id: str,
        amount: float
    ) -> Dict[str, Any]:
        """Send invoice/receipt notification"""
        return await self.send_notification(
            user_id=user_id,
            notification_type="invoice_or_receipt_emails",
            body=f"Your receipt for ${amount} is ready",
            redirection_type="invoice",
            redirection_id=invoice_id,
            data={"invoice_id": invoice_id, "amount": amount}
        )

    async def send_offer_alert_notification(
        self,
        user_id: str,
        offer_title: str,
        discount_percentage: Optional[int] = None
    ) -> Dict[str, Any]:
        """Send special offer notification"""
        body = offer_title
        if discount_percentage:
            body = f"{offer_title} - {discount_percentage}% off!"

        return await self.send_notification(
            user_id=user_id,
            notification_type="offer_alerts",
            body=body,
            redirection_type="offers",
            data={"discount": discount_percentage}
        )

    async def send_refund_confirmation_notification(
        self,
        user_id: str,
        amount: float,
        refund_id: str
    ) -> Dict[str, Any]:
        """Send refund confirmation"""
        return await self.send_notification(
            user_id=user_id,
            notification_type="refund_confirmations",
            body=f"Refund of ${amount} has been processed",
            redirection_type="refund",
            redirection_id=refund_id,
            data={"amount": amount, "refund_id": refund_id}
        )

    async def send_price_change_notification(
        self,
        user_id: str,
        plan_name: str,
        old_price: float,
        new_price: float
    ) -> Dict[str, Any]:
        """Send price change notification"""
        return await self.send_notification(
            user_id=user_id,
            notification_type="price_change_notices",
            body=f"{plan_name} price changing from ${old_price} to ${new_price}",
            redirection_type="subscription",
            data={"plan": plan_name, "old_price": old_price, "new_price": new_price}
        )

    async def send_app_update_notification(
        self,
        user_id: str,
        version: str,
        features: str
    ) -> Dict[str, Any]:
        """Send app update notification"""
        return await self.send_notification(
            user_id=user_id,
            notification_type="app_updates",
            body=f"Version {version} is available: {features}",
            redirection_type="app_store",
            data={"version": version}
        )

    async def send_feature_announcement_notification(
        self,
        user_id: str,
        feature_name: str,
        description: str
    ) -> Dict[str, Any]:
        """Send new feature announcement"""
        return await self.send_notification(
            user_id=user_id,
            notification_type="feature_announcements",
            body=f"{feature_name}: {description}",
            redirection_type="features"
        )

    async def send_safety_alert_notification(
        self,
        user_id: str,
        alert_message: str
    ) -> Dict[str, Any]:
        """Send safety alert"""
        return await self.send_notification(
            user_id=user_id,
            notification_type="safety_alerts",
            body=alert_message,
            redirection_type="safety"
        )

    async def send_login_alert_notification(
        self,
        user_id: str,
        device_name: str,
        location: Optional[str] = None
    ) -> Dict[str, Any]:
        """Send login alert"""
        body = f"New login from {device_name}"
        if location:
            body += f" in {location}"

        return await self.send_notification(
            user_id=user_id,
            notification_type="login_alerts",
            body=body,
            redirection_type="security",
            data={"device": device_name, "location": location}
        )

