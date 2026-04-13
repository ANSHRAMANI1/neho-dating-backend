from datetime import datetime
from typing import Optional, Dict, Any, Tuple
from motor.motor_asyncio import AsyncIOMotorDatabase
from bson import ObjectId
from app.models.user import UserModel
from app.core.security import create_access_token, create_refresh_token, verify_token, verify_password, hash_password
from app.schemas.auth import TokenResponse, AuthResponse
from app.core.redis_client import redis_client
from app.utils.notification_defaults import get_default_notification_settings
import json


def prepare_user_for_cache(user: Dict[str, Any]) -> Dict[str, Any]:
    """
    Prepare user document for Redis cache
    Handles ObjectId and datetime conversion to JSON-serializable types
    """
    def convert_value(val):
        """Recursively convert datetime and ObjectId to JSON-serializable types"""
        if isinstance(val, datetime):
            return val.isoformat()
        elif isinstance(val, ObjectId):
            return str(val)
        elif isinstance(val, dict):
            return {k: convert_value(v) for k, v in val.items()}
        elif isinstance(val, list):
            return [convert_value(item) for item in val]
        else:
            return val

    user_copy = {}
    for key, value in user.items():
        user_copy[key] = convert_value(value)

    return user_copy


def restore_user_from_cache(cached_user: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """
    Restore user document from Redis cache
    Converts ISO format strings back to datetime objects
    """
    if not cached_user or cached_user == "null":
        return None

    def convert_value(val):
        """Recursively convert ISO strings back to datetime"""
        if isinstance(val, str):
            # Try to parse as datetime
            try:
                # Check if it looks like an ISO datetime string
                if 'T' in val or val.count('-') >= 2:
                    return datetime.fromisoformat(val)
            except (ValueError, TypeError):
                pass
            return val
        elif isinstance(val, dict):
            return {k: convert_value(v) for k, v in val.items()}
        elif isinstance(val, list):
            return [convert_value(item) for item in val]
        else:
            return val

    # Convert ISO format strings back to datetime objects for common fields
    datetime_fields = ["created_at", "updated_at", "last_login", "date_of_birth"]
    for field in datetime_fields:
        if field in cached_user and isinstance(cached_user[field], str):
            try:
                cached_user[field] = datetime.fromisoformat(cached_user[field])
            except (ValueError, TypeError):
                pass

    return cached_user


def get_default_user_fields() -> Dict[str, Any]:
    """
    Get default values for all user fields
    This ensures consistent initialization across all user creation points

    Returns:
        Dict with all default field values
    """
    return {
        # List fields - must be empty lists, not None
        "language": [],
        "relationship_goal": [],
        "interests": [],
        "values_in_person": [],
        "photos_url": [],
        "devices": [],
        "preferred_meeting_gender": [],
        "notification_settings": get_default_notification_settings(),

        # Integer fields with defaults
        "how_much_profile_completed": 0,
        "boost_count": 0,
        "streak_count": 0,
        "compliment_count": 5,
        "continues_strike_count": 0,
        "preferred_distance_km": 0,
        "rewards_points": 0,
        "daily_streak_count": 0,

        # Boolean fields with defaults
        "distance_anywhere": False,
        "is_active": True,
        "is_verified": False,  # Deprecated: Use verified_status instead
        "is_premium": False,
        "profile_completed": False,
        "block_by_admin": False,

        # Verification status field
        "verified_status": "unverified",  # Possible values: "unverified", "process", "verified"

        # String fields - default to empty string instead of None
        "name": "",
        "full_name": "",
        "username": "",
        "profile_picture": "",
        "gender": "",
        "dob": "",
        "place_of_birth": "",
        "birth_time": "",
        "height": "",
        "bio": "",
        "reason_for_joining": "",
        "religion": "",
        "preferred_opening": "",

        # Object/Dict fields - default to empty dict
        "work": {},
        "education": {},
        "current_location": {},
        "plan_details": {},
        "lifestyle": {},
        "family": {},

        # Float fields with defaults
        "place_birth_latitude": 0,
        "place_birth_longitude": 0,

        # Special fields - default to None
        "location": None,  # Kept for backward compatibility
        "kundli": None,
        "date_of_birth": None,  # datetime field
        "provider_id": None,
        "hashed_password": None,
        "last_login": None,
        "last_streak_date": None,

        # Timestamps (will be set by UserModel)
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow(),
    }


class AuthService:
    """Authentication service"""
    
    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db
        self.users_collection = db.users
    
    async def get_user_by_email(self, email: str, include_inactive: bool = True) -> Optional[Dict[str, Any]]:
        """
        Get user by email with Redis caching

        Args:
            email: User email
            include_inactive: If False, only returns active users (excludes soft-deleted)

        Returns:
            User document or None
        """
        import time
        import logging
        logger = logging.getLogger(__name__)

        query = {"email": email}

        if not include_inactive:
            query["is_active"] = True

        t2 = time.time()
        user = await self.users_collection.find_one(query)
        db_time = (time.time() - t2) * 1000
        logger.info(f"      📊 MongoDB query time: {db_time:.2f}ms")

        return user
    
    async def get_user_by_id(self, user_id: str, bypass_cache: bool = False) -> Optional[Dict[str, Any]]:
        """
        Get user by ID with optional Redis caching

        Args:
            user_id: User ID to fetch
            bypass_cache: If True, skip cache and fetch directly from database (default: False)

        Returns:
            User document or None
        """
        try:
            # If bypass_cache is True, skip cache and fetch directly from database
            if bypass_cache:
                user = await self.users_collection.find_one({"_id": ObjectId(user_id)})
                return user

            # Try to get from cache first
            cache_key = f"user:{user_id}"
            cached_user = await redis_client.get(cache_key)

            if cached_user:
                user_data = restore_user_from_cache(cached_user)
                # Convert _id back to ObjectId
                if user_data and "_id" in user_data:
                    user_data["_id"] = ObjectId(user_data["_id"])
                return user_data

            # If not in cache, query database
            user = await self.users_collection.find_one({"_id": ObjectId(user_id)})

            # Cache the result (5 minutes TTL)
            if user:
                await redis_client.set(cache_key, prepare_user_for_cache(user), expire=300)

            return user
        except Exception:
            return None
    
    async def get_user_by_provider_id(self, provider: str, provider_id: str, include_inactive: bool = True) -> Optional[Dict[str, Any]]:
        """
        Get user by OAuth provider ID

        Args:
            provider: OAuth provider (google, apple)
            provider_id: Provider's user ID
            include_inactive: If False, only returns active users (excludes soft-deleted)

        Returns:
            User document or None
        """
        query = {
            "auth_provider": provider,
            "provider_id": provider_id
        }

        if not include_inactive:
            query["is_active"] = True

        user = await self.users_collection.find_one(query)
        return user
    
    async def create_user(self, user_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Create a new user with all fields properly initialized

        Args:
            user_data: User data to create (will be merged with defaults)

        Returns:
            Created user document
        """
        # Start with default values for all fields
        complete_user_data = get_default_user_fields()

        # Merge with provided user data (provided values override defaults)
        complete_user_data.update(user_data)

        # Create user model and validate
        user_model = UserModel(**complete_user_data)
        user_dict = user_model.model_dump(by_alias=True, exclude={"id"})

        result = await self.users_collection.insert_one(user_dict)
        user_dict["_id"] = result.inserted_id

        return user_dict
    
    async def update_user(self, user_id: str, update_data: Dict[str, Any], return_document: bool = True) -> Optional[Dict[str, Any]]:
        """
        Update user data and invalidate cache

        Args:
            user_id: User ID to update
            update_data: Data to update
            return_document: If True, returns updated document (slower). If False, returns None (faster)
        """
        import time
        import logging
        logger = logging.getLogger(__name__)

        start = time.time()
        update_data["updated_at"] = datetime.utcnow()

        t1 = time.time()

        if return_document:
            # Slower: fetch updated document (needed when you need the updated data)
            result = await self.users_collection.find_one_and_update(
                {"_id": ObjectId(user_id)},
                {"$set": update_data},
                return_document=True
            )
            db_time = (time.time() - t1) * 1000
            logger.info(f"      📊 MongoDB update+fetch time: {db_time:.2f}ms")
        else:
            # Faster: just update without fetching (50-100x faster!)
            await self.users_collection.update_one(
                {"_id": ObjectId(user_id)},
                {"$set": update_data}
            )
            result = None
            db_time = (time.time() - t1) * 1000
            logger.info(f"      📊 MongoDB update time (no fetch): {db_time:.2f}ms")

        # Invalidate cache
        t2 = time.time()
        await self._invalidate_user_cache(user_id, None)
        cache_time = (time.time() - t2) * 1000
        logger.info(f"      🗑️  Cache invalidation time: {cache_time:.2f}ms")

        total_time = (time.time() - start) * 1000
        logger.info(f"      ⏱️  update_user total: {total_time:.2f}ms")

        return result

    async def _invalidate_user_cache(self, user_id: str, email: Optional[str] = None):
        """Invalidate all cache entries for a user (optimized with parallel deletes)"""
        import asyncio

        # Collect all cache keys to delete
        keys_to_delete = [f"user:{user_id}"]

        # Add email cache keys if email is provided
        if email:
            keys_to_delete.append(f"user:email:{email}:inactive:True")
            keys_to_delete.append(f"user:email:{email}:inactive:False")

        # Delete all keys in parallel (much faster than sequential!)
        await asyncio.gather(
            *[redis_client.delete(key) for key in keys_to_delete],
            return_exceptions=True  # Don't fail if one delete fails
        )
    
    async def update_last_login(self, user_id: str):
        """Update user's last login timestamp"""
        await self.users_collection.update_one(
            {"_id": ObjectId(user_id)},
            {"$set": {"last_login": datetime.utcnow()}}
        )
    
    def generate_tokens(self, user_id: str, email: str, device_id: Optional[str] = None) -> TokenResponse:
        """Generate access and refresh tokens"""
        token_data = {"sub": user_id, "email": email}

        access_token = create_access_token(token_data, device_id=device_id)
        refresh_token = create_refresh_token(token_data, device_id=device_id)

        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token
        )
    
    async def refresh_access_token(self, refresh_token: str) -> Optional[TokenResponse]:
        """Refresh access token using refresh token"""
        payload = verify_token(refresh_token)

        if not payload or payload.get("type") != "refresh":
            return None

        user_id = payload.get("sub")
        email = payload.get("email")
        device_id = payload.get("device_id")

        if not user_id or not email:
            return None

        # Verify user still exists and is active
        user = await self.get_user_by_id(user_id)
        if not user or not user.get("is_active"):
            return None

        # If device_id is present, verify the device exists with this refresh token
        if device_id:
            from app.services.device_service import DeviceService
            device_service = DeviceService(self.db)

            # Verify device token
            is_valid = await device_service.verify_device_token(user_id, device_id, refresh_token)
            if not is_valid:
                return None

            # Update device activity
            await device_service.update_device_activity(user_id, device_id)

        return self.generate_tokens(user_id, email, device_id)
    
    def serialize_user(self, user: Dict[str, Any]) -> Dict[str, Any]:
        """Serialize user data for response"""
        user_copy = user.copy()
        user_copy["_id"] = str(user_copy["_id"])
        user_copy.pop("hashed_password", None)
        return user_copy

    async def change_password(
        self,
        user_id: str,
        current_password: str,
        new_password: str
    ) -> Tuple[bool, str]:
        """
        Change user's password

        Args:
            user_id: User's ID
            current_password: Current password for verification
            new_password: New password to set

        Returns:
            Tuple[bool, str]: (success, message)
        """
        # Get user
        user = await self.get_user_by_id(user_id)

        if not user:
            return False, "User not found"

        # Check if user registered with email/password
        if user.get("auth_provider") != "email":
            return False, "Password change is only available for email/password accounts"

        # Verify current password
        hashed_password = user.get("hashed_password")
        if not hashed_password or not verify_password(current_password, hashed_password):
            return False, "Current password is incorrect"

        # Check if new password is same as current password
        if current_password == new_password:
            return False, "You entered same password as you have current password"

        # Hash new password
        new_hashed_password = hash_password(new_password)

        # Update password
        await self.update_user(
            user_id,
            {"hashed_password": new_hashed_password}
        )

        return True, "Password changed successfully"

