from pydantic import BaseModel, EmailStr, Field, field_validator
from typing import Optional, List, Dict, Any
from datetime import datetime
import re
from app.schemas.app_configuration import AppConfigurationData


class UserBase(BaseModel):
    """Base user schema"""
    email: EmailStr
    full_name: Optional[str] = None


class UserCreate(UserBase):
    """User creation schema"""
    password: Optional[str] = None
    auth_provider: str = "email"


class WorkData(BaseModel):
    """Work information schema"""
    work_role: Optional[str] = Field(None, max_length=100, description="Job title or role")
    company_name: Optional[str] = Field(None, max_length=100, description="Company name")


class EducationData(BaseModel):
    """Education information schema"""
    college_name: Optional[str] = Field(None, max_length=200, description="College or university name")
    passing_year: Optional[str] = Field(None, description="Year of graduation (e.g., 2020)")

    @field_validator('passing_year')
    @classmethod
    def validate_passing_year(cls, v):
        if v is None:
            return v
        if not re.match(r'^\d{4}$', v):
            raise ValueError('Passing year must be a 4-digit year (e.g., 2020)')
        year = int(v)
        current_year = datetime.now().year
        if year < 1950 or year > current_year + 10:
            raise ValueError(f'Passing year must be between 1950 and {current_year + 10}')
        return v


class CurrentLocationData(BaseModel):
    """Current location schema"""
    location: Optional[str] = Field(None, max_length=200, description="Location name")
    latitude: Optional[float] = Field(None, ge=-90, le=90, description="Latitude")
    longitude: Optional[float] = Field(None, ge=-180, le=180, description="Longitude")


class PlanDetailsData(BaseModel):
    """Subscription plan details schema"""
    plan_name: Optional[str] = Field(None, description="Plan name")
    plan_type: Optional[str] = Field(None, description="Plan type (free/premium/gold)")
    start_date: Optional[str] = Field(None, description="Plan start date")
    end_date: Optional[str] = Field(None, description="Plan end date")
    is_active: Optional[bool] = Field(None, description="Whether plan is active")


class LifestyleData(BaseModel):
    """Lifestyle information schema"""
    drinking: Optional[str] = None
    smoking: Optional[str] = None
    workout: Optional[str] = None
    star_sign: Optional[str] = None


class FamilyData(BaseModel):
    """Family information schema"""
    have_kids: Optional[str] = None
    want_kids: Optional[str] = None


