from pydantic import BaseModel, Field, field_validator
from typing import Optional, Dict, Any
from datetime import date, time, datetime
import re


class MatchedUserBirthData(BaseModel):
    """Birth data for matched user (when user ID is not provided)"""
    name: str = Field(..., min_length=1, max_length=100, description="Name of the person")
    gender: str = Field(..., description="Gender: Male, Female, or Non-Binary")
    date_of_birth: date = Field(..., description="Date of birth (YYYY-MM-DD)")
    place_of_birth: str = Field(..., min_length=1, description="Place of birth (city, country)")
    place_birth_latitude: float = Field(..., ge=-90, le=90, description="Birth place latitude")
    place_birth_longitude: float = Field(..., ge=-180, le=180, description="Birth place longitude")
    birth_time: str = Field(..., description="Birth time in 12-hour format (e.g., '02:30 PM', '10:15 AM')")

    @field_validator('gender')
    @classmethod
    def validate_gender(cls, v):
        """Validate gender is one of the allowed values"""
        allowed_genders = ["male", "female", "nonBinary"]
        if v not in allowed_genders:
            raise ValueError(f"gender must be one of: {', '.join(allowed_genders)}")
        return v

    @field_validator('birth_time')
    @classmethod
    def validate_birth_time(cls, v):
        """
        Validate birth_time format (HH:MM AM/PM)
        Accepts formats like: "02:30 PM", "10:15 AM", "2:30 PM", "10:15 am"
        """
        if not v:
            raise ValueError("birth_time is required")

        # Pattern for 12-hour format: HH:MM AM/PM (with optional leading zero)
        pattern = r'^(0?[1-9]|1[0-2]):([0-5][0-9])\s?(AM|PM|am|pm)$'

        if not re.match(pattern, v.strip()):
            raise ValueError(
                "birth_time must be in 12-hour format (e.g., '02:30 PM', '10:15 AM', '2:30 PM')"
            )

        return v.strip()

    class Config:
        json_schema_extra = {
            "example": {
                "name": "Jane Doe",
                "gender": "Female",
                "date_of_birth": "1995-08-20",
                "place_of_birth": "Mumbai, India",
                "place_birth_latitude": 19.0760,
                "place_birth_longitude": 72.8777,
                "birth_time": "02:30 PM"
            }
        }


class CompatibilityCompareRequest(BaseModel):
    """Request model for compatibility comparison"""
    current_user_id: str = Field(..., description="ID of the current user")
    matched_user_id: Optional[str] = Field(None, description="ID of the matched user (if registered)")
    matched_user_birth_data: Optional[MatchedUserBirthData] = Field(
        None, 
        description="Birth data of matched user (if not registered)"
    )
    
    @field_validator('matched_user_birth_data')
    @classmethod
    def validate_matched_user_data(cls, v, info):
        """Ensure either matched_user_id or matched_user_birth_data is provided"""
        matched_user_id = info.data.get('matched_user_id')
        
        # Either matched_user_id or matched_user_birth_data must be provided
        if not matched_user_id and not v:
            raise ValueError("Either matched_user_id or matched_user_birth_data must be provided")
        
        # Both cannot be provided at the same time
        if matched_user_id and v:
            raise ValueError("Provide either matched_user_id or matched_user_birth_data, not both")
        
        return v
    
    class Config:
        json_schema_extra = {
            "examples": [
                {
                    "summary": "Compare with registered user",
                    "value": {
                        "current_user_id": "507f1f77bcf86cd799439011",
                        "matched_user_id": "507f1f77bcf86cd799439012"
                    }
                },
                {
                    "summary": "Compare with birth data",
                    "value": {
                        "current_user_id": "507f1f77bcf86cd799439011",
                        "matched_user_birth_data": {
                            "name": "Jane Doe",
                            "gender": "Female",
                            "date_of_birth": "1995-08-20",
                            "place_of_birth": "Mumbai, India",
                            "place_birth_latitude": 19.0760,
                            "place_birth_longitude": 72.8777,
                            "birth_time": "02:30 PM"
                        }
                    }
                }
            ]
        }


