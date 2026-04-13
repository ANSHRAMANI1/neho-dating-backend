from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


class BlockUserRequest(BaseModel):
    """Request schema for blocking a user"""
    user_id: str = Field(..., description="User ID to block")
    reason: Optional[str] = Field(None, description="Reason for blocking the user")

    class Config:
        json_schema_extra = {
            "example": {
                "user_id": "507f1f77bcf86cd799439011",
                "reason": "Violation of community guidelines"
            }
        }


class UnblockUserRequest(BaseModel):
    """Request schema for unblocking a user"""
    user_id: str = Field(..., description="User ID to unblock")

    class Config:
        json_schema_extra = {
            "example": {
                "user_id": "507f1f77bcf86cd799439011"
            }
        }


class BlockUserResponse(BaseModel):
    """Response schema for blocking a user"""
    status_code: int
    message: str
    user_id: str
    is_active: bool
    block_by_admin: bool

    class Config:
        json_schema_extra = {
            "example": {
                "status_code": 200,
                "message": "User blocked successfully",
                "user_id": "507f1f77bcf86cd799439011",
                "is_active": False,
                "block_by_admin": True
            }
        }


class UnblockUserResponse(BaseModel):
    """Response schema for unblocking a user"""
    status_code: int
    message: str
    user_id: str
    is_active: bool
    block_by_admin: bool

    class Config:
        json_schema_extra = {
            "example": {
                "status_code": 200,
                "message": "User unblocked successfully",
                "user_id": "507f1f77bcf86cd799439011",
                "is_active": True,
                "block_by_admin": False
            }
        }


# ==================== Admin Rewards Schemas ====================

class CreateAdminRewardRequest(BaseModel):
    """Request schema for creating an admin reward"""
    title: str = Field(..., description="Title of the reward", min_length=1, max_length=200)
    body: str = Field(..., description="Description/body of the reward", min_length=1)
    max_count: int = Field(..., description="Maximum count/limit for this reward", ge=1)

    class Config:
        json_schema_extra = {
            "example": {
                "title": "Daily Login Bonus",
                "body": "Get 10 points for logging in daily for 7 consecutive days",
                "max_count": 100
            }
        }


class UpdateAdminRewardRequest(BaseModel):
    """Request schema for updating an admin reward"""
    admin_rewards_id: str = Field(..., description="Admin reward ID to update")
    title: Optional[str] = Field(None, description="Title of the reward", min_length=1, max_length=200)
    body: Optional[str] = Field(None, description="Description/body of the reward", min_length=1)
    max_count: Optional[int] = Field(None, description="Maximum count/limit for this reward", ge=1)

    class Config:
        json_schema_extra = {
            "example": {
                "admin_rewards_id": "507f1f77bcf86cd799439011",
                "title": "Weekly Login Bonus",
                "body": "Get 50 points for logging in daily for 7 consecutive days",
                "max_count": 50
            }
        }


class DeleteAdminRewardRequest(BaseModel):
    """Request schema for deleting an admin reward"""
    admin_rewards_id: str = Field(..., description="Admin reward ID to delete")

    class Config:
        json_schema_extra = {
            "example": {
                "admin_rewards_id": "507f1f77bcf86cd799439011"
            }
        }


class AdminRewardResponse(BaseModel):
    """Response schema for a single admin reward"""
    admin_rewards_id: str = Field(..., alias="_id")
    title: str
    body: str
    max_count: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        populate_by_name = True
        json_schema_extra = {
            "example": {
                "_id": "507f1f77bcf86cd799439011",
                "title": "Daily Login Bonus",
                "body": "Get 10 points for logging in daily for 7 consecutive days",
                "max_count": 100,
                "created_at": "2025-12-16T10:30:00",
                "updated_at": "2025-12-16T10:30:00"
            }
        }


class CreateAdminRewardResponse(BaseModel):
    """Response schema for creating an admin reward"""
    status_code: int
    message: str
    data: AdminRewardResponse

    class Config:
        json_schema_extra = {
            "example": {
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
        }


class UpdateAdminRewardResponse(BaseModel):
    """Response schema for updating an admin reward"""
    status_code: int
    message: str
    data: AdminRewardResponse

    class Config:
        json_schema_extra = {
            "example": {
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
        }


class DeleteAdminRewardResponse(BaseModel):
    """Response schema for deleting an admin reward"""
    status_code: int
    message: str
    admin_rewards_id: str

    class Config:
        json_schema_extra = {
            "example": {
                "status_code": 200,
                "message": "Admin reward deleted successfully",
                "admin_rewards_id": "507f1f77bcf86cd799439011"
            }
        }


class GetAllAdminRewardsResponse(BaseModel):
    """Response schema for getting all admin rewards"""
    status_code: int
    message: str
    total_count: int
    data: List[AdminRewardResponse]

    class Config:
        json_schema_extra = {
            "example": {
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
        }

