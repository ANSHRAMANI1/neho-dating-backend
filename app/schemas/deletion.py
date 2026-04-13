from pydantic import BaseModel, Field
from typing import Optional


class DeleteProfileRequest(BaseModel):
    """Request model for profile deletion"""
    reason: str = Field(
        ..., 
        min_length=1,
        max_length=500,
        description="Reason for deleting the profile (required, 1-500 characters)"
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "reason": "Found a match outside the app"
            }
        }


class DeleteProfileResponse(BaseModel):
    """Response model for profile deletion"""
    success: bool
    message: str
    deleted_profile_id: Optional[str] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "message": "Profile deleted successfully",
                "deleted_profile_id": "507f1f77bcf86cd799439011"
            }
        }