class UserUpdate(BaseModel):
    """
    User update schema - ALL fields are optional
    Only provided fields will be updated
    """
    # Basic Information
    name: Optional[str] = Field(None, max_length=100, description="Full name")
    username: Optional[str] = Field(None, max_length=50, description="Unique username")
    gender: Optional[str] = Field(None, description="Gender")
    dob: Optional[str] = Field(None, description="Date of birth (YYYY-MM-DD)")
    bio: Optional[str] = Field(None, max_length=500, description="User bio/description")
    language: Optional[List[str]] = Field(None, description="List of languages spoken")
    religion: Optional[str] = Field(None, max_length=50, description="Religion")
    height: Optional[str] = Field(None, max_length=20, description="Height")

    # Birth Details (for Kundli)
    place_of_birth: Optional[str] = Field(None, max_length=200, description="Place of birth")
    place_birth_latitude: Optional[float] = Field(None, ge=-90, le=90, description="Birth place latitude")
    place_birth_longitude: Optional[float] = Field(None, ge=-180, le=180, description="Birth place longitude")
    birth_time: Optional[str] = Field(None, description="Birth time (HH:MM AM/PM)")

    # Professional Information
    work: Optional[WorkData] = Field(None, description="Work information")
    education: Optional[EducationData] = Field(None, description="Education information")

    # Location
    current_location: Optional[CurrentLocationData] = Field(None, description="Current location")

    # Preferences
    reason_for_joining: Optional[str] = Field(None, max_length=500, description="Reason for joining")
    preferred_meeting_gender: Optional[List[str]] = Field(None, description="Preferred gender for matches")
    preferred_distance_km: Optional[int] = Field(None, ge=1, le=500, description="Preferred distance in km")
    distance_anywhere: Optional[bool] = Field(None, description="Match with people anywhere")
    relationship_goal: Optional[List[str]] = Field(None, description="Relationship goals")
    interests: Optional[List[str]] = Field(None, description="List of interests")
    values_in_person: Optional[List[str]] = Field(None, description="Values in a person")
    preferred_opening: Optional[str] = Field(None, max_length=200, description="Preferred conversation opener")

    # Lifestyle & Family
    lifestyle: Optional[LifestyleData] = Field(None, description="Lifestyle information")
    family: Optional[FamilyData] = Field(None, description="Family information")

    # Media
    photos_url: Optional[List[str]] = Field(None, max_length=6, description="List of photo URLs (max 6)")

    # Gamification
    boost_count: Optional[int] = Field(None, ge=0, description="Number of profile boosts")
    streak_count: Optional[int] = Field(None, ge=0, description="Current streak count")

    # Subscription
    plan_details: Optional[PlanDetailsData] = Field(None, description="Subscription plan details")

    # Privacy Settings
    is_online_status_showing: Optional[bool] = Field(None, description="Whether to show online status to other users")

    class Config:
        json_schema_extra = {
            "example": {
                # Basic Information
                "name": "John Doe",
                "username": "johndoe123",
                "gender": "male",
                "dob": "1995-06-15",
                "bio": "Adventure seeker and coffee enthusiast!",
                "language": ["English", "Hindi", "Gujarati"],
                "religion": "Hindu",
                "height": "5'10\"",

                # Birth Details
                "place_of_birth": "Mumbai, India",
                "place_birth_latitude": 19.0760,
                "place_birth_longitude": 72.8777,
                "birth_time": "10:30 AM",

                # Professional Information
                "work": {
                    "work_role": "Software Engineer",
                    "company_name": "Tech Corp"
                },
                "education": {
                    "college_name": "Stanford University",
                    "passing_year": "2020"
                },

                # Location
                "current_location": {
                    "location": "Memnagar, Ahmedabad",
                    "latitude": 23.0225,
                    "longitude": 72.5714
                },

                # Preferences
                "reason_for_joining": "Looking for meaningful connections",
                "preferred_meeting_gender": ["female"],
                "preferred_distance_km": 50,
                "distance_anywhere": False,
                "relationship_goal": ["long-term relationship", "marriage"],
                "interests": ["hiking", "reading", "travel", "photography"],
                "values_in_person": ["honesty", "kindness", "humor"],
                "preferred_opening": "Ask me about my recent trip!",

                # Lifestyle & Family
                "lifestyle": {
                    "drinking": "Socially",
                    "smoking": "Never",
                    "workout": "Regularly",
                    "star_sign": "Gemini"
                },
                "family": {
                    "have_kids": "Don't have kids",
                    "want_kids": "Want kids someday"
                },

                # Media
                "photos_url": [
                    "https://example.com/photo1.jpg",
                    "https://example.com/photo2.jpg",
                    "https://example.com/photo3.jpg"
                ],

                # Gamification
                "boost_count": 5,
                "streak_count": 7,

                # Subscription
                "plan_details": {
                    "plan_name": "Premium Monthly",
                    "plan_type": "premium",
                    "start_date": "2024-01-01",
                    "end_date": "2024-02-01",
                    "is_active": True
                }
            }
        }


