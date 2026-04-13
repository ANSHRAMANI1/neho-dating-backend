from pydantic import BaseModel, Field, field_validator
from typing import Optional, List, Dict, Any
from datetime import datetime
import re
from app.schemas.app_configuration import AppConfigurationData


class LifestyleData(BaseModel):
    """Lifestyle information schema"""
    drinking: Optional[str] = None
    smoking: Optional[str] = None
    workout: Optional[str] = None
    star_sign: Optional[str] = None

    class Config:
        json_schema_extra = {
            "example": {
                "drinking": "Yes, I drink",
                "smoking": "I smoke sometimes",
                "workout": "Everyday",
                "star_sign": "Sagittarius"
            }
        }


class FamilyData(BaseModel):
    """Family information schema"""
    have_kids: Optional[str] = None
    want_kids: Optional[str] = None

    class Config:
        json_schema_extra = {
            "example": {
                "have_kids": "Don't have kids",
                "want_kids": "Don't want kids"
            }
        }


class WorkData(BaseModel):
    """Work information schema"""
    work_role: Optional[str] = Field(None, max_length=100, description="Job title or role")
    company_name: Optional[str] = Field(None, max_length=100, description="Company name")

    class Config:
        json_schema_extra = {
            "example": {
                "work_role": "Software Engineer",
                "company_name": "Tech Corp"
            }
        }


class EducationData(BaseModel):
    """Education information schema"""
    college_name: Optional[str] = Field(None, max_length=200, description="College or university name")
    passing_year: Optional[str] = Field(None, description="Year of graduation (e.g., 2020)")

    @field_validator('passing_year')
    @classmethod
    def validate_passing_year(cls, v):
        """Validate passing year format"""
        if v is None:
            return v
        # Check if it's a valid year (4 digits)
        if not re.match(r'^\d{4}$', v):
            raise ValueError('Passing year must be a 4-digit year (e.g., 2020)')
        year = int(v)
        current_year = datetime.now().year
        if year < 1950 or year > current_year + 10:
            raise ValueError(f'Passing year must be between 1950 and {current_year + 10}')
        return v

    class Config:
        json_schema_extra = {
            "example": {
                "college_name": "Stanford University",
                "passing_year": "2020"
            }
        }


class CurrentLocationData(BaseModel):
    """Current location information schema"""
    location: Optional[str] = Field(None, max_length=200, description="Location address (e.g., Memnagar, Ahmedabad)")
    latitude: Optional[float] = Field(None, ge=-90, le=90, description="Latitude (-90 to 90)")
    longitude: Optional[float] = Field(None, ge=-180, le=180, description="Longitude (-180 to 180)")

    class Config:
        json_schema_extra = {
            "example": {
                "location": "Memnagar, Ahmedabad",
                "latitude": 23.0225,
                "longitude": 72.5714
            }
        }


class PlanDetailsData(BaseModel):
    """Plan/subscription details schema"""
    plan_name: Optional[str] = Field(None, description="Name of the subscription plan")
    plan_type: Optional[str] = Field(None, description="Type of plan (e.g., free, premium, gold)")
    start_date: Optional[str] = Field(None, description="Plan start date (YYYY-MM-DD)")
    end_date: Optional[str] = Field(None, description="Plan end date (YYYY-MM-DD)")
    is_active: Optional[bool] = Field(None, description="Whether the plan is currently active")

    class Config:
        json_schema_extra = {
            "example": {
                "plan_name": "Premium Monthly",
                "plan_type": "premium",
                "start_date": "2024-01-01",
                "end_date": "2024-02-01",
                "is_active": True
            }
        }


