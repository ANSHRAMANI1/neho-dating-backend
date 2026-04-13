from pydantic_settings import BaseSettings
from typing import List, Optional, Literal


class Settings(BaseSettings):
    """Application settings"""

    # Application
    APP_NAME: str = "Neho Dating App"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True
    ALLOWED_ORIGINS: str = "http://localhost:3000,http://localhost:8000"

    # Environment (development, staging, production)
    ENVIRONMENT: Literal["development", "staging", "production"] = "development"

    # MongoDB
    MONGODB_URL: str
    MONGODB_DB_NAME: str

    # JWT
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 10080  # 7 days (7 * 24 * 60 = 10080 minutes)
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Firebase Authentication
    # Firebase Admin SDK credentials are loaded from the JSON file in project root
    # Place your Firebase Admin SDK JSON file (e.g., neho-dating-firebase-adminsdk-*.json) in the project root
    # No additional environment variables needed for Firebase Authentication

    # Email/SMTP Settings
    SMTP_HOST: str = "email-smtp.ca-central-1.amazonaws.com"
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = "developer-user"  # AWS SES SMTP username (get from SES console)
    SMTP_PASSWORD: str = "Nehodating@#2025"  # AWS SES SMTP password (get from SES console)
    SMTP_FROM_EMAIL: str = "noreply@nehodating.com"
    SMTP_FROM_NAME: str = "Neho Dating App"
    EMAIL_ENABLED: bool = False  # Set to True when SMTP credentials are configured

    # AWS S3 Settings
    AWS_ACCESS_KEY_ID: str
    AWS_SECRET_ACCESS_KEY: str
    AWS_REGION: str = "ca-central-1"
    S3_BUCKET_NAME: str = "nehodating-uploads-prod"
    S3_UPLOAD_FOLDER: str = "uploads"
    MAX_FILE_SIZE_MB: int = 10  # Maximum file size in MB

    # Anthropic AI Settings
    ANTHROPIC_API_KEY: str

    # OpenAI Settings
    OPENAI_API_KEY: Optional[str] = None

    # Google Gemini AI Settings
    GEMINI_API_KEY: str

    # Redis Settings (optional - for caching)
    REDIS_HOST: str = "15.157.14.107"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0
    REDIS_PASSWORD: Optional[str] = "StrongRedisPassword@123"

    # Firebase Cloud Messaging (FCM) Settings
    FCM_SERVER_KEY: Optional[str] = None  # Firebase Server Key for push notifications

    # Agora RTC Settings (for voice and video calls)
    AGORA_APP_ID: Optional[str] = None
    AGORA_APP_CERTIFICATE: Optional[str] = None

    @property
    def cors_origins(self) -> List[str]:
        """Parse CORS origins from comma-separated string"""
        return [origin.strip() for origin in self.ALLOWED_ORIGINS.split(",")]

    @property
    def is_production(self) -> bool:
        """Check if running in production environment"""
        return self.ENVIRONMENT == "production"

    @property
    def is_development(self) -> bool:
        """Check if running in development environment"""
        return self.ENVIRONMENT == "development"

    @property
    def mongodb_read_preference(self) -> str:
        """
        Get MongoDB read preference based on environment

        - Development: 'nearest' (read from nearest replica, faster for dev)
        - Production: 'primary' (read from primary, ensures consistency)
        """
        if self.is_production:
            return "primary"
        else:
            return "nearest"

    class Config:
        env_file = ".env"
        case_sensitive = True

settings = Settings()