class UserFullResponse(BaseModel):
    """Full user response schema with status code and message"""
    status_code: int
    message: str
    user: Dict[str, Any]
    app_configuration: Optional[AppConfigurationData] = None

    class Config:
        json_schema_extra = {
            "example": {
                "status_code": 200,
                "message": "User profile retrieved successfully",
                "user": {
                    "_id": "507f1f77bcf86cd799439011",
                    "email": "user@example.com",
                    "name": "John Doe",
                    "username": "johndoe123",
                    "gender": "male",
                    "dob": "1995-06-15",
                    "bio": "Adventure seeker and coffee enthusiast!",
                    "language": ["English", "Hindi", "Gujarati"],
                    "religion": "Hindu",
                    "height": "5'10\"",
                    "place_of_birth": "Mumbai, India",
                    "place_birth_latitude": 19.0760,
                    "place_birth_longitude": 72.8777,
                    "birth_time": "10:30 AM",
                    "work": {
                        "work_role": "Software Engineer",
                        "company_name": "Tech Corp"
                    },
                    "education": {
                        "college_name": "Stanford University",
                        "passing_year": "2020"
                    },
                    "current_location": {
                        "location": "Memnagar, Ahmedabad",
                        "latitude": 23.0225,
                        "longitude": 72.5714
                    },
                    "reason_for_joining": "Looking for meaningful connections",
                    "preferred_meeting_gender": ["female"],
                    "preferred_distance_km": 50,
                    "distance_anywhere": False,
                    "relationship_goal": ["long-term relationship"],
                    "interests": ["hiking", "reading", "travel"],
                    "values_in_person": ["honesty", "kindness"],
                    "preferred_opening": "Ask me about my recent trip!",
                    "lifestyle": {
                        "drinking": "Socially",
                        "smoking": "Never",
                        "workout": "Regularly",
                        "star_sign": "Gemini"
                    },
                    "family": {
                        "have_kids": "Don't have kids",
                        "want_kids": "Want kids someday"
                    },
                    "photos_url": [
                        "https://example.com/photo1.jpg",
                        "https://example.com/photo2.jpg"
                    ],
                    "boost_count": 3,
                    "streak_count": 7,
                    "plan_details": {
                        "plan_name": "Premium Monthly",
                        "plan_type": "premium",
                        "start_date": "2024-01-01",
                        "end_date": "2024-02-01",
                        "is_active": True
                    },
                    "how_much_profile_completed": 85,
                    "auth_provider": "google",
                    "is_active": True,
                    "is_verified": True,
                    "is_premium": False,
                    "profile_completed": True,
                    "created_at": "2024-01-01T00:00:00",
                    "updated_at": "2024-01-15T10:30:00",
                    "last_login": "2024-01-15T09:00:00"
                },
                "app_configuration": {
                    "app_current_version": "1.0.0",
                    "last_supported_version": "0.9.0",
                    "maintenance": False,
                    "maintenance_message": None
                }
            }
        }


class UserUpdateResponse(BaseModel):
    """User update response schema"""
    status_code: int
    message: str
    user: Dict[str, Any]

    class Config:
        json_schema_extra = {
            "example": {
                "status_code": 200,
                "message": "User profile updated successfully",
                "user": {
                    "_id": "507f1f77bcf86cd799439011",
                    "email": "user@example.com",
                    "name": "John Doe",
                    "username": "johndoe123",
                    "bio": "Updated bio!",
                    "language": ["English", "Hindi"],
                    "work": {
                        "work_role": "Senior Engineer",
                        "company_name": "Tech Corp"
                    },
                    "how_much_profile_completed": 90,
                    # ... all other fields
                }
            }
        }


class UserResponse(BaseModel):
    """User response schema"""
    id: str = Field(..., alias="_id")
    email: EmailStr
    full_name: Optional[str] = None
    profile_picture: Optional[str] = None
    date_of_birth: Optional[datetime] = None
    gender: Optional[str] = None
    bio: Optional[str] = None
    interests: List[str] = []
    location: Optional[dict] = None
    auth_provider: str
    is_active: bool
    is_verified: bool
    is_premium: bool
    block_by_admin: bool = False
    created_at: datetime
    last_login: Optional[datetime] = None

    class Config:
        populate_by_name = True
        json_schema_extra = {
            "example": {
                "_id": "507f1f77bcf86cd799439011",
                "email": "user@example.com",
                "full_name": "John Doe",
                "auth_provider": "google",
                "is_active": True,
                "is_verified": True,
                "is_premium": False,
                "block_by_admin": False,
                "created_at": "2024-01-01T00:00:00"
            }
        }


class UserProfileResponse(BaseModel):
    """User profile response schema"""
    id: str = Field(..., alias="_id")
    email: EmailStr
    full_name: Optional[str] = None
    profile_picture: Optional[str] = None
    date_of_birth: Optional[datetime] = None
    gender: Optional[str] = None
    bio: Optional[str] = None
    interests: List[str] = []
    is_premium: bool

    class Config:
        populate_by_name = True


class DeleteAccountRequest(BaseModel):
    """Request schema for deleting user account"""
    reason: str = Field(
        ...,
        min_length=1,
        max_length=500,
        description="Reason for deleting the account"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "reason": "Found a partner outside the app"
            }
        }


class DeleteAccountResponse(BaseModel):
    """Response schema for account deletion"""
    success: bool
    message: str
    deleted_at: str

    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "message": "Account deleted successfully",
                "deleted_at": "2025-12-08T12:30:00"
            }
        }

