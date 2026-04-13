from typing import Optional, Dict, Any, Tuple
from motor.motor_asyncio import AsyncIOMotorDatabase
from bson import ObjectId
from datetime import datetime
from app.services.kundli_service import KundliService


class ProfileService:
    """Service for handling user profile operations"""

    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db
        self.users_collection = db.users

    @staticmethod
    def calculate_profile_completion(user_data: Dict[str, Any]) -> int:
        """
        Calculate profile completion percentage based on filled fields

        Args:
            user_data: User profile data

        Returns:
            int: Completion percentage (0-100)
        """
        # Define all profile fields with their weights
        # Core fields have higher weight
        fields_to_check = {
            # Core required fields (5 points each)
            'name': 5,
            'username': 5,
            'gender': 5,
            'dob': 5,

            # Important profile fields (3 points each)
            'bio': 3,
            'height': 3,
            'religion': 3,
            'place_of_birth': 3,
            'birth_time': 3,
            'reason_for_joining': 3,

            # Preferences (2 points each)
            'preferred_meeting_gender': 2,
            'relationship_goal': 2,
            'preferred_distance_km': 2,

            # Lists/Arrays (2 points each if not empty)
            'interests': 2,
            'values_in_person': 2,
            'language': 2,
            'photos_url': 2,

            # Complex objects (3 points each if not empty)
            'lifestyle': 3,
            'family': 3,
            'work': 3,
            'education': 3,
            'current_location': 3,

            # Optional fields (1 point each)
            'preferred_opening': 1,
            'place_birth_latitude': 1,
            'place_birth_longitude': 1,
        }

        total_weight = sum(fields_to_check.values())
        earned_points = 0

        for field, weight in fields_to_check.items():
            value = user_data.get(field)

            # Check if field has meaningful value
            if value is not None:
                if isinstance(value, str) and value.strip():
                    earned_points += weight
                elif isinstance(value, list) and len(value) > 0:
                    earned_points += weight
                elif isinstance(value, dict) and any(v for v in value.values() if v):
                    earned_points += weight
                elif isinstance(value, (int, float, bool)):
                    earned_points += weight

        # Calculate percentage
        percentage = int((earned_points / total_weight) * 100)
        return min(percentage, 100)  # Cap at 100%
    
    async def check_username_availability(self, username: str, exclude_user_id: Optional[str] = None) -> bool:
        """
        Check if username is available

        Only checks active users - soft-deleted users (is_active=False) are excluded

        Args:
            username: Username to check
            exclude_user_id: User ID to exclude from check (for updates)

        Returns:
            bool: True if username is available
        """
        query = {
            "username": username.lower(),
            "is_active": True  # Only check active users
        }

        if exclude_user_id:
            query["_id"] = {"$ne": ObjectId(exclude_user_id)}

        existing_user = await self.users_collection.find_one(query)
        return existing_user is None
    
    async def complete_profile(
        self,
        user_id: str,
        profile_data: Dict[str, Any],
        background_tasks=None
    ) -> Tuple[bool, str, Optional[Dict[str, Any]], bool]:
        """
        Complete user profile after registration

        Args:
            user_id: User ID
            profile_data: Profile data to update

        Returns:
            Tuple[bool, str, Optional[Dict], bool]: (success, message, updated_user, kundli_generated)
        """
        import time
        import logging
        logger = logging.getLogger(__name__)

        start_time = time.time()
        logger.info(f"📝 Complete profile for user: {user_id}")

        # Check if username is available
        if "username" in profile_data:
            t1 = time.time()
            username_available = await self.check_username_availability(
                profile_data["username"],
                exclude_user_id=user_id
            )
            logger.info(f"   ⏱️  check_username_availability: {(time.time() - t1)*1000:.2f}ms")

            if not username_available:
                return False, "Username already taken", None, False

        # Prepare update data
        update_data = profile_data.copy()

        # Normalize username to lowercase for consistency
        if "username" in update_data:
            update_data["username"] = update_data["username"].lower()

        update_data["profile_completed"] = True
        update_data["updated_at"] = datetime.utcnow()

        # Convert Pydantic models to dict
        if "lifestyle" in update_data and hasattr(update_data["lifestyle"], "model_dump"):
            update_data["lifestyle"] = update_data["lifestyle"].model_dump(exclude_none=True)

        if "family" in update_data and hasattr(update_data["family"], "model_dump"):
            update_data["family"] = update_data["family"].model_dump(exclude_none=True)

        if "work" in update_data and hasattr(update_data["work"], "model_dump"):
            update_data["work"] = update_data["work"].model_dump(exclude_none=True)

        if "education" in update_data and hasattr(update_data["education"], "model_dump"):
            update_data["education"] = update_data["education"].model_dump(exclude_none=True)

        if "current_location" in update_data and hasattr(update_data["current_location"], "model_dump"):
            update_data["current_location"] = update_data["current_location"].model_dump(exclude_none=True)

        if "plan_details" in update_data and hasattr(update_data["plan_details"], "model_dump"):
            update_data["plan_details"] = update_data["plan_details"].model_dump(exclude_none=True)

        # Auto-set profile_picture from first photo in photos_url
        if "photos_url" in update_data and update_data["photos_url"]:
            if isinstance(update_data["photos_url"], list) and len(update_data["photos_url"]) > 0:
                update_data["profile_picture"] = update_data["photos_url"][0]
                print(f"Auto-set profile_picture from first photo: {update_data['profile_picture'][:60]}...")

        # Generate kundli if we have birth data
        kundli_generated = False
        if KundliService.should_generate_kundli(update_data):
            print(f"Generating kundli for user {user_id}...")
            kundli_data = await KundliService.generate_kundli_for_user(update_data)
            if kundli_data:
                update_data["kundli"] = kundli_data
                kundli_generated = True
                print(f"Kundli generated and will be stored for user {user_id}")
            else:
                print(f"Kundli generation failed for user {user_id}, continuing without kundli")
        else:
            print(f"Insufficient birth data to generate kundli for user {user_id}")

        # Calculate profile completion percentage
        completion_percentage = self.calculate_profile_completion(update_data)
        update_data["how_much_profile_completed"] = completion_percentage
        print(f"Profile completion calculated: {completion_percentage}%")

        # Update user profile
        try:
            updated_user = await self.users_collection.find_one_and_update(
                {"_id": ObjectId(user_id)},
                {"$set": update_data},
                return_document=True
            )

            if not updated_user:
                return False, "User not found", None, False

            # PERFORMANCE OPTIMIZATION: Generate user profile QR code in background
            # QR code generation can take 1-3 seconds, so we do it asynchronously
            # Generate QR code for all profile updates (not just username changes)
            if background_tasks:
                # Generate QR code in background (non-blocking, faster response)
                from app.services.qr_code_service import QRCodeService
                qr_service = QRCodeService(self.db)
                background_tasks.add_task(
                    qr_service.generate_user_profile_qr,
                    user_id
                )
                logger.info(f"   ✅ QR code generation scheduled in background")
            else:
                # Fallback: generate synchronously if no background_tasks
                from app.services.qr_code_service import QRCodeService
                qr_service = QRCodeService(self.db)
                t5 = time.time()
                success, message, qr_code_url = await qr_service.generate_user_profile_qr(
                    user_id=user_id
                )
                logger.info(f"   ⏱️  generate_user_profile_qr: {(time.time() - t5)*1000:.2f}ms")
                if success:
                    logger.info(f"   ✅ User profile QR code generated: {qr_code_url}")
                    updated_user["user_qr_code_url"] = qr_code_url
                else:
                    logger.warning(f"   ⚠️ Failed to generate user profile QR code: {message}")

            # Return kundli_generated flag so endpoint can trigger background task
            # Background task will calculate matches with all other users
            if kundli_generated and "kundli" in updated_user:
                print(f"Kundli generated for user {user_id}. Background task will calculate matches.")

            return True, "Profile completed successfully", updated_user, kundli_generated

        except Exception as e:
            print(f"Error completing profile: {e}")
            return False, "Failed to complete profile", None, False
    
    async def update_profile(
        self,
        user_id: str,
        profile_data: Dict[str, Any]
    ) -> Tuple[bool, str, Optional[Dict[str, Any]], bool]:
        """
        Update user profile

        Args:
            user_id: User ID
            profile_data: Profile data to update

        Returns:
            Tuple[bool, str, Optional[Dict], bool]: (success, message, updated_user, kundli_regenerated)
        """
        import time
        import logging
        logger = logging.getLogger(__name__)

        start_time = time.time()
        logger.info(f"📝 Update profile for user: {user_id}")

        # Remove None values
        update_data = {k: v for k, v in profile_data.items() if v is not None}

        if not update_data:
            return False, "No data to update", None, False

        # Check if username is being updated and is available
        if "username" in update_data:
            t1 = time.time()
            username_available = await self.check_username_availability(
                update_data["username"],
                exclude_user_id=user_id
            )
            logger.info(f"   ⏱️  check_username_availability: {(time.time() - t1)*1000:.2f}ms")

            if not username_available:
                return False, "Username already taken", None, False

            # Normalize username to lowercase for consistency
            update_data["username"] = update_data["username"].lower()

        # Add updated timestamp
        update_data["updated_at"] = datetime.utcnow()

        # Convert Pydantic models to dict
        if "lifestyle" in update_data and hasattr(update_data["lifestyle"], "model_dump"):
            update_data["lifestyle"] = update_data["lifestyle"].model_dump(exclude_none=True)

        if "family" in update_data and hasattr(update_data["family"], "model_dump"):
            update_data["family"] = update_data["family"].model_dump(exclude_none=True)

        if "work" in update_data and hasattr(update_data["work"], "model_dump"):
            update_data["work"] = update_data["work"].model_dump(exclude_none=True)

        if "education" in update_data and hasattr(update_data["education"], "model_dump"):
            update_data["education"] = update_data["education"].model_dump(exclude_none=True)

        if "current_location" in update_data and hasattr(update_data["current_location"], "model_dump"):
            update_data["current_location"] = update_data["current_location"].model_dump(exclude_none=True)

        if "plan_details" in update_data and hasattr(update_data["plan_details"], "model_dump"):
            update_data["plan_details"] = update_data["plan_details"].model_dump(exclude_none=True)

        # Auto-set profile_picture from first photo in photos_url
        if "photos_url" in update_data and update_data["photos_url"]:
            if isinstance(update_data["photos_url"], list) and len(update_data["photos_url"]) > 0:
                update_data["profile_picture"] = update_data["photos_url"][0]
                print(f"Auto-set profile_picture from first photo: {update_data['profile_picture'][:60]}...")

        # Get current user data to merge with updates for calculations
        t2 = time.time()
        current_user = await self.users_collection.find_one({"_id": ObjectId(user_id)})
        logger.info(f"   ⏱️  find_one (get current user): {(time.time() - t2)*1000:.2f}ms")
        if not current_user:
            return False, "User not found", None

        # Handle partial updates for nested objects (work, education, current_location, plan_details, lifestyle, family)
        nested_objects = ['work', 'education', 'current_location', 'plan_details', 'lifestyle', 'family']

        for obj_field in nested_objects:
            if obj_field in update_data and update_data[obj_field] is not None:
                # Get existing object from database
                existing_obj = current_user.get(obj_field, {})
                if existing_obj and isinstance(existing_obj, dict):
                    # Merge: keep existing fields and update/add new fields
                    merged_obj = {**existing_obj, **update_data[obj_field]}
                    update_data[obj_field] = merged_obj

        # Merge current data with updates
        merged_data = {**current_user, **update_data}

        # Check if birth data is being updated - if so, regenerate kundli
        birth_data_fields = ["name", "gender", "dob", "birth_time", "place_of_birth",
                            "place_birth_latitude", "place_birth_longitude"]
        birth_data_updated = any(field in update_data for field in birth_data_fields)
        kundli_regenerated = False

        if birth_data_updated:
            if KundliService.should_generate_kundli(merged_data):
                t3 = time.time()
                logger.info(f"   🔮 Birth data updated, regenerating kundli...")
                kundli_data = await KundliService.generate_kundli_for_user(merged_data)
                logger.info(f"   ⏱️  generate_kundli: {(time.time() - t3)*1000:.2f}ms")
                if kundli_data:
                    update_data["kundli"] = kundli_data
                    kundli_regenerated = True
                    logger.info(f"   ✅ Kundli regenerated")
                else:
                    logger.warning(f"   ❌ Kundli regeneration failed")

        # Recalculate profile completion percentage with merged data
        t4 = time.time()
        completion_percentage = self.calculate_profile_completion(merged_data)
        update_data["how_much_profile_completed"] = completion_percentage
        logger.info(f"   ⏱️  calculate_profile_completion: {(time.time() - t4)*1000:.2f}ms - {completion_percentage}%")

        # Update user profile
        try:
            t5 = time.time()
            updated_user = await self.users_collection.find_one_and_update(
                {"_id": ObjectId(user_id)},
                {"$set": update_data},
                return_document=True
            )
            logger.info(f"   ⏱️  find_one_and_update: {(time.time() - t5)*1000:.2f}ms")

            if not updated_user:
                return False, "User not found", None, False

            # Return kundli_regenerated flag so endpoint can trigger background task
            # Background task will recalculate matches with all other users
            if kundli_regenerated and "kundli" in updated_user:
                logger.info(f"   🎯 Kundli regenerated - background task will recalculate matches")

            total_time = (time.time() - start_time) * 1000
            logger.info(f"   ✅ Profile updated - Total time: {total_time:.2f}ms")

            return True, "Profile updated successfully", updated_user, kundli_regenerated

        except Exception as e:
            logger.error(f"   ❌ Error updating profile: {e}")
            return False, "Failed to update profile", None, False
    
    async def get_profile(self, user_id: str) -> Optional[Dict[str, Any]]:
        """
        Get user profile by ID
        
        Args:
            user_id: User ID
        
        Returns:
            Optional[Dict]: User profile data
        """
        try:
            user = await self.users_collection.find_one({"_id": ObjectId(user_id)})
            return user
        except Exception as e:
            print(f"Error getting profile: {e}")
            return None
    
    async def get_profile_by_username(self, username: str) -> Optional[Dict[str, Any]]:
        """
        Get user profile by username
        
        Args:
            username: Username
        
        Returns:
            Optional[Dict]: User profile data
        """
        try:
            user = await self.users_collection.find_one({"username": username.lower()})
            return user
        except Exception as e:
            print(f"Error getting profile by username: {e}")
            return None
    
    def serialize_user_profile(self, user: Dict[str, Any], include_sensitive: bool = False, exclude_kundli: bool = False) -> Dict[str, Any]:
        """
        Serialize user profile for response

        Args:
            user: User data from database
            include_sensitive: Whether to include sensitive information
            exclude_kundli: Whether to exclude kundli data

        Returns:
            Dict: Serialized user profile
        """
        user_copy = user.copy()
        user_copy["_id"] = str(user_copy["_id"])

        # Remove sensitive fields
        if not include_sensitive:
            user_copy.pop("hashed_password", None)
            user_copy.pop("provider_id", None)

        # Remove kundli if requested
        if exclude_kundli:
            user_copy.pop("kundli", None)

        return user_copy