class UserBasicInfo(BaseModel):
    """Basic user information for response"""
    profile_url: str = Field(default="", description="Profile picture URL")
    name: str = Field(..., description="User's name")
    gender: str = Field(default="", description="User's gender")
    date_of_birth: str = Field(..., description="Date of birth")
    birth_time: str = Field(..., description="Birth time")
    place_of_birth: str = Field(..., description="Place of birth")


class CompatibilityDimensions(BaseModel):
    """8 Dimensions of AI Compatibility"""
    energy_alignment: int = Field(..., ge=0, le=100, description="Energy Alignment score (0-100)")
    magnetic_connection: int = Field(..., ge=0, le=100, description="Magnetic Connection score (0-100)")
    cosmic_timing: int = Field(..., ge=0, le=100, description="Cosmic Timing score (0-100)")
    passion_intimacy: int = Field(..., ge=0, le=100, description="Passion & Intimacy score (0-100)")
    mind_harmony: int = Field(..., ge=0, le=100, description="Mind Harmony score (0-100)")
    life_rhythms: int = Field(..., ge=0, le=100, description="Life Rhythms score (0-100)")
    heart_sync: int = Field(..., ge=0, le=100, description="Heart Sync score (0-100)")
    wellness_vitality: int = Field(..., ge=0, le=100, description="Wellness & Vitality score (0-100)")


class CompatibilityCompareResponse(BaseModel):
    """Response model for compatibility comparison"""
    success: bool
    message: str
    current_user: UserBasicInfo
    matched_user: UserBasicInfo
    compatibility_dimensions: CompatibilityDimensions
    average_compatibility: float = Field(..., description="Average of all 8 dimensions")

    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "message": "Compatibility calculated successfully",
                "current_user": {
                    "profile_url": "https://example.com/profile1.jpg",
                    "name": "John Doe",
                    "gender": "Male",
                    "date_of_birth": "1990-05-15",
                    "birth_time": "10:30 AM",
                    "place_of_birth": "New York, USA"
                },
                "matched_user": {
                    "profile_url": "https://example.com/profile2.jpg",
                    "name": "Jane Doe",
                    "gender": "Female",
                    "date_of_birth": "1995-08-20",
                    "birth_time": "02:30 PM",
                    "place_of_birth": "Mumbai, India"
                },
                "compatibility_dimensions": {
                    "energy_alignment": 85,
                    "magnetic_connection": 78,
                    "cosmic_timing": 92,
                    "passion_intimacy": 88,
                    "mind_harmony": 75,
                    "life_rhythms": 82,
                    "heart_sync": 90,
                    "wellness_vitality": 80
                },
                "average_compatibility": 83.75
            }
        }


class SaveCompareMatchRequest(BaseModel):
    """Request model for saving compare match history"""
    success: bool
    message: str
    current_user: UserBasicInfo
    matched_user: UserBasicInfo
    compatibility_dimensions: CompatibilityDimensions
    average_compatibility: float = Field(..., description="Average of all 8 dimensions")
    is_purchase: bool = Field(..., description="Whether this comparison was purchased")

    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "message": "Compatibility calculated successfully",
                "current_user": {
                    "profile_url": "https://example.com/profile1.jpg",
                    "name": "John Doe",
                    "gender": "Male",
                    "date_of_birth": "1990-05-15",
                    "birth_time": "10:30 AM",
                    "place_of_birth": "New York, USA"
                },
                "matched_user": {
                    "profile_url": "https://example.com/profile2.jpg",
                    "name": "Jane Doe",
                    "gender": "Female",
                    "date_of_birth": "1995-08-20",
                    "birth_time": "02:30 PM",
                    "place_of_birth": "Mumbai, India"
                },
                "compatibility_dimensions": {
                    "energy_alignment": 85,
                    "magnetic_connection": 78,
                    "cosmic_timing": 92,
                    "passion_intimacy": 88,
                    "mind_harmony": 75,
                    "life_rhythms": 82,
                    "heart_sync": 90,
                    "wellness_vitality": 80
                },
                "average_compatibility": 83.75,
                "is_purchase": True
            }
        }


