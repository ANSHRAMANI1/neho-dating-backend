from pydantic import BaseModel, Field, field_validator
from typing import Optional, Literal
from datetime import datetime


class SwipeModel(BaseModel):
    """
    Model for storing user swipe actions

    Each swipe is stored as a separate document tracking:
    - Which user performed the action
    - Which profile they interacted with
    - The direction of the swipe (left/right/cosmic_boost) - OPTIONAL
    - Optional comment from the user

    Note: swipe_type can be None when user only adds a comment
    """

    # User IDs
    user_id: str = Field(..., description="The user who performed the swipe")
    matched_profile_user_id: str = Field(..., description="The profile that was swiped on")

    # Swipe action (optional - can be None for comment-only records)
    swipe_type: Optional[Literal["left", "right", "cosmic_boost"]] = Field(
        default=None,
        description="Type of swipe: 'left' (reject), 'right' (like), or 'cosmic_boost' (super like). Can be None for comment-only records."
    )

    # Optional comment
    comment: str = Field(
        default="",
        description="Optional comment from the user about the swipe"
    )

    # Metadata
    created_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        json_schema_extra = {
            "example": {
                "user_id": "507f1f77bcf86cd799439011",
                "matched_profile_user_id": "507f1f77bcf86cd799439012",
                "swipe_type": "right",
                "comment": "Great profile!",
                "created_at": "2024-01-15T10:30:00"
            }
        }


class SwipeRequest(BaseModel):
    """
    Request model for swipe action

    - When swipe_type is provided: Creates a new swipe (left/right/cosmic_boost)
    - When only comment is provided: Adds/updates comment on existing swipe
    """
    matched_profile_user_id: str = Field(..., description="The profile user ID to swipe on")
    swipe_type: Optional[Literal["left", "right", "cosmic_boost"]] = Field(
        default=None,
        description="Type of swipe: 'left' (reject), 'right' (like), or 'cosmic_boost' (super like). Optional - only required when creating a new swipe."
    )
    comment: Optional[str] = Field(
        default="",
        description="Optional comment about the swipe (default: empty string)"
    )

    @field_validator('swipe_type')
    @classmethod
    def validate_swipe_type(cls, v):
        """Validate swipe_type is one of the allowed values (if provided)"""
        if v is not None:
            allowed_types = ["left", "right", "cosmic_boost"]
            if v not in allowed_types:
                raise ValueError(f"swipe_type must be one of: {', '.join(allowed_types)}")
        return v

    class Config:
        json_schema_extra = {
            "example": {
                "matched_profile_user_id": "507f1f77bcf86cd799439012",
                "swipe_type": "cosmic_boost",
                "comment": "Amazing cosmic compatibility!"
            }
        }


class SwipeResponse(BaseModel):
    """Response model for swipe action"""
    success: bool
    message: str
    swipe_data: Optional[dict] = None
    next_matches: Optional[dict] = None

    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "message": "Swipe recorded successfully",
                "swipe_data": {
                    "user_id": "507f1f77bcf86cd799439011",
                    "matched_profile_user_id": "507f1f77bcf86cd799439012",
                    "swipe_type": "cosmic_boost",
                    "comment": "Amazing cosmic compatibility!",
                    "created_at": "2024-01-15T10:30:00"
                },
                "next_matches": {
                    "total_matches": 4,
                    "matches": []
                }
            }
        }

