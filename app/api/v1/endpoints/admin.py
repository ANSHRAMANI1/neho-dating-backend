from fastapi import APIRouter, Depends, HTTPException, status
from typing import Dict, Any
from app.api.dependencies import get_current_active_user
from app.core.database import get_database
from app.services.admin_service import AdminService
from app.schemas.admin import (
    BlockUserRequest,
    UnblockUserRequest,
    BlockUserResponse,
    UnblockUserResponse,
    CreateAdminRewardRequest,
    UpdateAdminRewardRequest,
    DeleteAdminRewardRequest,
    CreateAdminRewardResponse,
    UpdateAdminRewardResponse,
    DeleteAdminRewardResponse,
    GetAllAdminRewardsResponse,
    AdminRewardResponse
)

router = APIRouter()


@router.post("/block-user", response_model=BlockUserResponse, status_code=status.HTTP_200_OK)
async def block_user(
    request: BlockUserRequest,
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Block a user by admin
    
    This endpoint allows admins to block users from the platform.
    When a user is blocked:
    - `is_active` is set to `False`
    - `block_by_admin` is set to `True`
    - User cannot login or access the platform
    
    **Request Body:**
    - **user_id**: ID of the user to block (required)
    - **reason**: Reason for blocking the user (optional)
    
    **Example Request:**
    ```json
    {
      "user_id": "507f1f77bcf86cd799439011",
      "reason": "Violation of community guidelines"
    }
    ```
    
    **Example Response:**
    ```json
    {
      "status_code": 200,
      "message": "User blocked successfully",
      "user_id": "507f1f77bcf86cd799439011",
      "is_active": false,
      "block_by_admin": true
    }
    ```
    
    **Use Cases:**
    - Block users who violate community guidelines
    - Temporarily suspend user accounts
    - Prevent access to the platform for specific users
    
    Requires authentication (admin access recommended).
    """
    db = get_database()
    admin_service = AdminService(db)
    
    # Block the user
    success, message, user_data = await admin_service.block_user(
        user_id=request.user_id,
        reason=request.reason
    )
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message
        )
    
    return BlockUserResponse(
        status_code=200,
        message=message,
        user_id=str(user_data["_id"]),
        is_active=user_data.get("is_active", False),
        block_by_admin=user_data.get("block_by_admin", False)
    )


@router.post("/unblock-user", response_model=UnblockUserResponse, status_code=status.HTTP_200_OK)
async def unblock_user(
    request: UnblockUserRequest,
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Unblock a user by admin
    
    This endpoint allows admins to unblock users who were previously blocked.
    When a user is unblocked:
    - `is_active` is set to `True`
    - `block_by_admin` is set to `False`
    - User can login and access the platform again
    
    **Request Body:**
    - **user_id**: ID of the user to unblock (required)
    
    **Example Request:**
    ```json
    {
      "user_id": "507f1f77bcf86cd799439011"
    }
    ```
    
    **Example Response:**
    ```json
    {
      "status_code": 200,
      "message": "User unblocked successfully",
      "user_id": "507f1f77bcf86cd799439011",
      "is_active": true,
      "block_by_admin": false
    }
    ```
    
    **Use Cases:**
    - Restore access for users who were temporarily blocked
    - Unblock users after reviewing their case
    - Re-enable accounts after suspension period
    
    Requires authentication (admin access recommended).
    """
    db = get_database()
    admin_service = AdminService(db)
    
    # Unblock the user
    success, message, user_data = await admin_service.unblock_user(user_id=request.user_id)
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message
        )
    
    return UnblockUserResponse(
        status_code=200,
        message=message,
        user_id=str(user_data["_id"]),
        is_active=user_data.get("is_active", True),
        block_by_admin=user_data.get("block_by_admin", False)
    )


# ==================== Admin Rewards Endpoints ====================

