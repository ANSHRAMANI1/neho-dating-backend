"""
Compatibility Comparison Service

This service handles compatibility comparison between:
1. Two registered users (by user IDs)
2. A registered user and custom birth data
"""

from motor.motor_asyncio import AsyncIOMotorDatabase
from typing import Dict, Any, Optional, Tuple
from bson import ObjectId
from datetime import datetime
from app.services.ai_compatibility_service import AICompatibilityService
from app.services.compatibility_cache_service import CompatibilityCacheService


class CompatibilityCompareService:
    """Service for comparing compatibility between users"""

    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db
        self.users_collection = db.users
        self.ai_service = AICompatibilityService()
        self.cache_service = CompatibilityCacheService(db)
    
    async def compare_compatibility(
        self,
        current_user_id: str,
        matched_user_id: Optional[str] = None,
        matched_user_birth_data: Optional[Dict[str, Any]] = None,
        background_tasks: Any = None
    ) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """
        Compare compatibility between current user and matched user

        This method first checks if the comparison result is cached.
        If cached, returns the cached result.
        If not cached, generates new result and stores it in cache.

        Args:
            current_user_id: ID of the current user
            matched_user_id: ID of the matched user (if registered)
            matched_user_birth_data: Birth data of matched user (if not registered)

        Returns:
            Tuple[bool, str, Optional[Dict]]: (success, message, compatibility_data)
        """
        import time
        import logging

        logger = logging.getLogger(__name__)
        start_time = time.time()

        try:
            logger.info(f"🎯 COMPATIBILITY-COMPARE request for user {current_user_id}")

            # 1. Check cache first
            t1 = time.time()
            cached_result = await self.cache_service.get_cached_comparison(
                current_user_id,
                matched_user_id,
                matched_user_birth_data
            )
            logger.info(f"   ⏱️  cache lookup: {(time.time() - t1)*1000:.2f}ms")

            if cached_result:
                logger.info(f"   ✅ Cache HIT - returning cached result")
                logger.info(f"   ✅ COMPATIBILITY-COMPARE completed - Total time: {(time.time() - start_time)*1000:.2f}ms")
                return True, "Compatibility retrieved from cache", cached_result

            # 2. Cache miss - proceed with fresh calculation
            logger.info(f"   ❌ Cache MISS - generating new compatibility result")

            # 3. Fetch current user
            t2 = time.time()
            current_user = await self.users_collection.find_one({"_id": ObjectId(current_user_id)})
            logger.info(f"   ⏱️  fetch current user: {(time.time() - t2)*1000:.2f}ms")

            if not current_user:
                return False, "Current user not found", None

            if not current_user.get("is_active", True):
                return False, "Current user account is inactive", None

            # 4. Get or create matched user data
            t3 = time.time()
            if matched_user_id:
                # Fetch matched user from database
                matched_user = await self.users_collection.find_one({"_id": ObjectId(matched_user_id)})

                if not matched_user:
                    return False, "Matched user not found", None

                if not matched_user.get("is_active", True):
                    return False, "Matched user account is inactive", None

                logger.info(f"   ⏱️  fetch matched user: {(time.time() - t3)*1000:.2f}ms")

            else:
                # Create matched user object from birth data
                matched_user = self._create_user_from_birth_data(matched_user_birth_data)
                logger.info(f"   ⏱️  create matched user from birth data: {(time.time() - t3)*1000:.2f}ms")

            # 5. Validate that both users have required birth data
            t4 = time.time()
            if not self._has_required_birth_data(current_user):
                return False, "Current user is missing required birth data (dob, birth_time, place_of_birth)", None

            if not self._has_required_birth_data(matched_user):
                return False, "Matched user is missing required birth data", None
            logger.info(f"   ⏱️  validate birth data: {(time.time() - t4)*1000:.2f}ms")

            # 6. Generate 8 dimensions of AI compatibility (THIS IS THE BOTTLENECK - 5-7 seconds)
            t5 = time.time()
            logger.info(f"   🤖 Calling Claude API for compatibility dimensions...")
            compatibility_dimensions = await self.ai_service.generate_compatibility_dimensions(
                current_user,
                matched_user
            )
            ai_time = (time.time() - t5) * 1000
            logger.info(f"   ⏱️  AI compatibility generation: {ai_time:.2f}ms")

            # 7. Calculate average compatibility
            t6 = time.time()
            dimension_values = list(compatibility_dimensions.values())
            average_compatibility = sum(dimension_values) / len(dimension_values) if dimension_values else 0.0
            logger.info(f"   ⏱️  calculate average: {(time.time() - t6)*1000:.2f}ms")

            # 8. Prepare user basic info
            t7 = time.time()
            current_user_info = self._extract_user_basic_info(current_user)
            matched_user_info = self._extract_user_basic_info(matched_user)
            logger.info(f"   ⏱️  extract user info: {(time.time() - t7)*1000:.2f}ms")

            # 9. Build response data
            t8 = time.time()
            compatibility_data = {
                "current_user": current_user_info,
                "matched_user": matched_user_info,
                "compatibility_dimensions": compatibility_dimensions,
                "average_compatibility": round(average_compatibility, 2)
            }
            logger.info(f"   ⏱️  build response data: {(time.time() - t8)*1000:.2f}ms")

            # 10. Store in cache for future requests (BACKGROUND - non-blocking)
            async def store_in_cache():
                """Background task to store comparison in cache"""
                try:
                    await self.cache_service.store_comparison(
                        current_user_id=current_user_id,
                        matched_user_id=matched_user_id,
                        matched_user_birth_data=matched_user_birth_data,
                        comparison_result=compatibility_data,
                        request_data={
                            "current_user_id": current_user_id,
                            "matched_user_id": matched_user_id,
                            "matched_user_birth_data": matched_user_birth_data
                        }
                    )
                    logger.info(f"   ✅ Background cache storage completed")
                except Exception as cache_error:
                    logger.error(f"   ❌ Background cache storage failed: {cache_error}")

            if background_tasks:
                background_tasks.add_task(store_in_cache)
                logger.info(f"   ✅ cache storage scheduled in background (0ms blocking)")
            else:
                # Fallback: store synchronously if no background tasks available
                t9 = time.time()
                await store_in_cache()
                logger.info(f"   ⏱️  store in cache (sync fallback): {(time.time() - t9)*1000:.2f}ms")

            total_time = (time.time() - start_time) * 1000
            logger.info(f"   ✅ COMPATIBILITY-COMPARE completed - Total time: {total_time:.2f}ms (AI: {ai_time:.2f}ms)")

            return True, "Compatibility calculated successfully", compatibility_data

        except Exception as e:
            logger.error(f"   ❌ Error comparing compatibility: {e}")
            import traceback
            traceback.print_exc()
            return False, f"Failed to compare compatibility: {str(e)}", None
    
    def _create_user_from_birth_data(self, birth_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Create a user-like object from birth data

        This creates a minimal user object that can be used for compatibility calculation
        """
        return {
            "name": birth_data.get("name", ""),
            "gender": birth_data.get("gender", ""),
            "dob": birth_data.get("date_of_birth"),
            "birth_time": birth_data.get("birth_time"),
            "place_of_birth": birth_data.get("place_of_birth", ""),
            "place_birth_latitude": birth_data.get("place_birth_latitude"),
            "place_birth_longitude": birth_data.get("place_birth_longitude"),
            "profile_picture": "",  # No profile picture for custom birth data
            "photos_url": [],  # No photos for custom birth data
            "interests": [],
            "relationship_goal": [],
            "values": [],
            "lifestyle": {},
            "family": {},
            "work": {},
            "education": {}
        }
    
    def _has_required_birth_data(self, user: Dict[str, Any]) -> bool:
        """
        Check if user has all required birth data for compatibility calculation
        """
        required_fields = ["dob", "birth_time", "place_of_birth"]
        return all(user.get(field) for field in required_fields)
    
    def _extract_user_basic_info(self, user: Dict[str, Any]) -> Dict[str, Any]:
        """
        Extract basic user information for response
        """
        # Get profile picture URL
        # Try profile_picture (singular) first, then photos_url array, then profile_pictures (legacy)
        profile_url = user.get("profile_picture", "")

        if not profile_url:
            # Fallback to first photo in photos_url array
            photos_url = user.get("photos_url", [])
            if photos_url and isinstance(photos_url, list) and len(photos_url) > 0:
                profile_url = photos_url[0]

        if not profile_url:
            # Fallback to legacy profile_pictures array
            profile_pictures = user.get("profile_pictures", [])
            if profile_pictures and isinstance(profile_pictures, list) and len(profile_pictures) > 0:
                profile_url = profile_pictures[0]

        # Get gender
        gender = user.get("gender", "")

        # Format date and time
        date_of_birth = user.get("dob")
        birth_time = user.get("birth_time")

        # Convert to string if they are datetime/time objects
        if isinstance(date_of_birth, datetime):
            date_of_birth = date_of_birth.strftime("%Y-%m-%d")
        elif hasattr(date_of_birth, 'isoformat'):
            date_of_birth = date_of_birth.isoformat()
        else:
            date_of_birth = str(date_of_birth) if date_of_birth else ""

        if hasattr(birth_time, 'isoformat'):
            birth_time = birth_time.isoformat()
        else:
            birth_time = str(birth_time) if birth_time else ""

        return {
            "profile_url": profile_url,
            "name": user.get("name", ""),
            "gender": gender,
            "date_of_birth": date_of_birth,
            "birth_time": birth_time,
            "place_of_birth": user.get("place_of_birth", "")
        }

