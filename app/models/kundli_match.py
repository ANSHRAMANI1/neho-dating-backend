from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class KundliMatchModel(BaseModel):
    """
    Model for storing kundli matching scores between two users
    
    Each match is stored as a separate document with user pairs.
    For each pair of users, we store TWO documents:
    1. user1 -> user2 match
    2. user2 -> user1 match
    
    This allows efficient querying of "who matches with user X"
    """
    
    # User IDs
    user_id: str = Field(..., description="The user whose matches we're storing")
    matched_user_id: str = Field(..., description="The user they matched with")
    
    # Match details
    cosmic_score: float = Field(..., ge=0, le=100, description="Kundli/Astrology matching score as percentage (0-100)")
    general_score: float = Field(..., ge=0, le=100, description="General profile compatibility score as percentage (0-100)")
    matched_user_gender: str = Field(..., description="Gender of the matched user (male/female/nonBinary)")
    
    # Metadata
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    
    class Config:
        json_schema_extra = {
            "example": {
                "user_id": "507f1f77bcf86cd799439011",
                "matched_user_id": "507f1f77bcf86cd799439012",
                "cosmic_score": 69.44,
                "general_score": 75.50,
                "matched_user_gender": "female",
                "created_at": "2024-01-15T10:30:00",
                "updated_at": "2024-01-15T10:30:00"
            }
        }


class KundliMatchResponse(BaseModel):
    """Response model for kundli match data"""
    user_id: str
    matched_user_id: str
    matched_user_name: Optional[str] = None
    matched_user_username: Optional[str] = None
    matched_user_gender: str
    matched_user_age: Optional[int] = None
    cosmic_score: float  # Astrology score percentage (0-100)
    general_score: float  # General compatibility score percentage (0-100)
    compatibility: str
    matched_user_photos: list = []

