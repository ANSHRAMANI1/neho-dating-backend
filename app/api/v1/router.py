from fastapi import APIRouter
from app.api.v1.endpoints import auth, users, registration, profile, files, interests, values, kundli, qr_code, chat, websocket, websocket_v2, device, user_notifications, face_verification, push_notifications, in_app_notifications, rewards, app_configuration, admin, logs, calls, reports, ticket_management


api_router = APIRouter()

# Include authentication routes (OAuth)
api_router.include_router(
    auth.router,
    prefix="/auth",
    tags=["Authentication - OAuth"]
)

# Include registration routes (Email/Password)
api_router.include_router(
    registration.router,
    prefix="/auth",
    tags=["Authentication - Email/Password"]
)

# Include profile routes
api_router.include_router(
    profile.router,
    prefix="/profile",
    tags=["Profile"]
)

# Include user routes
api_router.include_router(
    users.router,
    prefix="/users",
    tags=["Users"]
)

# Include file upload routes
api_router.include_router(
    files.router,
    prefix="/files",
    tags=["File Upload"]
)

# Include interests routes
api_router.include_router(
    interests.router,
    prefix="/interests",
    tags=["Interests"]
)

# Include values routes
api_router.include_router(
    values.router,
    prefix="/values",
    tags=["Values"]
)

# Include kundli routes
api_router.include_router(
    kundli.router,
    prefix="/kundli",
    tags=["Kundli Matching"]
)

# Include QR code routes
api_router.include_router(
    qr_code.router,
    prefix="/qr-code",
    tags=["QR Code"]
)

# Include chat routes
api_router.include_router(
    chat.router,
    prefix="/chat",
    tags=["Chat"]
)

# Include WebSocket routes (old single endpoint - deprecated)
api_router.include_router(
    websocket.router,
    prefix="/chat",
    tags=["WebSocket (Legacy)"]
)

# Include WebSocket v2 routes (new two-endpoint architecture)
api_router.include_router(
    websocket_v2.router,
    tags=["WebSocket"]
)

# Include device management routes
api_router.include_router(
    device.router,
    prefix="/devices",
    tags=["Device Management"]
)

# Include user notification settings routes
api_router.include_router(
    user_notifications.router,
    prefix="/user/notifications",
    tags=["User Notifications"]
)

# Include face verification routes
api_router.include_router(
    face_verification.router,
    prefix="/face-verification",
    tags=["Face Verification"]
)

# Include push notification routes
api_router.include_router(
    push_notifications.router,
    prefix="/push-notifications",
    tags=["Push Notifications"]
)

# Include in-app notification routes
api_router.include_router(
    in_app_notifications.router,
    prefix="/notifications",
    tags=["In-App Notifications"]
)

# Include rewards points routes
api_router.include_router(
    rewards.router,
    prefix="/rewards",
    tags=["Rewards Points"]
)

# Include app configuration routes
api_router.include_router(
    app_configuration.router,
    prefix="/app-configuration",
    tags=["App Configuration"]
)

# Include admin routes
api_router.include_router(
    admin.router,
    prefix="/admin",
    tags=["Admin"]
)

# Include logs management routes
api_router.include_router(
    logs.router,
    prefix="/logs",
    tags=["Logs Management"]
)

# Include voice/video call routes
api_router.include_router(
    calls.router,
    prefix="/calls",
    tags=["Voice & Video Calls"]
)

# Include report routes
api_router.include_router(
    reports.router,
    prefix="/reports",
    tags=["Reports"]
)

# Include ticket management routes
api_router.include_router(
    ticket_management.router,
    prefix="/ticket-management",
    tags=["Ticket Management"]
)
