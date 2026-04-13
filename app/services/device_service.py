from datetime import datetime
from typing import Optional, Dict, Any, List
from motor.motor_asyncio import AsyncIOMotorDatabase
from bson import ObjectId
import logging

logger = logging.getLogger(__name__)


class DeviceService:
    """Service for managing user devices"""
    
    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db
        self.users_collection = db.users
    
    async def add_or_update_device(
        self,
        user_id: str,
        device_id: str,
        device_type: str,
        device_name: str,
        refresh_token: str,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        device_location: Optional[str] = None,
        fcm_token: Optional[str] = None,
        send_new_device_notification: bool = True
    ) -> bool:
        """
        Add a new device or update existing device for a user

        If device_id already exists, updates the refresh_token and last_active
        If device_id is new, adds it to the devices array and sends a notification

        Args:
            user_id: User's ID
            device_id: Unique device identifier
            device_type: Type of device (ios, android, web)
            device_name: Device name/model
            refresh_token: Refresh token for this device
            ip_address: IP address of device
            user_agent: User agent string
            device_location: Device location (city, country) - optional
            fcm_token: Firebase Cloud Messaging token for push notifications - optional
            send_new_device_notification: Whether to send notification for new device login (default: True)

        Returns:
            bool: Success status
        """
        try:
            # Check if device already exists
            user = await self.users_collection.find_one(
                {"_id": ObjectId(user_id), "devices.device_id": device_id}
            )

            current_time = datetime.utcnow()
            is_new_device = user is None

            if user:
                # Update existing device
                update_fields = {
                    "devices.$.refresh_token": refresh_token,
                    "devices.$.last_active": current_time,
                    "devices.$.ip_address": ip_address,
                    "devices.$.user_agent": user_agent
                }

                # Only update device_location if provided
                if device_location is not None:
                    update_fields["devices.$.device_location"] = device_location

                # Only update fcm_token if provided
                if fcm_token is not None:
                    update_fields["devices.$.fcm_token"] = fcm_token

                result = await self.users_collection.update_one(
                    {"_id": ObjectId(user_id), "devices.device_id": device_id},
                    {"$set": update_fields}
                )
                return result.modified_count > 0
            else:
                # Add new device
                device_data = {
                    "device_id": device_id,
                    "device_type": device_type,
                    "device_name": device_name,
                    "refresh_token": refresh_token,
                    "last_active": current_time,
                    "login_at": current_time,
                    "ip_address": ip_address,
                    "user_agent": user_agent
                }

                # Only add device_location if provided
                if device_location is not None:
                    device_data["device_location"] = device_location

                # Only add fcm_token if provided
                if fcm_token is not None:
                    device_data["fcm_token"] = fcm_token

                result = await self.users_collection.update_one(
                    {"_id": ObjectId(user_id)},
                    {"$push": {"devices": device_data}}
                )

                # Send new device login notification
                if result.modified_count > 0 and is_new_device and send_new_device_notification:
                    try:
                        await self._send_new_device_notification(
                            user_id=user_id,
                            device_name=device_name,
                            device_location=device_location,
                            ip_address=ip_address
                        )
                        logger.info(f"🔔 New device login notification sent for user {user_id}")
                    except Exception as notif_error:
                        logger.error(f"Failed to send new device notification: {str(notif_error)}")

                return result.modified_count > 0

        except Exception as e:
            logger.error(f"Error adding/updating device: {str(e)}")
            return False
    
    async def remove_device(self, user_id: str, device_id: str) -> bool:
        """
        Remove a device from user's device list
        
        Args:
            user_id: User's ID
            device_id: Device ID to remove
            
        Returns:
            bool: Success status
        """
        try:
            result = await self.users_collection.update_one(
                {"_id": ObjectId(user_id)},
                {"$pull": {"devices": {"device_id": device_id}}}
            )
            return result.modified_count > 0
        except Exception as e:
            print(f"Error removing device: {str(e)}")
            return False
    
    async def get_user_devices(self, user_id: str) -> List[Dict[str, Any]]:
        """
        Get all devices for a user
        
        Args:
            user_id: User's ID
            
        Returns:
            List[Dict]: List of devices
        """
        try:
            user = await self.users_collection.find_one(
                {"_id": ObjectId(user_id)},
                {"devices": 1}
            )
            
            if user and "devices" in user:
                return user["devices"]
            return []
        except Exception as e:
            print(f"Error getting user devices: {str(e)}")
            return []
    
    async def update_device_activity(self, user_id: str, device_id: str) -> bool:
        """
        Update last_active timestamp for a device
        
        Args:
            user_id: User's ID
            device_id: Device ID
            
        Returns:
            bool: Success status
        """
        try:
            result = await self.users_collection.update_one(
                {"_id": ObjectId(user_id), "devices.device_id": device_id},
                {"$set": {"devices.$.last_active": datetime.utcnow()}}
            )
            return result.modified_count > 0
        except Exception as e:
            print(f"Error updating device activity: {str(e)}")
            return False
    
    async def verify_device_token(
        self,
        user_id: str,
        device_id: str,
        refresh_token: str
    ) -> bool:
        """
        Verify that a device exists with the given refresh token
        
        Args:
            user_id: User's ID
            device_id: Device ID
            refresh_token: Refresh token to verify
            
        Returns:
            bool: True if device exists with matching token
        """
        try:
            user = await self.users_collection.find_one({
                "_id": ObjectId(user_id),
                "devices": {
                    "$elemMatch": {
                        "device_id": device_id,
                        "refresh_token": refresh_token
                    }
                }
            })
            return user is not None
        except Exception as e:
            print(f"Error verifying device token: {str(e)}")
            return False
    
    async def remove_all_devices(self, user_id: str) -> bool:
        """
        Remove all devices for a user (logout from all devices)

        Args:
            user_id: User's ID

        Returns:
            bool: Success status
        """
        try:
            result = await self.users_collection.update_one(
                {"_id": ObjectId(user_id)},
                {"$set": {"devices": []}}
            )
            return result.modified_count > 0
        except Exception as e:
            print(f"Error removing all devices: {str(e)}")
            return False

    async def update_device_location(self, user_id: str, device_id: str, device_location: str) -> bool:
        """
        Update device location for a specific device

        Args:
            user_id: User's ID
            device_id: Device ID to update
            device_location: New device location (city, country)

        Returns:
            bool: Success status
        """
        try:
            # Check if device exists for this user
            user = await self.users_collection.find_one(
                {"_id": ObjectId(user_id), "devices.device_id": device_id}
            )

            if not user:
                return False

            # Update device location
            result = await self.users_collection.update_one(
                {"_id": ObjectId(user_id), "devices.device_id": device_id},
                {"$set": {"devices.$.device_location": device_location}}
            )

            return result.modified_count > 0

        except Exception as e:
            print(f"Error updating device location: {str(e)}")
            return False
    
    async def get_device_by_id(
        self,
        user_id: str,
        device_id: str
    ) -> Optional[Dict[str, Any]]:
        """
        Get a specific device by device_id
        
        Args:
            user_id: User's ID
            device_id: Device ID
            
        Returns:
            Optional[Dict]: Device data if found
        """
        try:
            user = await self.users_collection.find_one(
                {"_id": ObjectId(user_id), "devices.device_id": device_id},
                {"devices.$": 1}
            )
            
            if user and "devices" in user and len(user["devices"]) > 0:
                return user["devices"][0]
            return None
        except Exception as e:
            print(f"Error getting device: {str(e)}")
            return None

    async def _send_new_device_notification(
        self,
        user_id: str,
        device_name: str,
        device_location: Optional[str] = None,
        ip_address: Optional[str] = None
    ):
        """
        Send notification when a new device login is detected

        Args:
            user_id: User's ID
            device_name: Name of the new device
            device_location: Location of the device (optional)
            ip_address: IP address of the device (optional)
        """
        try:
            from app.services.realtime_notification_service import RealtimeNotificationService

            # Get user to check notification settings
            user = await self.users_collection.find_one({"_id": ObjectId(user_id)})

            if not user:
                logger.warning(f"User {user_id} not found for new device notification")
                return

            # Check notification settings for login_alerts
            notification_settings = user.get("notification_settings", [])
            login_alerts_setting = None

            for setting in notification_settings:
                if setting.get("name") == "login_alerts":
                    login_alerts_setting = setting
                    break

            if not login_alerts_setting:
                logger.debug(f"User {user_id} has no 'login_alerts' notification setting")
                return

            settings = login_alerts_setting.get("settings", {})
            push_enabled = settings.get("push_notifications", False)
            in_app_enabled = settings.get("in_app_notifications", False)

            if not push_enabled and not in_app_enabled:
                logger.debug(f"User {user_id} has disabled login_alerts notifications")
                return

            # Prepare notification content
            title = "New Login Detected"

            # Build subtitle with device info
            subtitle_parts = [f"Your account was accessed on {device_name}"]
            if device_location:
                subtitle_parts.append(f"from {device_location}")
            subtitle = " ".join(subtitle_parts) + "."

            # Send notification
            notification_service = RealtimeNotificationService(self.db)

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
                logger.info(f"✅ New device login notification sent to user {user_id}")
            else:
                logger.warning(f"⚠️  New device login notification not sent to user {user_id}")

        except Exception as e:
            logger.error(f"Error sending new device notification: {str(e)}")
            import traceback
            traceback.print_exc()

