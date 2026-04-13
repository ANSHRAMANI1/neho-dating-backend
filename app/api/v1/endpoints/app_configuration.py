from fastapi import APIRouter, Depends, HTTPException, status
from typing import Dict, Any
from app.api.dependencies import get_current_active_user
from app.core.database import get_database
from app.services.app_configuration_service import AppConfigurationService
from app.schemas.app_configuration import (
    AppConfigurationData,
    UpdateAppConfigurationRequest,
    UpdateAppConfigurationResponse
)

router = APIRouter()


@router.get("/", response_model=Dict[str, Any])
async def get_app_configuration(
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Get current app configuration
    
    Returns the current app configuration including:
    - app_current_version: Current version of the app
    - last_supported_version: Minimum supported version
    - maintenance: Whether app is in maintenance mode
    - maintenance_message: Message to display during maintenance
    
    **Response:**
    ```json
    {
      "status_code": 200,
      "message": "App configuration retrieved successfully",
      "app_configuration": {
        "app_current_version": "1.0.0",
        "last_supported_version": "0.9.0",
        "maintenance": false,
        "maintenance_message": null
      }
    }
    ```
    
    Requires authentication.
    """
    db = get_database()
    app_config_service = AppConfigurationService(db)
    
    # Fetch app configuration
    app_configuration = await app_config_service.get_app_configuration()
    
    return {
        "status_code": 200,
        "message": "App configuration retrieved successfully",
        "app_configuration": app_configuration
    }


@router.put("/update", response_model=UpdateAppConfigurationResponse, status_code=status.HTTP_200_OK)
async def update_app_configuration(
    config_data: UpdateAppConfigurationRequest,
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Update app configuration
    
    Update app configuration settings. All fields are optional.
    Only provided fields will be updated.
    
    **Fields:**
    - **app_current_version**: Current version of the app (e.g., "1.2.0")
    - **last_supported_version**: Minimum supported version (e.g., "1.0.0")
    - **maintenance**: Enable/disable maintenance mode (true/false)
    - **maintenance_message**: Message to display during maintenance
    
    **Example Request:**
    ```json
    {
      "app_current_version": "1.2.0",
      "last_supported_version": "1.0.0",
      "maintenance": true,
      "maintenance_message": "We are performing scheduled maintenance. Please check back in 30 minutes."
    }
    ```
    
    **Example Response:**
    ```json
    {
      "status_code": 200,
      "message": "App configuration updated successfully",
      "app_configuration": {
        "app_current_version": "1.2.0",
        "last_supported_version": "1.0.0",
        "maintenance": true,
        "maintenance_message": "We are performing scheduled maintenance. Please check back in 30 minutes."
      }
    }
    ```
    
    **Use Cases:**
    - Update app version when releasing new version
    - Enable maintenance mode before deploying updates
    - Set minimum supported version to force users to update
    - Display custom maintenance messages
    
    Requires authentication.
    """
    db = get_database()
    app_config_service = AppConfigurationService(db)
    
    # Convert Pydantic model to dict, excluding None values
    config_dict = config_data.model_dump(exclude_none=True)
    
    if not config_dict:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No data provided for update"
        )
    
    # Update app configuration
    success, message, updated_config = await app_config_service.update_app_configuration(config_dict)
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message
        )
    
    return UpdateAppConfigurationResponse(
        status_code=200,
        message=message,
        app_configuration=AppConfigurationData(**updated_config)
    )

