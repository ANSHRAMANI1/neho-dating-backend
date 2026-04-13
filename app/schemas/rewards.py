"""
Rewards Points Schemas
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime


class RewardsPointsResponse(BaseModel):
    """Response schema for get rewards points"""
    user_id: str
    rewards_points: int = Field(..., ge=0, description="Total rewards points")
    daily_streak_count: int = Field(..., ge=0, description="Current daily streak count")
    continues_strike_count: int = Field(..., ge=0, description="Continuous strike count (alias)")
    last_streak_date: Optional[str] = Field(None, description="Last date user opened app (YYYY-MM-DD)")

    class Config:
        json_schema_extra = {
            "example": {
                "user_id": "507f1f77bcf86cd799439011",
                "rewards_points": 150,
                "daily_streak_count": 7,
                "continues_strike_count": 7,
                "last_streak_date": "2025-12-16"
            }
        }


class AddRewardsPointsRequest(BaseModel):
    """Request schema for adding rewards points"""
    points: int = Field(..., gt=0, description="Number of points to add (must be positive)")
    reason: Optional[str] = Field(None, max_length=200, description="Reason for adding points")

    class Config:
        json_schema_extra = {
            "example": {
                "points": 50,
                "reason": "Completed profile setup"
            }
        }


class UseRewardsPointsRequest(BaseModel):
    """Request schema for using/deducting rewards points"""
    points: int = Field(..., gt=0, description="Number of points to use (must be positive)")
    reason: Optional[str] = Field(None, max_length=200, description="Reason for using points")

    class Config:
        json_schema_extra = {
            "example": {
                "points": 20,
                "reason": "Purchased profile boost"
            }
        }


class RewardsTransactionResponse(BaseModel):
    """Response schema for add/use rewards points"""
    success: bool
    message: str
    rewards_points: int = Field(..., description="Updated total rewards points")
    points_added: Optional[int] = Field(None, description="Points added (for add operation)")
    points_used: Optional[int] = Field(None, description="Points used (for use operation)")
    reason: Optional[str] = None

    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "message": "Successfully added 50 points",
                "rewards_points": 200,
                "points_added": 50,
                "reason": "Completed profile setup"
            }
        }


class RewardsHistoryEntry(BaseModel):
    """Single rewards history entry"""
    transaction_id: str = Field(..., alias="_id")
    user_id: str
    transaction_type: str = Field(..., description="add or use")
    points: int = Field(..., description="Points added (positive) or used (negative)")
    reason: str
    source: str = Field(..., description="Source of transaction (manual, daily_streak, etc.)")
    balance_after: int = Field(..., description="Balance after this transaction")
    created_at: datetime

    class Config:
        populate_by_name = True
        json_schema_extra = {
            "example": {
                "_id": "507f1f77bcf86cd799439011",
                "user_id": "507f1f77bcf86cd799439012",
                "transaction_type": "add",
                "points": 1,
                "reason": "Daily streak reward (Day 5)",
                "source": "daily_streak",
                "balance_after": 155,
                "created_at": "2025-12-16T10:30:00"
            }
        }


class RewardsHistoryResponse(BaseModel):
    """Response schema for rewards history with cache-based pagination"""
    total_records: int
    has_more: bool = Field(..., description="Whether there are more results available")
    next_cursor: Optional[str] = Field(None, description="Cursor for next page (pass as 'cursor' parameter)")
    history: List[Dict[str, Any]]

    class Config:
        json_schema_extra = {
            "example": {
                "total_records": 25,
                "has_more": True,
                "next_cursor": "next",
                "history": [
                    {
                        "_id": "507f1f77bcf86cd799439011",
                        "user_id": "507f1f77bcf86cd799439012",
                        "transaction_type": "add",
                        "points": 1,
                        "reason": "Daily streak reward (Day 5)",
                        "source": "daily_streak",
                        "balance_after": 155,
                        "created_at": "2025-12-16T10:30:00"
                    }
                ]
            }
        }


class BoostHistoryResponse(BaseModel):
    """Response schema for boost transaction history with cache-based pagination"""
    total_records: int
    has_more: bool = Field(..., description="Whether there are more results available")
    next_cursor: Optional[str] = Field(None, description="Cursor for next page (pass as 'cursor' parameter)")
    history: List[Dict[str, Any]]

    class Config:
        json_schema_extra = {
            "example": {
                "total_records": 15,
                "has_more": True,
                "next_cursor": "next",
                "history": [
                    {
                        "_id": "507f1f77bcf86cd799439011",
                        "user_id": "507f1f77bcf86cd799439012",
                        "transaction_type": "add",
                        "counts": 5,
                        "reason": "Premium subscription bonus",
                        "source": "subscription",
                        "balance_after": 10,
                        "created_at": "2025-12-16T10:30:00"
                    },
                    {
                        "_id": "507f1f77bcf86cd799439013",
                        "user_id": "507f1f77bcf86cd799439012",
                        "transaction_type": "deduct",
                        "counts": -1,
                        "reason": "Used boost on profile",
                        "source": "user_action",
                        "balance_after": 9,
                        "created_at": "2025-12-16T11:00:00"
                    }
                ]
            }
        }


class ComplimentHistoryResponse(BaseModel):
    """Response schema for compliment transaction history with cache-based pagination"""
    total_records: int
    has_more: bool = Field(..., description="Whether there are more results available")
    next_cursor: Optional[str] = Field(None, description="Cursor for next page (pass as 'cursor' parameter)")
    history: List[Dict[str, Any]]

    class Config:
        json_schema_extra = {
            "example": {
                "total_records": 20,
                "has_more": True,
                "next_cursor": "next",
                "history": [
                    {
                        "_id": "507f1f77bcf86cd799439014",
                        "user_id": "507f1f77bcf86cd799439012",
                        "transaction_type": "add",
                        "counts": 10,
                        "reason": "Monthly compliment bonus",
                        "source": "subscription",
                        "balance_after": 25,
                        "created_at": "2025-12-16T10:30:00"
                    },
                    {
                        "_id": "507f1f77bcf86cd799439015",
                        "user_id": "507f1f77bcf86cd799439012",
                        "transaction_type": "deduct",
                        "counts": -1,
                        "reason": "Sent compliment to user",
                        "source": "user_action",
                        "balance_after": 24,
                        "created_at": "2025-12-16T11:00:00"
                    }
                ]
            }
        }


class DailyStreakResponse(BaseModel):
    """Response schema for daily streak update"""
    success: bool
    already_claimed_today: bool
    daily_streak_count: int
    last_streak_date: str
    points_added: int
    streak_continued: Optional[bool] = None
    message: str
    total_rewards_points: Optional[int] = None

    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "already_claimed_today": False,
                "daily_streak_count": 8,
                "last_streak_date": "2025-12-16",
                "points_added": 1,
                "streak_continued": True,
                "message": "Daily streak updated! Day 8. +1 point earned.",
                "total_rewards_points": 156
            }
        }


# ==================== Simplified User Rewards Schemas ====================

class CurrentUserRewardsResponse(BaseModel):
    """Simplified response schema for current user rewards points"""
    status_code: int
    message: str
    rewards_points: int = Field(..., ge=0, description="Current rewards points balance")
    daily_streak_count: int = Field(..., ge=0, description="Current daily streak count")

    class Config:
        json_schema_extra = {
            "example": {
                "status_code": 200,
                "message": "Rewards points retrieved successfully",
                "rewards_points": 150,
                "daily_streak_count": 7
            }
        }


class AddUserRewardsRequest(BaseModel):
    """Request schema for adding rewards points to current user"""
    points: int = Field(..., gt=0, description="Number of points to add (must be positive)")
    reason: str = Field(..., min_length=1, max_length=200, description="Reason for adding points")

    class Config:
        json_schema_extra = {
            "example": {
                "points": 50,
                "reason": "Completed profile setup"
            }
        }


class DeductUserRewardsRequest(BaseModel):
    """Request schema for deducting rewards points from current user"""
    points: int = Field(..., gt=0, description="Number of points to deduct (must be positive)")
    reason: str = Field(..., min_length=1, max_length=200, description="Reason for deducting points")
    admin_rewards_id: Optional[str] = Field(None, description="Optional admin reward ID associated with this deduction")

    class Config:
        json_schema_extra = {
            "example": {
                "points": 20,
                "reason": "Purchased profile boost",
                "admin_rewards_id": "507f1f77bcf86cd799439011"
            }
        }


class UserRewardsTransactionResponse(BaseModel):
    """Response schema for add/deduct rewards points operations"""
    status_code: int
    message: str
    rewards_points: int = Field(..., description="Updated rewards points balance")
    points_changed: int = Field(..., description="Points added or deducted")
    reason: str

    class Config:
        json_schema_extra = {
            "example": {
                "status_code": 200,
                "message": "Rewards points added successfully",
                "rewards_points": 200,
                "points_changed": 50,
                "reason": "Completed profile setup"
            }
        }


# ==================== User Compliment Count Schemas ====================

class CurrentUserComplimentResponse(BaseModel):
    """Response schema for current user compliment count"""
    status_code: int
    message: str
    compliment_count: int = Field(..., ge=0, description="Current compliment count balance")

    class Config:
        json_schema_extra = {
            "example": {
                "status_code": 200,
                "message": "Compliment count retrieved successfully",
                "compliment_count": 5
            }
        }


class AddUserComplimentRequest(BaseModel):
    """Request schema for adding compliment count to current user"""
    counts: int = Field(..., gt=0, description="Number of compliments to add (must be positive)")
    reason: str = Field(..., min_length=1, max_length=200, description="Reason for adding compliments")

    class Config:
        json_schema_extra = {
            "example": {
                "counts": 3,
                "reason": "Premium subscription bonus"
            }
        }


class DeductUserComplimentRequest(BaseModel):
    """Request schema for deducting compliment count from current user"""
    counts: int = Field(..., gt=0, description="Number of compliments to deduct (must be positive)")
    reason: str = Field(..., min_length=1, max_length=200, description="Reason for deducting compliments")

    class Config:
        json_schema_extra = {
            "example": {
                "counts": 1,
                "reason": "Used compliment on profile"
            }
        }


class UserComplimentTransactionResponse(BaseModel):
    """Response schema for add/deduct compliment count operations"""
    status_code: int
    message: str
    compliment_count: int = Field(..., description="Updated compliment count balance")
    counts_changed: int = Field(..., description="Compliments added or deducted")
    reason: str

    class Config:
        json_schema_extra = {
            "example": {
                "status_code": 200,
                "message": "Compliment count added successfully",
                "compliment_count": 8,
                "counts_changed": 3,
                "reason": "Premium subscription bonus"
            }
        }


# ==================== User Boost Count Schemas ====================

class CurrentUserBoostResponse(BaseModel):
    """Response schema for current user boost count"""
    status_code: int
    message: str
    boost_count: int = Field(..., ge=0, description="Current boost count balance")

    class Config:
        json_schema_extra = {
            "example": {
                "status_code": 200,
                "message": "Boost count retrieved successfully",
                "boost_count": 3
            }
        }


class AddUserBoostRequest(BaseModel):
    """Request schema for adding boost count to current user"""
    counts: int = Field(..., gt=0, description="Number of boosts to add (must be positive)")
    reason: str = Field(..., min_length=1, max_length=200, description="Reason for adding boosts")

    class Config:
        json_schema_extra = {
            "example": {
                "counts": 5,
                "reason": "Premium subscription bonus"
            }
        }


class DeductUserBoostRequest(BaseModel):
    """Request schema for deducting boost count from current user"""
    counts: int = Field(..., gt=0, description="Number of boosts to deduct (must be positive)")
    reason: str = Field(..., min_length=1, max_length=200, description="Reason for deducting boosts")

    class Config:
        json_schema_extra = {
            "example": {
                "counts": 1,
                "reason": "Used profile boost"
            }
        }


class UserBoostTransactionResponse(BaseModel):
    """Response schema for add/deduct boost count operations"""
    status_code: int
    message: str
    boost_count: int = Field(..., description="Updated boost count balance")
    counts_changed: int = Field(..., description="Boosts added or deducted")
    reason: str

    class Config:
        json_schema_extra = {
            "example": {
                "status_code": 200,
                "message": "Boost count added successfully",
                "boost_count": 8,
                "counts_changed": 5,
                "reason": "Premium subscription bonus"
            }
        }


# ==================== Admin Rewards Points Schemas ====================

class AdminRewardWithDeductionStatus(BaseModel):
    """Admin reward with deduction status for current user"""
    admin_rewards_id: str = Field(..., alias="reward_id")
    title: str
    body: str
    max_count: int
    reward_type: str
    rewards_count: int
    is_renew: bool
    claimed_count: int
    is_active: bool
    is_deducted: bool = Field(..., description="Whether this reward has been deducted by the current user")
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
                "is_deducted": True,
                "created_at": "2025-12-16T10:30:00",
                "updated_at": "2025-12-16T10:30:00"
            }
        }


class CurrentUserAdminRewardsResponse(BaseModel):
    """Response schema for current user's admin rewards with deduction status"""
    status_code: int
    message: str
    rewards_points: int = Field(..., ge=0, description="Current user's total rewards points")
    daily_streak_count: int = Field(..., ge=0, description="Current user's daily streak count")
    days_streak: List[str] = Field(default_factory=list, description="List of day names (Sun, Mon, Tue, etc.) when user logged in this week")
    total_count: int = Field(..., description="Total number of admin rewards")
    data: List[AdminRewardWithDeductionStatus]

    class Config:
        json_schema_extra = {
            "example": {
                "status_code": 200,
                "message": "Admin rewards retrieved successfully",
                "rewards_points": 150,
                "daily_streak_count": 7,
                "days_streak": ["Sun", "Mon", "Tue", "Wed"],
                "total_count": 2,
                "data": [
                    {
                        "_id": "507f1f77bcf86cd799439011",
                        "title": "Daily Login Bonus",
                        "body": "Get 10 points for logging in daily for 7 consecutive days",
                        "max_count": 100,
                        "is_deducted": True,
                        "created_at": "2025-12-16T10:30:00",
                        "updated_at": "2025-12-16T10:30:00"
                    },
                    {
                        "_id": "507f1f77bcf86cd799439012",
                        "title": "Profile Completion Reward",
                        "body": "Complete your profile to earn 50 points",
                        "max_count": 200,
                        "is_deducted": False,
                        "created_at": "2025-12-16T11:00:00",
                        "updated_at": "2025-12-16T11:00:00"
                    }
                ]
            }
        }



# ==================== Collect Rewards Schemas ====================

class CollectRewardRequest(BaseModel):
    """Request schema for collecting a reward"""
    admin_reward_id: str = Field(..., description="Admin reward ID to collect (not _id)")

    class Config:
        json_schema_extra = {
            "example": {
                "admin_reward_id": "507f1f77bcf86cd799439011"
            }
        }


class CollectRewardResponse(BaseModel):
    """Response schema for collecting a reward"""
    status_code: int
    message: str
    reward_type: str = Field(..., description="Type of reward collected (compliment, boost, etc.)")
    rewards_count: int = Field(..., description="Number of rewards added to user's account")
    balance_after: int = Field(..., description="User's balance after collecting the reward (compliment_count or boost_count)")
    points_deducted: int = Field(..., description="Rewards points deducted from user's account")
    rewards_points_after: int = Field(..., description="User's rewards points balance after deduction")

    class Config:
        json_schema_extra = {
            "example": {
                "status_code": 200,
                "message": "Successfully collected 1 compliment(s)",
                "reward_type": "compliment",
                "rewards_count": 1,
                "balance_after": 6,
                "points_deducted": 20,
                "rewards_points_after": 130
            }
        }
