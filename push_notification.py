from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import firebase_admin
from firebase_admin import credentials, messaging
from typing import Optional, Dict, List

app = FastAPI()


cred = credentials.Certificate("neho-dating-firebase-adminsdk-fbsvc-5c67523047.json")
firebase_admin.initialize_app(cred)


# Request Models
class NotificationData(BaseModel):
    title: Optional[str] = ""
    body: Optional[str] = ""
    image: Optional[str] = None
    data: Optional[Dict[str, str]] = None
    # Platform-specific options
    android_channel_id: Optional[str] = "default"
    android_priority: Optional[str] = "high"  # high, normal
    ios_badge: Optional[int] = None
    ios_sound: Optional[str] = "default"
    android_sound: Optional[str] = "default"


class SingleNotificationRequest(BaseModel):
    fcm_token: str
    notification: NotificationData


class MulticastNotificationRequest(BaseModel):
    fcm_tokens: List[str]
    notification: NotificationData


class TopicNotificationRequest(BaseModel):
    topic: str
    notification: NotificationData


# Endpoints
@app.post("/send-notification")
async def send_notification(request: SingleNotificationRequest):
    """Send notification to a single device (iOS & Android supported)"""
    try:
        # Build Android-specific configuration
        android_config = messaging.AndroidConfig(
            priority=request.notification.android_priority,
            notification=messaging.AndroidNotification(
                sound=request.notification.android_sound,
                channel_id=request.notification.android_channel_id,
                color='#FF0000',  # Notification color (optional)
                click_action='FLUTTER_NOTIFICATION_CLICK'  # For Flutter apps
            )
        )
        
        if request.notification.title and request.notification.body:
            # Build iOS-specific configuration
            apns_config = messaging.APNSConfig(
                headers={
                    'apns-priority': '10',  # High priority
                },
                payload=messaging.APNSPayload(
                    aps=messaging.Aps(
                        alert=messaging.ApsAlert(
                            title=request.notification.title,
                            body=request.notification.body,
                        ),
                        badge=request.notification.ios_badge,
                        sound=request.notification.ios_sound,
                        content_available=True,  # For background notifications
                        mutable_content=True  # For notification service extensions
                    )
                )
            )
        else:
            # Build iOS-specific configuration
            apns_config = messaging.APNSConfig(
                headers={
                    'apns-priority': '10',  # High priority
                },
                payload=messaging.APNSPayload(
                    aps=messaging.Aps(
                        badge=request.notification.ios_badge,
                        sound=request.notification.ios_sound,
                        content_available=True,  # For background notifications
                        mutable_content=True  # For notification service extensions
                    )
                )
            )
        
        if request.notification.title and request.notification.body:
            # Build the message (works for both iOS and Android)
            message = messaging.Message(
                notification=messaging.Notification(
                    title=request.notification.title,
                    body=request.notification.body,
                    image=request.notification.image
                ),
                data=request.notification.data,
                token=request.fcm_token,
                android=android_config,
                apns=apns_config
            )
        else:
            # Build the message (works for both iOS and Android)
            message = messaging.Message(
                data=request.notification.data,
                token=request.fcm_token,
                android=android_config,
                apns=apns_config
            )
        
        # Send the message
        response = messaging.send(message)
        return {
            "success": True,
            "message_id": response,
            "message": "Notification sent successfully to iOS/Android device"
        }
    
    except messaging.UnregisteredError:
        raise HTTPException(status_code=404, detail="FCM token is invalid or unregistered")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error sending notification: {str(e)}")


@app.post("/send-multicast")
async def send_multicast_notification(request: MulticastNotificationRequest):
    """Send notification to multiple devices (iOS & Android)"""
    try:
        # Android config
        android_config = messaging.AndroidConfig(
            priority=request.notification.android_priority,
            notification=messaging.AndroidNotification(
                sound=request.notification.android_sound,
                channel_id=request.notification.android_channel_id
            )
        )
        
        # iOS config
        apns_config = messaging.APNSConfig(
            payload=messaging.APNSPayload(
                aps=messaging.Aps(
                    alert=messaging.ApsAlert(
                        title=request.notification.title,
                        body=request.notification.body,
                    ),
                    badge=request.notification.ios_badge,
                    sound=request.notification.ios_sound
                )
            )
        )
        
        message = messaging.MulticastMessage(
            notification=messaging.Notification(
                title=request.notification.title,
                body=request.notification.body,
                image=request.notification.image
            ),
            data=request.notification.data,
            tokens=request.fcm_tokens,
            android=android_config,
            apns=apns_config
        )
        
        response = messaging.send_multicast(message)
        
        return {
            "success": True,
            "success_count": response.success_count,
            "failure_count": response.failure_count,
            "message": f"Sent to {response.success_count} devices successfully"
        }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error sending notifications: {str(e)}")


@app.post("/send-to-topic")
async def send_to_topic(request: TopicNotificationRequest):
    """Send notification to all devices subscribed to a topic"""
    try:
        message = messaging.Message(
            notification=messaging.Notification(
                title=request.notification.title,
                body=request.notification.body,
                image=request.notification.image
            ),
            data=request.notification.data,
            topic=request.topic
        )
        
        response = messaging.send(message)
        return {
            "success": True,
            "message_id": response,
            "message": f"Notification sent to topic '{request.topic}'"
        }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error sending notification: {str(e)}")


@app.post("/subscribe-to-topic")
async def subscribe_to_topic(fcm_tokens: List[str], topic: str):
    """Subscribe devices to a topic"""
    try:
        response = messaging.subscribe_to_topic(fcm_tokens, topic)
        return {
            "success": True,
            "success_count": response.success_count,
            "failure_count": response.failure_count,
            "message": f"Subscribed {response.success_count} devices to topic '{topic}'"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error subscribing to topic: {str(e)}")


@app.post("/unsubscribe-from-topic")
async def unsubscribe_from_topic(fcm_tokens: List[str], topic: str):
    """Unsubscribe devices from a topic"""
    try:
        response = messaging.unsubscribe_from_topic(fcm_tokens, topic)
        return {
            "success": True,
            "success_count": response.success_count,
            "failure_count": response.failure_count,
            "message": f"Unsubscribed {response.success_count} devices from topic '{topic}'"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error unsubscribing from topic: {str(e)}")


@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "FCM Notification Service"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)