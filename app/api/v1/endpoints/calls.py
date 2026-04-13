"""
Voice and Video Call Endpoints

Endpoints for generating Agora RTC tokens for voice and video calls
"""

from fastapi import APIRouter, HTTPException, status, Depends
from typing import Dict, Any
from app.api.dependencies import get_current_active_user
from app.core.database import get_database
from app.services.agora_service import get_agora_service
from app.schemas.agora import (
    GenerateCallTokenRequest,
    GenerateCallTokenResponse,
    CallTokenResponse
)
from bson import ObjectId


router = APIRouter()


@router.post("/generate-token", response_model=GenerateCallTokenResponse, status_code=status.HTTP_200_OK)
async def generate_call_token(
    request: GenerateCallTokenRequest,
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Generate Agora RTC token for voice or video call

    **Use Case:**
    - User wants to initiate a voice or video call with a matched user
    - Generate token before starting the call
    - Token is valid for specified duration (default: 1 hour)

    **Parameters:**
    - `conversation_id`: Conversation ID (used as Agora channel name)
    - `matched_user_id`: ID of the user you're calling
    - `call_type`: Type of call ("video" or "audio")
    - `expiration_time_seconds`: Token validity duration (60-86400 seconds)

    **Response:**
    - `channel_name`: Channel name to join (conversation_id)
    - `token`: RTC token for authentication
    - `uid`: User ID (0 = auto-assigned by Agora)
    - `call_type`: Type of call
    - `expires_at`: Token expiration timestamp
    - `current_user_id`: Your user ID
    - `matched_user_id`: Other user's ID
    - `fcm_tokens`: List of matched user's FCM tokens from all devices

    **How to Use:**
    1. Call this endpoint to get token
    2. Initialize Agora SDK with `app_id`
    3. Join channel with `channel_name` and `token`
    4. Both users must join the same `channel_name` to connect
    5. Use `fcm_tokens` to send call notifications to the matched user's devices

    **Security:**
    - Only matched users can generate tokens for their conversations
    - Tokens expire after specified duration
    - Each user gets their own token

    Requires authentication.
    """
    db = get_database()
    current_user_id = str(current_user["_id"])
    
    # Verify the conversation exists and user is a participant
    conversation = await db.conversations.find_one({
        "conversation_id": request.conversation_id,
        "user_id": current_user_id
    })
    
    if not conversation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found or you are not a participant"
        )
    
    # Verify the matched user is the other participant
    other_user_id = conversation.get("other_user_id")
    if other_user_id != request.matched_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The specified user is not part of this conversation"
        )
    
    # Verify matched user exists
    matched_user = await db.users.find_one({"_id": ObjectId(request.matched_user_id)})
    if not matched_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Matched user not found"
        )

    # Get matched user's FCM tokens from all devices (for sending call notifications)
    matched_user_devices = matched_user.get("devices", [])
    fcm_tokens = []
    for device in matched_user_devices:
        fcm_token = device.get("fcm_token")
        if fcm_token:
            fcm_tokens.append(fcm_token)

    # Generate Agora token
    try:
        agora_service = get_agora_service()

        credentials = agora_service.generate_call_credentials(
            conversation_id=request.conversation_id,
            current_user_id=current_user_id,
            matched_user_id=request.matched_user_id,
            call_type=request.call_type,
            expiration_time_in_seconds=request.expiration_time_seconds
        )

        # Add FCM tokens to credentials
        credentials["fcm_tokens"] = fcm_tokens

        return GenerateCallTokenResponse(
            status_code=200,
            message=f"{request.call_type.capitalize()} call token generated successfully",
            data=CallTokenResponse(**credentials)
        )
        
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Agora configuration error: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate call token: {str(e)}"
        )


@router.get("/agora-status", status_code=status.HTTP_200_OK)
async def get_agora_status(
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Check if Agora is properly configured
    
    Returns the configuration status of Agora RTC service.
    
    **Response:**
    ```json
    {
      "status_code": 200,
      "message": "Agora is configured and ready",
      "configured": true,
      "app_id": "your_app_id"
    }
    ```
    
    Requires authentication.
    """
    try:
        agora_service = get_agora_service()
        is_configured = agora_service.is_configured()
        
        if is_configured:
            return {
                "status_code": 200,
                "message": "Agora is configured and ready",
                "configured": True,
                "app_id": agora_service.app_id
            }
        else:
            return {
                "status_code": 503,
                "message": "Agora is not configured",
                "configured": False,
                "app_id": None
            }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error checking Agora status: {str(e)}"
        )

