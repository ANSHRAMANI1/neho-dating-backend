from fastapi import APIRouter, Depends, HTTPException, status, Request
from app.core.database import get_database
from app.services.auth_service import AuthService
from app.services.firebase_auth_service import FirebaseAuthService
from app.schemas.auth import (
    FirebaseAuthRequest,
    RefreshTokenRequest,
    AuthResponse,
    TokenResponse
)


router = APIRouter()


@router.post("/firebase", response_model=AuthResponse, status_code=status.HTTP_200_OK)
async def firebase_auth(auth_request: FirebaseAuthRequest, request: Request):
    """
    Authenticate with Firebase Authentication (Google Sign-In, Apple Sign-In, etc.)

    This is the **recommended** authentication method that uses Firebase Authentication.
    It supports:
    - Google Sign-In
    - Apple Sign-In
    - Email/Password (if enabled in Firebase)
    - Phone Authentication (if enabled in Firebase)

    **How it works:**
    1. Client authenticates with Firebase Authentication (using Firebase SDK)
    2. Client receives Firebase ID token
    3. Client sends ID token to this endpoint
    4. Backend verifies token with Firebase Admin SDK
    5. Backend creates/updates user in MongoDB
    6. Backend returns JWT tokens for API access

    **Request Body:**
    - **id_token**: Firebase ID token from Firebase Authentication
    - **device_info**: Optional device information (device_id, device_type, device_name)

    **Device Management:**
    If device_info is provided, the device will be registered/updated in the user's device list.

    **Example Request:**
    ```json
    {
        "id_token": "eyJhbGciOiJSUzI1NiIsImtpZCI6IjFlOWdkazcifQ...",
        "device_info": {
            "device_id": "550e8400-e29b-41d4-a716-446655440000",
            "device_type": "ios",
            "device_name": "iPhone 14 Pro",
            "device_location": "New York, USA",
            "fcm_token": "fGcI7vXxQR2:APA91bH..."
        }
    }
    ```

    **Example Response:**
    ```json
    {
        "access_token": "eyJhbGciOiJIUzI1NiIs...",
        "refresh_token": "eyJhbGciOiJIUzI1NiIs...",
        "token_type": "bearer",
        "user": {
            "_id": "507f1f77bcf86cd799439011",
            "email": "user@example.com",
            "full_name": "John Doe",
            "profile_picture": "https://...",
            "auth_provider": "google",
            "is_verified": true,
            "is_active": true
        }
    }
    ```
    """
    db = get_database()
    auth_service = AuthService(db)
    firebase_service = FirebaseAuthService(auth_service)

    # Extract device info if provided
    device_id = None
    device_type = None
    device_name = None
    device_location = None
    fcm_token = None

    if auth_request.device_info:
        device_id = auth_request.device_info.device_id
        device_type = auth_request.device_info.device_type
        device_name = auth_request.device_info.device_name
        device_location = auth_request.device_info.device_location
        fcm_token = auth_request.device_info.fcm_token

    # Get client IP and user agent
    ip_address = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent")

    result = await firebase_service.authenticate_with_firebase(
        auth_request.id_token,
        device_id,
        device_type,
        device_name,
        ip_address,
        user_agent,
        device_location,
        fcm_token
    )

    if not result:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Firebase authentication failed. Invalid or expired ID token."
        )

    return result


@router.post("/refresh", response_model=TokenResponse, status_code=status.HTTP_200_OK)
async def refresh_token(request: RefreshTokenRequest):
    """
    Refresh access token using refresh token
    
    - **refresh_token**: Valid refresh token
    """
    db = get_database()
    auth_service = AuthService(db)
    
    result = await auth_service.refresh_access_token(request.refresh_token)
    
    if not result:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token"
        )
    
    return result


@router.get("/google/url")
async def get_google_auth_url():
    """
    Get Google OAuth authorization URL
    
    Returns the URL to redirect users to for Google authentication
    """
    from app.core.config import settings
    
    base_url = "https://accounts.google.com/o/oauth2/v2/auth"
    params = {
        "client_id": settings.GOOGLE_CLIENT_ID,
        "redirect_uri": settings.GOOGLE_REDIRECT_URI,
        "response_type": "code",
        "scope": "openid email profile",
        "access_type": "offline",
        "prompt": "consent"
    }
    
    query_string = "&".join([f"{k}={v}" for k, v in params.items()])
    auth_url = f"{base_url}?{query_string}"
    
    return {"url": auth_url}


@router.get("/apple/url")
async def get_apple_auth_url():
    """
    Get Apple OAuth authorization URL
    
    Returns the URL to redirect users to for Apple authentication
    """
    from app.core.config import settings
    
    base_url = "https://appleid.apple.com/auth/authorize"
    params = {
        "client_id": settings.APPLE_CLIENT_ID,
        "redirect_uri": settings.APPLE_REDIRECT_URI,
        "response_type": "code",
        "response_mode": "form_post",
        "scope": "name email"
    }
    
    query_string = "&".join([f"{k}={v}" for k, v in params.items()])
    auth_url = f"{base_url}?{query_string}"
    
    return {"url": auth_url}

