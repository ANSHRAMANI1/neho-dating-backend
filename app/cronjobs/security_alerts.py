"""
Security Alerts Cronjob

Detects unusual login activity and sends security alerts to users:
- Multiple devices from different locations
- Suspicious login patterns
- Unusual activity detection

Runs daily at 2:00 AM UTC
"""
import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List
from motor.motor_asyncio import AsyncIOMotorDatabase
from bson import ObjectId

from app.core.database import get_database
from app.services.realtime_notification_service import RealtimeNotificationService

logger = logging.getLogger(__name__)


async def detect_unusual_activity():
    """
    Detect unusual login activity and send security alerts
    
    Logic:
    1. Find users with multiple devices (>= 3) from different locations
    2. Find users with recent logins from new locations
    3. Send security alert notifications
    """
    try:
        logger.info("=" * 80)
        logger.info(f"[SECURITY ALERTS CRONJOB] Starting at {datetime.utcnow().isoformat()}")
        logger.info("=" * 80)
        
        db = get_database()
        users_collection = db.users
        
        # Counter for statistics
        alerts_sent = 0
        total_users_checked = 0
        
        # Get all active users with devices
        users = await users_collection.find({
            "is_active": True,
            "block_by_admin": False,
            "devices": {"$exists": True, "$ne": []}
        }).to_list(length=None)
        
        logger.info(f"Found {len(users)} users with devices to check")
        
        for user in users:
            total_users_checked += 1
            user_id = str(user["_id"])
            devices = user.get("devices", [])
            
            # Skip if user has less than 3 devices
            if len(devices) < 3:
                continue
            
            # Check for devices from different locations
            locations = set()
            for device in devices:
                location = device.get("device_location")
                if location:
                    locations.add(location)
            
            # If user has 3+ devices from 2+ different locations, send alert
            if len(devices) >= 3 and len(locations) >= 2:
                # Check notification settings
                notification_settings = user.get("notification_settings", [])
                login_alerts_setting = None
                
                for setting in notification_settings:
                    if setting.get("name") == "login_alerts":
                        login_alerts_setting = setting
                        break
                
                if not login_alerts_setting:
                    logger.debug(f"User {user_id} has no 'login_alerts' notification setting")
                    continue
                
                settings = login_alerts_setting.get("settings", {})
                push_enabled = settings.get("push_notifications", False)
                in_app_enabled = settings.get("in_app_notifications", False)
                
                if not push_enabled and not in_app_enabled:
                    logger.debug(f"User {user_id} has disabled login_alerts notifications")
                    continue
                
                # Send security alert
                try:
                    notification_service = RealtimeNotificationService(db)
                    
                    title = "Security Alert"
                    subtitle = f"We noticed unusual activity on your account. Tap to secure your profile."
                    
                    result = await notification_service.send_notification(
                        user_id=user_id,
                        notification_type="login_alerts",
                        body=subtitle,
                        sender_user_id=None,
                        redirection_type="device_management",
                        redirection_id=user_id,
                        custom_title=title,
                        custom_subtitle=subtitle
                    )
                    
                    if result.get("push_sent") or result.get("in_app_created"):
                        alerts_sent += 1
                        logger.info(f"✅ Security alert sent to user {user_id} ({len(devices)} devices, {len(locations)} locations)")
                    
                except Exception as e:
                    logger.error(f"❌ Error sending security alert to user {user_id}: {str(e)}")
        
        # ========== Summary ==========
        logger.info("\n" + "=" * 80)
        logger.info("[SECURITY ALERTS CRONJOB] Summary:")
        logger.info(f"  Total users checked: {total_users_checked}")
        logger.info(f"  Security alerts sent: {alerts_sent}")
        logger.info(f"  Completed at: {datetime.utcnow().isoformat()}")
        logger.info("=" * 80)
        
    except Exception as e:
        logger.error(f"[SECURITY ALERTS CRONJOB] ❌ Fatal error: {str(e)}")
        import traceback
        traceback.print_exc()


def run_security_alerts_cronjob():
    """
    Synchronous wrapper to run the async cronjob
    This is called by APScheduler
    """
    try:
        # Create new event loop for the cronjob
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(detect_unusual_activity())
        loop.close()
    except Exception as e:
        logger.error(f"[SECURITY ALERTS CRONJOB] Error in synchronous wrapper: {str(e)}")
        import traceback
        traceback.print_exc()

