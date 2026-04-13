from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, EmailStr, Field
from bson import ObjectId


class PyObjectId(ObjectId):
    """Custom ObjectId type for Pydantic"""
    
    @classmethod
    def __get_validators__(cls):
        yield cls.validate
    
    @classmethod
    def validate(cls, v):
        if not ObjectId.is_valid(v):
            raise ValueError("Invalid ObjectId")
        return ObjectId(v)
    
    @classmethod
    def __get_pydantic_json_schema__(cls, field_schema):
        field_schema.update(type="string")


class UserModel(BaseModel):
    """User database model"""

    id: Optional[PyObjectId] = Field(default=None, alias="_id")
    email: EmailStr

    # Basic Profile Information
    name: Optional[str] = ""  # Full name (default to empty string)
    full_name: Optional[str] = ""  # Kept for backward compatibility (default to empty string)
    username: Optional[str] = ""  # Username (default to empty string)
    profile_picture: Optional[str] = ""  # Profile picture URL (default to empty string)
    gender: Optional[str] = ""  # Gender (default to empty string)
    dob: Optional[str] = ""  # Date of birth in YYYY-MM-DD format (default to empty string)
    date_of_birth: Optional[datetime] = None  # Kept for backward compatibility
    place_of_birth: Optional[str] = ""  # Place of birth (default to empty string)
    place_birth_latitude: Optional[float] = 0  # Latitude of birth place (default to 0)
    place_birth_longitude: Optional[float] = 0  # Longitude of birth place (default to 0)
    birth_time: Optional[str] = ""  # Birth time (default to empty string)
    height: Optional[str] = ""  # Height (default to empty string)
    bio: Optional[str] = ""  # Bio/description (default to empty string)
    reason_for_joining: Optional[str] = ""  # Reason for joining (default to empty string)

    # Preferences
    preferred_meeting_gender: List[str] = []  # List of preferred genders (default to empty list)
    preferred_distance_km: int = 0  # Preferred distance in km (default to 0)
    distance_anywhere: bool = False
    relationship_goal: List[str] = []

    # Interests and Values
    interests: List[str] = []
    values_in_person: List[str] = []

    # Lifestyle
    lifestyle: Optional[dict] = {}  # Contains drinking, smoking, workout, star_sign (default to empty dict)

    # Family
    family: Optional[dict] = {}  # Contains have_kids, want_kids (default to empty dict)

    # Photos
    photos_url: List[str] = []

    # Conversation
    preferred_opening: Optional[str] = ""  # Preferred conversation opener (default to empty string)

    # Location (kept for backward compatibility)
    location: Optional[dict] = None

    # New profile fields
    language: List[str] = []  # List of languages spoken (default to empty list)
    religion: Optional[str] = ""  # Religion (default to empty string)
    work: Optional[dict] = {}  # Contains work_role, company_name (default to empty dict)
    education: Optional[dict] = {}  # Contains college_name, passing_year (default to empty dict)
    current_location: Optional[dict] = {}  # Contains location, latitude, longitude (default to empty dict)
    how_much_profile_completed: int = Field(default=0, ge=0, le=100)  # Profile completion percentage
    boost_count: int = Field(default=0, ge=0)  # Number of profile boosts
    streak_count: int = Field(default=0, ge=0)  # Current streak count
    compliment_count: int = Field(default=5, ge=0)  # Number of compliments available (default: 5)
    continues_strike_count: int = Field(default=0, ge=0)  # Continuous strike count (default: 0)
    plan_details: Optional[dict] = {}  # Subscription plan details (default to empty dict)

    # Rewards & Gamification
    rewards_points: int = Field(default=0, ge=0)  # Total rewards points earned (default: 0)
    daily_streak_count: int = Field(default=0, ge=0)  # Current daily streak count (default: 0)
    last_streak_date: Optional[str] = None  # Last date user opened app (YYYY-MM-DD format)

    # Kundli (Horoscope) Data
    kundli: Optional[dict] = None  # Stores complete kundli data from API
    # Note: Kundli matches are now stored in separate 'kundli_matches' collection

    # QR Code
    user_qr_code_url: Optional[str] = None  # User's profile QR code URL (auto-generated on profile completion)

    # Authentication
    auth_provider: str  # "google", "apple", "email"
    provider_id: Optional[str] = None  # ID from OAuth provider
    hashed_password: Optional[str] = None  # Only for email auth

    # Device Management
    devices: List[dict] = []  # List of devices user is logged in from

    # Notification Settings
    notification_settings: List[dict] = []  # List of notification preferences

    # Account status
    is_active: bool = True
    is_verified: bool = False  # Deprecated: Use verified_status instead
    verified_status: str = "unverified"  # Verification status: "unverified", "process", "verified"
    is_premium: bool = False
    profile_completed: bool = False  # Track if user completed profile setup
    block_by_admin: bool = False  # Track if user is blocked by admin

    # Privacy Settings
    is_online_status_showing: bool = True  # Whether to show online status to other users (default: True)

    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    last_login: Optional[datetime] = None

    class Config:
        populate_by_name = True
        arbitrary_types_allowed = True
        json_encoders = {ObjectId: str}
        json_schema_extra = {
            "example": {
                "email": "user@example.com",
                "name": "John Doe",
                "username": "johndoe123",
                "auth_provider": "email",
                "gender": "male",
                "dob": "1995-06-15",
                "bio": "Looking for meaningful connections",
                "relationship_goal": ["long-term relationship"],
                "interests": ["hiking", "reading"],
                "language": ["English", "Hindi"],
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
                "lifestyle": {
                    "drinking": "Socially",
                    "smoking": "Never",
                    "workout": "Regularly",
                    "star_sign": "Gemini"
                },
                "how_much_profile_completed": 75,
                "boost_count": 3,
                "streak_count": 7,
                "compliment_count": 5,
                "continues_strike_count": 0
            }
        }