class CompleteProfileRequest(BaseModel):
    """Complete user profile request schema"""
    name: str = Field(..., min_length=1, max_length=100)
    username: str = Field(..., min_length=3, max_length=30)
    gender: str
    dob: str  # Format: YYYY-MM-DD
    place_of_birth: Optional[str] = None
    place_birth_latitude: Optional[float] = Field(None, ge=-90, le=90, description="Latitude of birth place (-90 to 90)")
    place_birth_longitude: Optional[float] = Field(None, ge=-180, le=180, description="Longitude of birth place (-180 to 180)")
    birth_time: Optional[str] = None  # Format: HH:MM AM/PM
    reason_for_joining: Optional[str] = None
    preferred_meeting_gender: List[str] = Field(default_factory=list, description="List of preferred genders: 'male', 'female', 'nonBinary'")
    preferred_distance_km: Optional[int] = Field(default=50, ge=1, le=500)
    distance_anywhere: bool = False
    relationship_goal: List[str] = []
    height: Optional[str] = None
    interests: List[str] = []
    values_in_person: List[str] = []
    lifestyle: Optional[LifestyleData] = None
    family: Optional[FamilyData] = None
    photos_url: List[str] = []
    preferred_opening: Optional[str] = None

    # New optional fields
    language: Optional[List[str]] = Field(default=None, description="List of languages spoken")
    bio: Optional[str] = Field(None, max_length=500, description="User bio/description")
    religion: Optional[str] = Field(None, max_length=50, description="Religion")
    work: Optional[WorkData] = Field(None, description="Work information")
    education: Optional[EducationData] = Field(None, description="Education information")
    current_location: Optional[CurrentLocationData] = Field(None, description="Current location")
    boost_count: Optional[int] = Field(default=0, ge=0, description="Number of profile boosts available")
    streak_count: Optional[int] = Field(default=0, ge=0, description="Current streak count")
    plan_details: Optional[PlanDetailsData] = Field(None, description="Subscription plan details")
    
    @field_validator('username')
    @classmethod
    def validate_username(cls, v):
        """Validate username format"""
        if not re.match(r'^[a-zA-Z0-9_]+$', v):
            raise ValueError('Username can only contain letters, numbers, and underscores')
        return v.lower()
    
    @field_validator('dob')
    @classmethod
    def validate_dob(cls, v):
        """Validate date of birth format and age"""
        try:
            dob_date = datetime.strptime(v, '%Y-%m-%d')
            age = (datetime.now() - dob_date).days / 365.25
            if age < 18:
                raise ValueError('You must be at least 18 years old')
            if age > 100:
                raise ValueError('Invalid date of birth')
            return v
        except ValueError as e:
            if 'does not match format' in str(e):
                raise ValueError('Date of birth must be in YYYY-MM-DD format')
            raise e
    
    @field_validator('birth_time')
    @classmethod
    def validate_birth_time(cls, v):
        """Validate birth time format"""
        if v is None:
            return v
        # Check format HH:MM AM/PM
        if not re.match(r'^(0?[1-9]|1[0-2]):[0-5][0-9]\s?(AM|PM|am|pm)$', v):
            raise ValueError('Birth time must be in format HH:MM AM/PM (e.g., 09:30 AM)')
        return v
    
    @field_validator('photos_url')
    @classmethod
    def validate_photos(cls, v):
        """Validate photos list"""
        if len(v) > 6:
            raise ValueError('Maximum 6 photos allowed')
        return v
    
    class Config:
        json_schema_extra = {
            "example": {
                "name": "John Doe",
                "username": "johndoe123",
                "gender": "male",
                "dob": "1995-06-15",
                "place_of_birth": "New York, USA",
                "place_birth_latitude": 40.7128,
                "place_birth_longitude": -74.0060,
                "birth_time": "09:30 AM",
                "reason_for_joining": "Looking for meaningful connections",
                "preferred_meeting_gender": ["female", "male"],
                "preferred_distance_km": 50,
                "distance_anywhere": False,
                "relationship_goal": ["long-term relationship", "marriage"],
                "height": "5'10\"",
                "interests": ["hiking", "reading", "travel", "cooking"],
                "values_in_person": ["honesty", "kindness", "humor", "ambition"],
                "lifestyle": {
                    "drinking": "Yes, I drink",
                    "smoking": "I smoke sometimes",
                    "workout": "Everyday",
                    "star_sign": "Sagittarius"
                },
                "family": {
                    "have_kids": "Don't have kids",
                    "want_kids": "Don't want kids"
                },
                "photos_url": [
                    "https://example.com/photo1.jpg",
                    "https://example.com/photo2.jpg"
                ],
                "preferred_opening": "Tell me about your favorite travel destination!",
                "language": ["English", "Hindi", "Gujarati"],
                "bio": "Adventure seeker and coffee enthusiast. Love exploring new places and meeting interesting people.",
                "religion": "Hindu",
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
                "boost_count": 3,
                "streak_count": 7,
                "plan_details": {
                    "plan_name": "Premium Monthly",
                    "plan_type": "premium",
                    "start_date": "2024-01-01",
                    "end_date": "2024-02-01",
                    "is_active": True
                }
            }
        }