@router.post("/rewards/create", response_model=CreateAdminRewardResponse, status_code=status.HTTP_201_CREATED)
async def create_admin_reward(
    request: CreateAdminRewardRequest,
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Create a new admin reward

    This endpoint allows admins to create rewards that can be distributed to users.

    **Request Body:**
    - **title**: Title of the reward (required)
    - **body**: Description/body of the reward (required)
    - **max_count**: Maximum count/limit for this reward (required, must be >= 1)

    **Example Request:**
    ```json
    {
      "title": "Daily Login Bonus",
      "body": "Get 10 points for logging in daily for 7 consecutive days",
      "max_count": 100
    }
    ```

    **Example Response:**
    ```json
    {
      "status_code": 201,
      "message": "Admin reward created successfully",
      "data": {
        "_id": "507f1f77bcf86cd799439011",
        "title": "Daily Login Bonus",
        "body": "Get 10 points for logging in daily for 7 consecutive days",
        "max_count": 100,
        "created_at": "2025-12-16T10:30:00",
        "updated_at": "2025-12-16T10:30:00"
      }
    }
    ```

    Requires authentication (admin access recommended).
    """
    db = get_database()
    admin_service = AdminService(db)

    # Create the reward
    success, message, reward_data = await admin_service.create_admin_reward(
        title=request.title,
        body=request.body,
        max_count=request.max_count
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message
        )

    return CreateAdminRewardResponse(
        status_code=201,
        message=message,
        data=AdminRewardResponse(
            _id=str(reward_data["_id"]),
            title=reward_data["title"],
            body=reward_data["body"],
            max_count=reward_data["max_count"],
            created_at=reward_data["created_at"],
            updated_at=reward_data.get("updated_at")
        )
    )


@router.put("/rewards/update", response_model=UpdateAdminRewardResponse, status_code=status.HTTP_200_OK)
async def update_admin_reward(
    request: UpdateAdminRewardRequest,
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Update an existing admin reward

    This endpoint allows admins to update reward details.

    **Request Body:**
    - **admin_rewards_id**: ID of the reward to update (required)
    - **title**: New title (optional)
    - **body**: New description/body (optional)
    - **max_count**: New maximum count (optional, must be >= 1)

    **Example Request:**
    ```json
    {
      "admin_rewards_id": "507f1f77bcf86cd799439011",
      "title": "Weekly Login Bonus",
      "body": "Get 50 points for logging in daily for 7 consecutive days",
      "max_count": 50
    }
    ```

    **Example Response:**
    ```json
    {
      "status_code": 200,
      "message": "Admin reward updated successfully",
      "data": {
        "_id": "507f1f77bcf86cd799439011",
        "title": "Weekly Login Bonus",
        "body": "Get 50 points for logging in daily for 7 consecutive days",
        "max_count": 50,
        "created_at": "2025-12-16T10:30:00",
        "updated_at": "2025-12-16T11:00:00"
      }
    }
    ```

    Requires authentication (admin access recommended).
    """
    db = get_database()
    admin_service = AdminService(db)

    # Update the reward
    success, message, reward_data = await admin_service.update_admin_reward(
        admin_rewards_id=request.admin_rewards_id,
        title=request.title,
        body=request.body,
        max_count=request.max_count
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message
        )

    return UpdateAdminRewardResponse(
        status_code=200,
        message=message,
        data=AdminRewardResponse(
            _id=str(reward_data["_id"]),
            title=reward_data["title"],
            body=reward_data["body"],
            max_count=reward_data["max_count"],
            created_at=reward_data["created_at"],
            updated_at=reward_data.get("updated_at")
        )
    )


@router.delete("/rewards/delete", response_model=DeleteAdminRewardResponse, status_code=status.HTTP_200_OK)
async def delete_admin_reward(
    request: DeleteAdminRewardRequest,
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Delete an admin reward

    This endpoint allows admins to delete a reward from the system.

    **Request Body:**
    - **admin_rewards_id**: ID of the reward to delete (required)

    **Example Request:**
    ```json
    {
      "admin_rewards_id": "507f1f77bcf86cd799439011"
    }
    ```

    **Example Response:**
    ```json
    {
      "status_code": 200,
      "message": "Admin reward deleted successfully",
      "admin_rewards_id": "507f1f77bcf86cd799439011"
    }
    ```

    Requires authentication (admin access recommended).
    """
    db = get_database()
    admin_service = AdminService(db)

    # Delete the reward
    success, message = await admin_service.delete_admin_reward(
        admin_rewards_id=request.admin_rewards_id
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message
        )

    return DeleteAdminRewardResponse(
        status_code=200,
        message=message,
        admin_rewards_id=request.admin_rewards_id
    )


@router.get("/rewards", response_model=GetAllAdminRewardsResponse, status_code=status.HTTP_200_OK)
async def get_all_admin_rewards(
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Get all admin rewards

    This endpoint retrieves all rewards created by admins.

    **Example Response:**
    ```json
    {
      "status_code": 200,
      "message": "Admin rewards retrieved successfully",
      "total_count": 2,
      "data": [
        {
          "_id": "507f1f77bcf86cd799439011",
          "title": "Daily Login Bonus",
          "body": "Get 10 points for logging in daily for 7 consecutive days",
          "max_count": 100,
          "created_at": "2025-12-16T10:30:00",
          "updated_at": "2025-12-16T10:30:00"
        },
        {
          "_id": "507f1f77bcf86cd799439012",
          "title": "Profile Completion Reward",
          "body": "Complete your profile to earn 50 points",
          "max_count": 200,
          "created_at": "2025-12-16T11:00:00",
          "updated_at": "2025-12-16T11:00:00"
        }
      ]
    }
    ```

    Requires authentication (admin access recommended).
    """
    db = get_database()
    admin_service = AdminService(db)

    # Get all rewards
    success, message, rewards = await admin_service.get_all_admin_rewards()

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message
        )

    # Convert to response models
    reward_responses = [
        AdminRewardResponse(
            _id=reward["_id"],
            title=reward["title"],
            body=reward["body"],
            max_count=reward["max_count"],
            created_at=reward["created_at"],
            updated_at=reward.get("updated_at")
        )
        for reward in rewards
    ]

    return GetAllAdminRewardsResponse(
        status_code=200,
        message=message,
        total_count=len(rewards),
        data=reward_responses
    )

