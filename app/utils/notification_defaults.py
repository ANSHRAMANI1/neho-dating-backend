"""
Utility functions for notification settings
"""
from typing import List, Dict
from bson import ObjectId


def get_default_notification_settings() -> List[Dict]:
    """
    Get default notification settings for new users

    Returns:
        List of notification settings with default values
    """
    return [
        {
            "notification_id": str(ObjectId()),
            "name": "new_messages",
            "title": "New Message 💬",
            "subtitle": "You have a new message",
            "settings": {
                "push_notifications": True,
                "in_app_notifications": False
            }
        },
        {
            "notification_id": str(ObjectId()),
            "name": "new_admires",
            "title": "Someone likes you! ❤️",
            "subtitle": "You have a new admirer",
            "settings": {
                "push_notifications": True,
                "in_app_notifications": False
            }
        },
        {
            "notification_id": str(ObjectId()),
            "name": "new_matches",
            "title": "New Match! 💫",
            "subtitle": "You have a cosmic connection",
            "settings": {
                "push_notifications": True,
                "in_app_notifications": False
            }
        },
        {
            "notification_id": str(ObjectId()),
            "name": "expiring_matches",
            "title": "Match Expiring Soon ⏰",
            "subtitle": "Don't miss your chance",
            "settings": {
                "push_notifications": True,
                "in_app_notifications": False
            }
        },
        {
            "notification_id": str(ObjectId()),
            "name": "profile_tips",
            "title": "Profile Tips 💡",
            "subtitle": "Improve your profile",
            "settings": {
                "push_notifications": True,
                "in_app_notifications": False
            }
        },
        {
            "notification_id": str(ObjectId()),
            "name": "daily_reward_reminders",
            "title": "Daily Reward Available 🎁",
            "subtitle": "Claim your daily reward",
            "settings": {
                "push_notifications": True,
                "in_app_notifications": False
            }
        },
        {
            "notification_id": str(ObjectId()),
            "name": "bonus_reward_drops",
            "title": "Bonus Reward! 🎉",
            "subtitle": "You've earned a bonus",
            "settings": {
                "push_notifications": True,
                "in_app_notifications": False
            }
        },
        {
            "notification_id": str(ObjectId()),
            "name": "milestone_rewards",
            "title": "Milestone Achieved! 🏆",
            "subtitle": "Congratulations on your achievement",
            "settings": {
                "push_notifications": True,
                "in_app_notifications": False
            }
        },
        {
            "notification_id": str(ObjectId()),
            "name": "free_boosts_or_gifts",
            "title": "Free Boost Available ⚡",
            "subtitle": "Boost your profile now",
            "settings": {
                "push_notifications": True,
                "in_app_notifications": False
            }
        },
        {
            "notification_id": str(ObjectId()),
            "name": "purchase_confirmations",
            "title": "Purchase Confirmed ✅",
            "subtitle": "Your purchase was successful",
            "settings": {
                "push_notifications": True,
                "in_app_notifications": False
            }
        },
        {
            "notification_id": str(ObjectId()),
            "name": "subscription_activation",
            "title": "Subscription Activated 🌟",
            "subtitle": "Welcome to premium",
            "settings": {
                "push_notifications": True,
                "in_app_notifications": False
            }
        },
        {
            "notification_id": str(ObjectId()),
            "name": "subscription_renewal_reminders",
            "title": "Subscription Renewal 🔔",
            "subtitle": "Your subscription will renew soon",
            "settings": {
                "push_notifications": True,
                "in_app_notifications": False
            }
        },
        {
            "notification_id": str(ObjectId()),
            "name": "renewal_success_failed_renewal",
            "title": "Renewal Status 📋",
            "subtitle": "Subscription renewal update",
            "settings": {
                "push_notifications": True,
                "in_app_notifications": False
            }
        },
        {
            "notification_id": str(ObjectId()),
            "name": "payment_method_issues",
            "title": "Payment Issue ⚠️",
            "subtitle": "Please update your payment method",
            "settings": {
                "push_notifications": True,
                "in_app_notifications": False
            }
        },
        {
            "notification_id": str(ObjectId()),
            "name": "invoice_or_receipt_emails",
            "title": "Receipt Available 🧾",
            "subtitle": "Your receipt is ready",
            "settings": {
                "push_notifications": True,
                "in_app_notifications": False
            }
        },
        {
            "notification_id": str(ObjectId()),
            "name": "offer_alerts",
            "title": "Special Offer! 🎁",
            "subtitle": "Limited time offer available",
            "settings": {
                "push_notifications": True,
                "in_app_notifications": False
            }
        },
        {
            "notification_id": str(ObjectId()),
            "name": "refund_confirmations",
            "title": "Refund Processed 💰",
            "subtitle": "Your refund has been processed",
            "settings": {
                "push_notifications": True,
                "in_app_notifications": False
            }
        },
        {
            "notification_id": str(ObjectId()),
            "name": "price_change_notices",
            "title": "Price Update 💵",
            "subtitle": "Subscription price has changed",
            "settings": {
                "push_notifications": True,
                "in_app_notifications": False
            }
        },
        {
            "notification_id": str(ObjectId()),
            "name": "app_updates",
            "title": "App Update Available 📱",
            "subtitle": "Update to the latest version",
            "settings": {
                "push_notifications": True,
                "in_app_notifications": False
            }
        },
        {
            "notification_id": str(ObjectId()),
            "name": "feature_announcements",
            "title": "New Feature! ✨",
            "subtitle": "Check out what's new",
            "settings": {
                "push_notifications": True,
                "in_app_notifications": False
            }
        },
        {
            "notification_id": str(ObjectId()),
            "name": "safety_alerts",
            "title": "Safety Alert 🛡️",
            "subtitle": "Important safety information",
            "settings": {
                "push_notifications": True,
                "in_app_notifications": False
            }
        },
        {
            "notification_id": str(ObjectId()),
            "name": "login_alerts",
            "title": "New Login Detected 🔐",
            "subtitle": "Someone logged into your account",
            "settings": {
                "push_notifications": True,
                "in_app_notifications": False
            }
        }
    ]