class ProfileCompletionResponse(BaseModel):
    """Profile completion response schema"""
    message: str
    profile_completed: bool
    user: dict

    class Config:
        json_schema_extra = {
            "example": {
                "message": "Profile completed successfully",
                "profile_completed": True,
                "user": {
                    "_id": "507f1f77bcf86cd799439011",
                    "email": "user@example.com",
                    "name": "John Doe",
                    "username": "johndoe123"
                }
            }
        }


class UserProfileFullResponse(BaseModel):
    """Full user profile response schema (excludes kundli)"""
    status_code: int
    message: str
    user: dict
    app_configuration: Optional[AppConfigurationData] = None

    class Config:
        json_schema_extra = {
            "example": {
                "status_code": 200,
                "message": "Profile retrieved successfully",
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
                    "last_supported_version": "1.0.0",
                    "maintenance": False,
                    "maintenance_message": None
                }
            }
        }


class ProfileUpdateResponse(BaseModel):
    """Profile update response schema"""
    status_code: int
    message: str
    user: dict

    class Config:
        json_schema_extra = {
            "example": {
                "status_code": 200,
                "message": "Profile updated successfully",
                "user": {
                    "_id": "507f1f77bcf86cd799439011",
                    "email": "user@example.com",
                    "name": "John Doe Updated",
                    "username": "johndoe_updated",
                    "gender": "male",
                    "dob": "1995-06-15",
                    "bio": "Updated bio - Adventure seeker and coffee enthusiast!",
                    "language": ["English", "Spanish", "French"],
                    "religion": "Christian",
                    "height": "6'0\"",
                    "place_of_birth": "Mumbai, India",
                    "place_birth_latitude": 19.0760,
                    "place_birth_longitude": 72.8777,
                    "birth_time": "10:30 AM",
                    "work": {
                        "work_role": "Senior Software Engineer",
                        "company_name": "Google"
                    },
                    "education": {
                        "college_name": "MIT",
                        "passing_year": "2018"
                    },
                    "current_location": {
                        "location": "Satellite, Ahmedabad",
                        "latitude": 23.0258,
                        "longitude": 72.5873
                    },
                    "reason_for_joining": "Looking for meaningful connections",
                    "preferred_meeting_gender": ["female"],
                    "preferred_distance_km": 50,
                    "distance_anywhere": False,
                    "relationship_goal": ["long-term relationship", "marriage"],
                    "interests": ["hiking", "reading", "travel", "photography"],
                    "values_in_person": ["honesty", "kindness", "humor"],
                    "preferred_opening": "Ask me about my recent trip!",
                    "lifestyle": {
                        "drinking": "Socially",
                        "smoking": "Never",
                        "workout": "3-4 times a week",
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
                    "boost_count": 5,
                    "streak_count": 15,
                    "plan_details": {
                        "plan_name": "Premium Monthly",
                        "plan_type": "premium",
                        "start_date": "2024-01-01",
                        "end_date": "2024-02-01",
                        "is_active": True
                    },
                    "how_much_profile_completed": 92,
                    "kundli": {},
                    "auth_provider": "google",
                    "is_active": True,
                    "is_verified": True,
                    "is_premium": False,
                    "profile_completed": True,
                    "created_at": "2024-01-01T00:00:00",
                    "updated_at": "2024-01-15T10:30:00",
                    "last_login": "2024-01-15T09:00:00"
                }
            }
        }


class UpdateProfileRequest(BaseModel):
    """Update user profile request schema (all fields optional)"""
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    username: Optional[str] = Field(None, min_length=3, max_length=30)
    gender: Optional[str] = None
    dob: Optional[str] = None
    place_of_birth: Optional[str] = None
    place_birth_latitude: Optional[float] = Field(None, ge=-90, le=90, description="Latitude of birth place (-90 to 90)")
    place_birth_longitude: Optional[float] = Field(None, ge=-180, le=180, description="Longitude of birth place (-180 to 180)")
    birth_time: Optional[str] = None
    reason_for_joining: Optional[str] = None
    preferred_meeting_gender: Optional[List[str]] = None
    preferred_distance_km: Optional[int] = Field(None, ge=1, le=500)
    distance_anywhere: Optional[bool] = None
    relationship_goal: Optional[List[str]] = None
    height: Optional[str] = None
    interests: Optional[List[str]] = None
    values_in_person: Optional[List[str]] = None
    lifestyle: Optional[LifestyleData] = None
    family: Optional[FamilyData] = None
    photos_url: Optional[List[str]] = None
    preferred_opening: Optional[str] = None
    profile_completed: Optional[bool] = None

    # New optional fields
    language: Optional[List[str]] = Field(None, description="List of languages spoken")
    bio: Optional[str] = Field(None, max_length=500, description="User bio/description")
    religion: Optional[str] = Field(None, max_length=50, description="Religion")
    work: Optional[WorkData] = Field(None, description="Work information")
    education: Optional[EducationData] = Field(None, description="Education information")
    current_location: Optional[CurrentLocationData] = Field(None, description="Current location")
    boost_count: Optional[int] = Field(None, ge=0, description="Number of profile boosts available")
    streak_count: Optional[int] = Field(None, ge=0, description="Current streak count")
    plan_details: Optional[PlanDetailsData] = Field(None, description="Subscription plan details")

    @field_validator('username')
    @classmethod
    def validate_username(cls, v):
        """Validate username format"""
        if v is None:
            return v
        if not re.match(r'^[a-zA-Z0-9_]+$', v):
            raise ValueError('Username can only contain letters, numbers, and underscores')
        return v.lower()


    class Config:
        json_schema_extra = {
            "example": {
                # Basic Information
                "name": "John Doe Updated",
                "username": "johndoe_updated",
                "gender": "male",
                "dob": "1995-06-15",
                "bio": "Updated bio - Adventure seeker and coffee enthusiast. Love exploring new places!",
                "language": ["English", "Spanish", "French"],
                "religion": "Christian",
                "height": "6'0\"",

                # Birth Details (for Kundli)
                "place_of_birth": "Mumbai, India",
                "place_birth_latitude": 19.0760,
                "place_birth_longitude": 72.8777,
                "birth_time": "10:30 AM",

                # Professional Information
                "work": {
                    "work_role": "Senior Software Engineer",
                    "company_name": "Google"
                },
                "education": {
                    "college_name": "MIT",
                    "passing_year": "2018"
                },

                # Location
                "current_location": {
                    "location": "Satellite, Ahmedabad",
                    "latitude": 23.0258,
                    "longitude": 72.5873
                },

                # Preferences
                "reason_for_joining": "Looking for meaningful connections",
                "preferred_meeting_gender": ["female"],
                "preferred_distance_km": 50,
                "distance_anywhere": False,
                "relationship_goal": ["long-term relationship", "marriage"],
                "interests": ["hiking", "reading", "travel", "photography", "cooking"],
                "values_in_person": ["honesty", "kindness", "humor"],
                "preferred_opening": "Ask me about my recent trip to Japan!",

                # Lifestyle & Family
                "lifestyle": {
                    "drinking": "Socially",
                    "smoking": "Never",
                    "workout": "3-4 times a week",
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
                "streak_count": 15,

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

