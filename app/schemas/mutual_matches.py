"""
Schemas for mutual matches API
"""

from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime


class MutualMatchProfile(BaseModel):
    """Profile of a mutually matched user - simplified response"""

    other_user_id: str = Field(..., description="Other user's ID")
    other_user_name: str = Field(..., description="Other user's name")
    other_user_username: str = Field(..., description="Other user's username")
    other_user_photo_url: Optional[str] = Field(None, description="Other user's profile picture URL")
    other_preferred_opening: Optional[str] = Field(None, description="Other user's preferred conversation opener")

    class Config:
        json_schema_extra = {
            "example": {
                "other_user_id": "507f1f77bcf86cd799439012",
                "other_user_name": "Jane Doe",
                "other_user_username": "janedoe",
                "other_user_photo_url": "https://example.com/photo.jpg",
                "other_preferred_opening": "Ask me about my favorite travel destination!"
            }
        }


class MutualMatchesResponse(BaseModel):
    """Response for get mutual matches API with cache-based pagination"""

    success: bool = Field(default=True, description="Whether request was successful")
    total_matches: int = Field(..., description="Total number of mutual matches")
    returned_count: int = Field(..., description="Number of matches returned in this response")
    has_more: bool = Field(..., description="Whether there are more results available")
    next_cursor: Optional[str] = Field(None, description="Cursor for next page (pass as 'cursor' parameter)")
    matches: List[MutualMatchProfile] = Field(..., description="List of mutual match profiles")

    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "total_matches": 15,
                "returned_count": 10,
                "has_more": True,
                "next_cursor": "next",
                "matches": [
                    {
                        "other_user_id": "507f1f77bcf86cd799439012",
                        "other_user_name": "Jane Doe",
                        "other_user_username": "janedoe",
                        "other_user_photo_url": "https://example.com/photo.jpg",
                        "other_preferred_opening": "Ask me about my favorite travel destination!"
                    },
                    {
                        "other_user_id": "507f1f77bcf86cd799439013",
                        "other_user_name": "Sarah Smith",
                        "other_user_username": "sarahsmith",
                        "other_user_photo_url": "https://example.com/photo2.jpg",
                        "other_preferred_opening": "Let's talk about astrology and cosmic connections!"
                    }
                ]
            }
        }

