"""
Profile Tips Notification Cronjob

Sends daily notifications to users based on their profile completion and verification status:
- If profile is completed >= 80% but not verified: "Verify Your Profile"
- If profile is completed < 80%: "Complete your profile"

Runs daily at 12:00 PM
"""
import asyncio
import logging
from datetime import datetime
from typing import Dict, Any
from motor.motor_asyncio import AsyncIOMotorDatabase
from bson import ObjectId

from app.core.database import get_database
from app.services.realtime_notification_service import RealtimeNotificationService

logger = logging.getLogger(__name__)


async def send_profile_tips_notifications():
    """
    Send profile tips notifications to users based on their profile status
    
    Logic:
    1. Find users with profile_completed >= 80% AND verified_status != "verified"
       → Send "Verify Your Profile" notification
    
    2. Find users with profile_completed < 80%
       → Send "Complete your profile" notification
    """
    try:
        logger.info("=" * 80)
        logger.info(f"[PROFILE TIPS CRONJOB] Starting at {datetime.utcnow().isoformat()}")
        logger.info("=" * 80)
        
        db = get_database()
        users_collection = db.users
        
        # Counter for statistics
        verify_notifications_sent = 0
        complete_notifications_sent = 0
        total_users_checked = 0
        
        # ========== CASE 1: Profile >= 80% but not verified ==========
        logger.info("\n[CASE 1] Finding users with profile >= 80% but not verified...")
        
        verify_users = await users_collection.find({
            "is_active": True,
            "block_by_admin": False,
            "how_much_profile_completed": {"$gte": 80},
            "verified_status": {"$ne": "verified"}
        }).to_list(length=None)
        
        logger.info(f"Found {len(verify_users)} users needing verification")
        
        for user in verify_users:
            total_users_checked += 1
            user_id = str(user["_id"])
            
            # Check notification settings
            notification_settings = user.get("notification_settings", [])
            profile_tips_setting = None
            
            for setting in notification_settings:
                if setting.get("name") == "profile_tips":
                    profile_tips_setting = setting
                    break
            
            if not profile_tips_setting:
                logger.debug(f"User {user_id} has no 'profile_tips' notification setting")
                continue
            
            settings = profile_tips_setting.get("settings", {})
            push_enabled = settings.get("push_notifications", False)
            in_app_enabled = settings.get("in_app_notifications", False)
            
            if not push_enabled and not in_app_enabled:
                logger.debug(f"User {user_id} has disabled profile_tips notifications")
                continue
            
            # Send "Verify Your Profile" notification
            try:
                notification_service = RealtimeNotificationService(db)
                
                title = "Verify Your Profile"
                subtitle = "Please verify your identity to start matching with others."
                
                result = await notification_service.send_notification(
                    user_id=user_id,
                    notification_type="profile_tips",
                    body=subtitle,
                    sender_user_id=None,
                    redirection_type="profile_verification",
                    redirection_id=user_id,
                    custom_title=title,
                    custom_subtitle=subtitle
                )
                
                if result.get("push_sent") or result.get("in_app_created"):
                    verify_notifications_sent += 1
                    logger.info(f"✅ Sent verification reminder to user {user_id} (profile: {user.get('how_much_profile_completed')}%)")
                
            except Exception as e:
                logger.error(f"❌ Error sending verification notification to user {user_id}: {str(e)}")
        
        # ========== CASE 2: Profile < 80% ==========
        logger.info("\n[CASE 2] Finding users with profile < 80%...")
        
        complete_users = await users_collection.find({
            "is_active": True,
            "block_by_admin": False,
            "how_much_profile_completed": {"$lt": 80}
        }).to_list(length=None)
        
        logger.info(f"Found {len(complete_users)} users needing profile completion")
        
        for user in complete_users:
            total_users_checked += 1
            user_id = str(user["_id"])
            profile_completion = user.get("how_much_profile_completed", 0)
            
            # Check notification settings
            notification_settings = user.get("notification_settings", [])
            profile_tips_setting = None
            
            for setting in notification_settings:
                if setting.get("name") == "profile_tips":
                    profile_tips_setting = setting
                    break
            
            if not profile_tips_setting:
                logger.debug(f"User {user_id} has no 'profile_tips' notification setting")
                continue
            
            settings = profile_tips_setting.get("settings", {})
            push_enabled = settings.get("push_notifications", False)
            in_app_enabled = settings.get("in_app_notifications", False)

            if not push_enabled and not in_app_enabled:
                logger.debug(f"User {user_id} has disabled profile_tips notifications")
                continue

            # Send "Complete your profile" notification
            try:
                notification_service = RealtimeNotificationService(db)

                title = "Complete your profile"
                subtitle = f"You are {{{profile_completion}%}} there! Complete your profile to boost your profile more."

                result = await notification_service.send_notification(
                    user_id=user_id,
                    notification_type="profile_tips",
                    body=subtitle,
                    sender_user_id=None,
                    redirection_type="profile_edit",
                    redirection_id=user_id,
                    custom_title=title,
                    custom_subtitle=subtitle
                )

                if result.get("push_sent") or result.get("in_app_created"):
                    complete_notifications_sent += 1
                    logger.info(f"✅ Sent completion reminder to user {user_id} (profile: {profile_completion}%)")

            except Exception as e:
                logger.error(f"❌ Error sending completion notification to user {user_id}: {str(e)}")

        # ========== Summary ==========
        logger.info("\n" + "=" * 80)
        logger.info("[PROFILE TIPS CRONJOB] Summary:")
        logger.info(f"  Total users checked: {total_users_checked}")
        logger.info(f"  Verification reminders sent: {verify_notifications_sent}")
        logger.info(f"  Completion reminders sent: {complete_notifications_sent}")
        logger.info(f"  Total notifications sent: {verify_notifications_sent + complete_notifications_sent}")
        logger.info(f"  Completed at: {datetime.utcnow().isoformat()}")
        logger.info("=" * 80)

    except Exception as e:
        logger.error(f"[PROFILE TIPS CRONJOB] ❌ Fatal error: {str(e)}")
        import traceback
        traceback.print_exc()


def run_profile_tips_cronjob():
    """
    Synchronous wrapper to run the async cronjob
    This is called by APScheduler
    """
    try:
        # Create new event loop for the cronjob
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(send_profile_tips_notifications())
        loop.close()
    except Exception as e:
        logger.error(f"[PROFILE TIPS CRONJOB] Error in synchronous wrapper: {str(e)}")
        import traceback
        traceback.print_exc()

