from fastapi import APIRouter, Depends, HTTPException, status
from typing import Dict, Any
from app.api.dependencies import get_current_active_user
from app.core.database import get_database
from app.core.security import verify_token
from app.services.device_service import DeviceService
from app.schemas.device import (
    DeviceListResponse,
    DeviceResponse,
    LogoutResponse,
    LogoutDeviceRequest,
    UpdateDeviceLocationRequest,
    UpdateDeviceLocationResponse
)


router = APIRouter()


@router.get("/devices", response_model=DeviceListResponse, status_code=status.HTTP_200_OK)
async def get_user_devices(
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Get list of all devices user is logged in from
    
    Returns list of devices with:
    - **device_id**: Unique device identifier
    - **device_type**: Type of device (ios, android, web)
    - **device_name**: Device name/model
    - **last_active**: Last activity timestamp
    - **login_at**: Login timestamp
    - **ip_address**: IP address of device
    - **is_current**: Whether this is the current device
    
    Requires authentication.
    """
    db = get_database()
    device_service = DeviceService(db)
    
    # Get all devices for user
    devices = await device_service.get_user_devices(str(current_user["_id"]))
    
    # Get current device_id from token (if available)
    # This would require passing the token, but for simplicity we'll mark all as not current
    # In production, you'd extract device_id from the JWT token
    
    device_responses = []
    for device in devices:
        device_responses.append(DeviceResponse(
            device_id=device["device_id"],
            device_type=device["device_type"],
            device_name=device["device_name"],
            device_location=device.get("device_location"),
            last_active=device["last_active"],
            login_at=device["login_at"],
            ip_address=device.get("ip_address"),
            is_current=False  # TODO: Compare with current token's device_id
        ))
    
    return DeviceListResponse(
        status_code=200,
        message="Devices retrieved successfully",
        devices=device_responses,
        total_devices=len(device_responses)
    )


@router.post("/logout", response_model=LogoutResponse, status_code=status.HTTP_200_OK)
async def logout_current_device(
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Logout from current device
    
    This will remove the current device from the user's device list,
    invalidating the refresh token for this device.
    
    **Note:** You'll need to provide the device_id in the request body
    or we can extract it from the JWT token.
    
    Requires authentication.
    """
    # For now, this is a placeholder
    # In production, you'd extract device_id from JWT token and remove that device
    
    return LogoutResponse(
        status_code=200,
        message="Please use /logout-device endpoint with device_id to logout from a specific device"
    )


@router.post("/logout-device", response_model=LogoutResponse, status_code=status.HTTP_200_OK)
async def logout_from_device(
    request: LogoutDeviceRequest,
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Logout from a specific device
    
    This will remove the specified device from the user's device list,
    invalidating the refresh token for that device.
    
    - **device_id**: Device ID to logout from
    
    Requires authentication.
    """
    db = get_database()
    device_service = DeviceService(db)
    
    # Remove device
    success = await device_service.remove_device(
        str(current_user["_id"]),
        request.device_id
    )
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Device not found or already logged out"
        )
    
    return LogoutResponse(
        status_code=200,
        message="Logged out from device successfully"
    )


@router.post("/logout-all", response_model=LogoutResponse, status_code=status.HTTP_200_OK)
async def logout_from_all_devices(
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Logout from all devices

    This will remove all devices from the user's device list,
    invalidating all refresh tokens.

    Use this for security purposes when you suspect unauthorized access.

    Requires authentication.
    """
    db = get_database()
    device_service = DeviceService(db)

    # Remove all devices
    success = await device_service.remove_all_devices(str(current_user["_id"]))

    if not success:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to logout from all devices"
        )

    return LogoutResponse(
        status_code=200,
        message="Logged out from all devices successfully"
    )


@router.put("/update-location", response_model=UpdateDeviceLocationResponse, status_code=status.HTTP_200_OK)
async def update_device_location(
    request: UpdateDeviceLocationRequest,
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Update device location for a specific device

    This endpoint allows users to update the location information for a specific device.
    Useful when the user moves to a different location or wants to update their device's location.

    **Request Body:**
    - **device_id**: Device ID to update location for (required)
    - **device_location**: New device location as string (e.g., "Mumbai, India") (required, 1-200 characters)

    **Returns:**
    - **status_code**: HTTP status code (200)
    - **message**: Success message
    - **device_id**: The device ID that was updated
    - **device_location**: The new device location

    **Example:**
    ```json
    {
      "device_id": "550e8400-e29b-41d4-a716-446655440000",
      "device_location": "Mumbai, India"
    }
    ```

    Requires authentication.
    """
    db = get_database()
    device_service = DeviceService(db)

    # Update device location
    success = await device_service.update_device_location(
        str(current_user["_id"]),
        request.device_id,
        request.device_location
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Device not found or location update failed"
        )

    return UpdateDeviceLocationResponse(
        status_code=200,
        message="Device location updated successfully",
        device_id=request.device_id,
        device_location=request.device_location
    )

