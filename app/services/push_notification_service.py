from typing import Dict, Any, Optional, List
from firebase_admin import messaging
import logging
import asyncio

logger = logging.getLogger(__name__)


class PushNotificationService:
    """Service for sending push notifications via Firebase Cloud Messaging (FCM) using Firebase Admin SDK"""

    def __init__(self):
        pass


    async def send_notification(
        self,
        fcm_token: str,
        title: str,
        body: str,
        image: Optional[str] = None,
        data: Optional[Dict[str, str]] = None,
        android_channel_id: Optional[str] = "default",
        android_priority: Optional[str] = "high",
        ios_badge: Optional[int] = None,
        ios_sound: Optional[str] = "default",
        android_sound: Optional[str] = "default"
    ) -> Dict[str, Any]:
        """
        Send notification to a single device (iOS & Android supported)

        Args:
            fcm_token: Firebase Cloud Messaging token
            title: Notification title
            body: Notification body/message
            image: Image URL for notification (optional)
            data: Additional custom data (optional)
            android_channel_id: Android notification channel ID
            android_priority: Android priority (high, normal)
            ios_badge: iOS badge count
            ios_sound: iOS notification sound
            android_sound: Android notification sound

        Returns:
            Dict with success status, message_id, and message
        """
        try:
            # Build Android-specific configuration
            android_config = messaging.AndroidConfig(
                priority=android_priority,
                notification=messaging.AndroidNotification(
                    sound=android_sound,
                    channel_id=android_channel_id,
                    color='#FF0000',  # Notification color (optional)
                    click_action='FLUTTER_NOTIFICATION_CLICK'  # For Flutter apps
                )
            )

            # Build iOS-specific configuration
            apns_config = messaging.APNSConfig(
                headers={
                    'apns-priority': '10',  # High priority
                },
                payload=messaging.APNSPayload(
                    aps=messaging.Aps(
                        alert=messaging.ApsAlert(
                            title=title,
                            body=body,
                        ),
                        badge=ios_badge,
                        sound=ios_sound,
                        content_available=True,  # For background notifications
                        mutable_content=True  # For notification service extensions
                    )
                )
            )

            # Build the message (works for both iOS and Android)
            message = messaging.Message(
                notification=messaging.Notification(
                    title=title,
                    body=body,
                    image=image
                ),
                data=data,
                token=fcm_token,
                android=android_config,
                apns=apns_config
            )

            # Send the message
            response = messaging.send(message)
            return {
                "success": True,
                "message_id": response,
                "message": "Notification sent successfully to iOS/Android device",
                "fcm_token": fcm_token
            }

        except messaging.UnregisteredError:
            logger.error(f"FCM token is invalid or unregistered: {fcm_token}")
            return {
                "success": False,
                "message_id": None,
                "message": "FCM token is invalid or unregistered",
                "fcm_token": fcm_token
            }
        except Exception as e:
            logger.error(f"Error sending notification: {str(e)}")
            return {
                "success": False,
                "message_id": None,
                "message": f"Error sending notification: {str(e)}",
                "fcm_token": fcm_token
            }


    async def _send_single_notification_async(
        self,
        fcm_token: str,
        title: str,
        body: str,
        image: Optional[str] = None,
        data: Optional[Dict[str, str]] = None,
        android_config: Optional[messaging.AndroidConfig] = None,
        apns_config: Optional[messaging.APNSConfig] = None
    ) -> Dict[str, Any]:
        """
        Internal method to send a single notification (used for parallel sending)

        Returns:
            Dict with success status, fcm_token, and error message if failed
        """
        try:
            # Build the message
            message = messaging.Message(
                notification=messaging.Notification(
                    title=title,
                    body=body,
                    image=image
                ),
                data=data,
                token=fcm_token,
                android=android_config,
                apns=apns_config
            )

            # Send the message (this is synchronous but we'll run it in executor)
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(None, messaging.send, message)

            return {
                "success": True,
                "fcm_token": fcm_token,
                "message_id": response
            }

        except messaging.UnregisteredError:
            logger.error(f"FCM token is invalid or unregistered: {fcm_token}")
            return {
                "success": False,
                "fcm_token": fcm_token,
                "error": "FCM token is invalid or unregistered"
            }
        except Exception as e:
            logger.error(f"Error sending notification to {fcm_token}: {str(e)}")
            return {
                "success": False,
                "fcm_token": fcm_token,
                "error": str(e)
            }

    async def _send_agore_single_notification_async(
        self,
        fcm_token: str,
        data: Optional[Dict[str, str]] = None,
        android_config: Optional[messaging.AndroidConfig] = None,
        apns_config: Optional[messaging.APNSConfig] = None
    ) -> Dict[str, Any]:
        """
        Internal method to send a single notification (used for parallel sending)

        Returns:
            Dict with success status, fcm_token, and error message if failed
        """
        try:
            # Build the message
            message = messaging.Message(
                data=data,
                token=fcm_token,
                android=android_config,
                apns=apns_config
            )

            # Send the message (this is synchronous but we'll run it in executor)
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(None, messaging.send, message)

            return {
                "success": True,
                "fcm_token": fcm_token,
                "message_id": response
            }

        except messaging.UnregisteredError:
            logger.error(f"FCM token is invalid or unregistered: {fcm_token}")
            return {
                "success": False,
                "fcm_token": fcm_token,
                "error": "FCM token is invalid or unregistered"
            }
        except Exception as e:
            logger.error(f"Error sending notification to {fcm_token}: {str(e)}")
            return {
                "success": False,
                "fcm_token": fcm_token,
                "error": str(e)
            }

    async def send_multicast_notification(
        self,
        fcm_tokens: List[str],
        title: str,
        body: str,
        image: Optional[str] = None,
        data: Optional[Dict[str, str]] = None,
        android_channel_id: Optional[str] = "default",
        android_priority: Optional[str] = "high",
        ios_badge: Optional[int] = None,
        ios_sound: Optional[str] = "default",
        android_sound: Optional[str] = "default"
    ) -> Dict[str, Any]:
        """
        Send notification to multiple devices asynchronously (iOS & Android supported)

        Args:
            fcm_tokens: List of Firebase Cloud Messaging tokens
            title: Notification title
            body: Notification body/message
            image: Image URL for notification (optional)
            data: Additional custom data (optional)
            android_channel_id: Android notification channel ID
            android_priority: Android priority (high, normal)
            ios_badge: iOS badge count
            ios_sound: iOS notification sound
            android_sound: Android notification sound

        Returns:
            Dict with success status, success_count, failure_count, total_count, and failed_tokens
        """
        try:
            # Build Android-specific configuration
            android_config = messaging.AndroidConfig(
                priority=android_priority,
                notification=messaging.AndroidNotification(
                    sound=android_sound,
                    channel_id=android_channel_id,
                    color='#FF0000',
                    click_action='FLUTTER_NOTIFICATION_CLICK'
                )
            )

            # Build iOS-specific configuration
            apns_config = messaging.APNSConfig(
                headers={
                    'apns-priority': '10',
                },
                payload=messaging.APNSPayload(
                    aps=messaging.Aps(
                        alert=messaging.ApsAlert(
                            title=title,
                            body=body,
                        ),
                        badge=ios_badge,
                        sound=ios_sound,
                        content_available=True,
                        mutable_content=True
                    )
                )
            )

            # Send notifications to all tokens in parallel using asyncio.gather
            tasks = [
                self._send_single_notification_async(
                    fcm_token=token,
                    title=title,
                    body=body,
                    image=image,
                    data=data,
                    android_config=android_config,
                    apns_config=apns_config
                )
                for token in fcm_tokens
            ]

            # Execute all tasks in parallel
            results = await asyncio.gather(*tasks, return_exceptions=True)

            # Process results
            success_count = 0
            failure_count = 0
            failed_tokens = []

            for result in results:
                if isinstance(result, Exception):
                    failure_count += 1
                    logger.error(f"Exception during notification send: {result}")
                elif result.get("success"):
                    success_count += 1
                else:
                    failure_count += 1
                    failed_tokens.append(result.get("fcm_token"))

            total_count = len(fcm_tokens)
            success = success_count > 0

            logger.info(f"Multicast notification sent: {success_count}/{total_count} successful")

            return {
                "success": success,
                "success_count": success_count,
                "failure_count": failure_count,
                "total_count": total_count,
                "message": f"Notification sent to {success_count} out of {total_count} devices successfully",
                "failed_tokens": failed_tokens if failed_tokens else None
            }

        except Exception as e:
            logger.error(f"Error sending multicast notification: {str(e)}")
            return {
                "success": False,
                "success_count": 0,
                "failure_count": len(fcm_tokens),
                "total_count": len(fcm_tokens),
                "message": f"Error sending multicast notification: {str(e)}",
                "failed_tokens": fcm_tokens
            }


    async def send_agore_multicast_notification(
        self,
        fcm_tokens: List[str],
        data: Optional[Dict[str, str]] = None,
        android_channel_id: Optional[str] = "default",
        android_priority: Optional[str] = "high",
        ios_badge: Optional[int] = None,
        ios_sound: Optional[str] = "default",
        android_sound: Optional[str] = "default"
    ) -> Dict[str, Any]:
        try:
            # Build Android-specific configuration
            android_config = messaging.AndroidConfig(
                priority=android_priority,
                notification=messaging.AndroidNotification(
                    sound=android_sound,
                    channel_id=android_channel_id,
                    color='#FF0000',
                    click_action='FLUTTER_NOTIFICATION_CLICK'
                )
            )

            # Build iOS-specific configuration
            apns_config = messaging.APNSConfig(
                headers={
                    'apns-priority': '10',
                },
                payload=messaging.APNSPayload(
                    aps=messaging.Aps(
                        badge=ios_badge,
                        sound=ios_sound,
                        content_available=True,
                        mutable_content=True
                    )
                )
            )

            # Send notifications to all tokens in parallel using asyncio.gather
            tasks = [
                self._send_agore_single_notification_async(
                    fcm_token=token,
                    data=data,
                    android_config=android_config,
                    apns_config=apns_config
                )
                for token in fcm_tokens
            ]

            # Execute all tasks in parallel
            results = await asyncio.gather(*tasks, return_exceptions=True)

            # Process results
            success_count = 0
            failure_count = 0
            failed_tokens = []

            for result in results:
                if isinstance(result, Exception):
                    failure_count += 1
                    logger.error(f"Exception during notification send: {result}")
                elif result.get("success"):
                    success_count += 1
                else:
                    failure_count += 1
                    failed_tokens.append(result.get("fcm_token"))

            total_count = len(fcm_tokens)
            success = success_count > 0

            logger.info(f"Multicast notification sent: {success_count}/{total_count} successful")

            return {
                "success": success,
                "success_count": success_count,
                "failure_count": failure_count,
                "total_count": total_count,
                "message": f"Notification sent to {success_count} out of {total_count} devices successfully",
                "failed_tokens": failed_tokens if failed_tokens else None
            }

        except Exception as e:
            logger.error(f"Error sending multicast notification: {str(e)}")
            return {
                "success": False,
                "success_count": 0,
                "failure_count": len(fcm_tokens),
                "total_count": len(fcm_tokens),
                "message": f"Error sending multicast notification: {str(e)}",
                "failed_tokens": fcm_tokens
            }