class SaveCompareMatchResponse(BaseModel):
    """Response model for saving compare match history"""
    status_code: int
    message: str
    compare_id: str = Field(..., description="ID of the saved comparison")
    created_at: str = Field(..., description="Timestamp when the comparison was saved")

    class Config:
        json_schema_extra = {
            "example": {
                "status_code": 200,
                "message": "Compare match saved successfully",
                "compare_id": "507f1f77bcf86cd799439011",
                "created_at": "2026-01-20T10:30:00Z"
            }
        }


class CompareMatchHistoryItem(BaseModel):
    """Single compare match history item"""
    compare_id: str = Field(..., description="ID of the comparison")
    current_user: UserBasicInfo
    matched_user: UserBasicInfo
    compatibility_dimensions: CompatibilityDimensions
    average_compatibility: float
    is_purchase: bool
    created_at: str

    class Config:
        json_schema_extra = {
            "example": {
                "compare_id": "507f1f77bcf86cd799439011",
                "current_user": {
                    "profile_url": "https://example.com/profile1.jpg",
                    "name": "John Doe",
                    "gender": "Male",
                    "date_of_birth": "1990-05-15",
                    "birth_time": "10:30 AM",
                    "place_of_birth": "New York, USA"
                },
                "matched_user": {
                    "profile_url": "https://example.com/profile2.jpg",
                    "name": "Jane Doe",
                    "gender": "Female",
                    "date_of_birth": "1995-08-20",
                    "birth_time": "02:30 PM",
                    "place_of_birth": "Mumbai, India"
                },
                "compatibility_dimensions": {
                    "energy_alignment": 85,
                    "magnetic_connection": 78,
                    "cosmic_timing": 92,
                    "passion_intimacy": 88,
                    "mind_harmony": 75,
                    "life_rhythms": 82,
                    "heart_sync": 90,
                    "wellness_vitality": 80
                },
                "average_compatibility": 83.75,
                "is_purchase": True,
                "created_at": "2026-01-20T10:30:00Z"
            }
        }


class GetCompareMatchHistoryResponse(BaseModel):
    """Response model for getting all compare match history"""
    status_code: int
    message: str
    total_count: int = Field(..., description="Total number of saved comparisons")
    data: list[CompareMatchHistoryItem] = Field(..., description="List of compare match history")

    class Config:
        json_schema_extra = {
            "example": {
                "status_code": 200,
                "message": "Compare match history retrieved successfully",
                "total_count": 2,
                "data": [
                    {
                        "compare_id": "507f1f77bcf86cd799439011",
                        "current_user": {
                            "profile_url": "https://example.com/profile1.jpg",
                            "name": "John Doe",
                            "gender": "Male",
                            "date_of_birth": "1990-05-15",
                            "birth_time": "10:30 AM",
                            "place_of_birth": "New York, USA"
                        },
                        "matched_user": {
                            "profile_url": "https://example.com/profile2.jpg",
                            "name": "Jane Doe",
                            "gender": "Female",
                            "date_of_birth": "1995-08-20",
                            "birth_time": "02:30 PM",
                            "place_of_birth": "Mumbai, India"
                        },
                        "compatibility_dimensions": {
                            "energy_alignment": 85,
                            "magnetic_connection": 78,
                            "cosmic_timing": 92,
                            "passion_intimacy": 88,
                            "mind_harmony": 75,
                            "life_rhythms": 82,
                            "heart_sync": 90,
                            "wellness_vitality": 80
                        },
                        "average_compatibility": 83.75,
                        "is_purchase": True,
                        "created_at": "2026-01-20T10:30:00Z"
                    }
                ]
            }
        }

