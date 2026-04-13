from motor.motor_asyncio import AsyncIOMotorDatabase
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime
from bson import ObjectId


class SwipeService:
    """Service for handling swipe operations"""
    
    @staticmethod
    async def record_swipe(
        db: AsyncIOMotorDatabase,
        user_id: str,
        matched_profile_user_id: str,
        swipe_type: Optional[str] = None,
        comment: str = ""
    ) -> tuple[bool, str, Optional[Dict[str, Any]]]:
        """
        OPTIMIZED: Record a swipe action or add comment (target: <500ms)

        Logic:
        1. If swipe_type NOT provided (only comment):
           - Insert new record with only comment and matched_user_id

        2. If swipe_type provided:
           - Check if record exists
           - If exists AND has swipe_type: Return error "already swiped"
           - If exists WITHOUT swipe_type: Update with swipe_type
           - If NOT exists: Insert new record with swipe_type

        Args:
            db: Database instance
            user_id: ID of the user performing the swipe
            matched_profile_user_id: ID of the profile being swiped on
            swipe_type: Optional type of swipe ('left', 'right', or 'cosmic_boost')
            comment: Optional comment from the user (default: empty string)

        Returns:
            Tuple of (success, message, swipe_document)
        """
        import time
        import logging

        logger = logging.getLogger(__name__)
        operation_start = time.time()

        try:
            swipes_collection = db.swipes
            users_collection = db.users

            # Validate swipe_type if provided
            if swipe_type is not None and swipe_type not in ["left", "right", "cosmic_boost"]:
                return False, "Invalid swipe_type. Must be 'left', 'right', or 'cosmic_boost'", None

            # ==================== PRE-FLIGHT CHECKS ====================

            # Check 1: If comment is provided, check compliment count
            if comment and comment.strip():
                t_check = time.time()
                user = await users_collection.find_one(
                    {"_id": ObjectId(user_id)},
                    {"compliment_count": 1}
                )

                if not user:
                    return False, "User not found", None

                current_compliment_count = user.get("compliment_count", 0)
                if current_compliment_count <= 0:
                    logger.warning(f"      ⚠️  User {user_id} has insufficient compliments: {current_compliment_count}")
                    return False, "Compliments are running out! Please purchase more compliments to send messages.", None

                logger.info(f"      ✅ Compliment check passed: {current_compliment_count} available - {(time.time() - t_check)*1000:.2f}ms")

            # Check 2: If cosmic_boost, check boost count
            if swipe_type == "cosmic_boost":
                t_check = time.time()
                user = await users_collection.find_one(
                    {"_id": ObjectId(user_id)},
                    {"boost_count": 1}
                )

                if not user:
                    return False, "User not found", None

                current_boost_count = user.get("boost_count", 0)
                if current_boost_count <= 0:
                    logger.warning(f"      ⚠️  User {user_id} has insufficient boosts: {current_boost_count}")
                    return False, "Boosts are running out! Please purchase more boosts to use Cosmic Boost.", None

                logger.info(f"      ✅ Boost check passed: {current_boost_count} available - {(time.time() - t_check)*1000:.2f}ms")

            # ==================== END PRE-FLIGHT CHECKS ====================

            # CASE 1: Only comment provided (no swipe_type) - Direct insert
            if swipe_type is None:
                t1 = time.time()

                # Create record with only comment and matched_user_id
                swipe_doc = {
                    "user_id": user_id,
                    "matched_profile_user_id": matched_profile_user_id,
                    "comment": comment if comment else "",
                    "created_at": datetime.utcnow()
                }

                # Insert into database
                result = await swipes_collection.insert_one(swipe_doc)
                swipe_doc["_id"] = result.inserted_id

                insert_time = (time.time() - t1) * 1000
                logger.info(f"      ⏱️  insert comment-only record: {insert_time:.2f}ms")

                # Deduct compliment count using ComplimentService
                if comment and comment.strip():
                    t_deduct = time.time()
                    from app.services.compliment_service import ComplimentService
                    compliment_service = ComplimentService(db)

                    deduct_result = await compliment_service.deduct_compliment_count(
                        user_id=user_id,
                        counts=1,
                        reason=f"Sent comment to user {matched_profile_user_id}",
                        source="swipe_comment"
                    )

                    if deduct_result.get("success"):
                        logger.info(f"      ✅ Deducted 1 compliment - {(time.time() - t_deduct)*1000:.2f}ms")
                    else:
                        logger.error(f"      ❌ Failed to deduct compliment: {deduct_result.get('error')}")

                # Note: Conversation creation moved to background task in endpoint

                # Convert ObjectId to string for response
                swipe_doc["_id"] = str(swipe_doc["_id"])

                total_time = (time.time() - operation_start) * 1000
                logger.info(f"      ✅ TOTAL TIME (comment-only): {total_time:.2f}ms")

                return True, "Comment recorded successfully", swipe_doc

            # CASE 2: swipe_type provided - Check existing and insert/update
            else:
                # OPTIMIZATION: Parallel operations - check existing swipe AND validate user
                t1 = time.time()

                # Run both queries in parallel
                existing_swipe_task = swipes_collection.find_one({
                    "user_id": user_id,
                    "matched_profile_user_id": matched_profile_user_id
                })

                matched_user_task = users_collection.find_one(
                    {"_id": ObjectId(matched_profile_user_id), "is_active": True},
                    {"_id": 1}  # Only fetch _id for validation
                )

                # Await both in parallel
                import asyncio
                existing_swipe, matched_user = await asyncio.gather(
                    existing_swipe_task,
                    matched_user_task
                )

                parallel_time = (time.time() - t1) * 1000
                logger.info(f"      ⏱️  parallel check (existing_swipe + validate_user): {parallel_time:.2f}ms")

                # Validate matched user exists
                if not matched_user:
                    return False, "Profile not found or inactive", None

                # If record exists
                if existing_swipe:
                    # Check if swipe_type already present
                    if existing_swipe.get("swipe_type"):
                        total_time = (time.time() - operation_start) * 1000
                        logger.info(f"      ⚠️  TOTAL TIME (already swiped): {total_time:.2f}ms")
                        return False, "You have already swiped on this profile", None

                    # Record exists but no swipe_type - UPDATE it
                    t2 = time.time()
                    update_data = {
                        "swipe_type": swipe_type,
                        "updated_at": datetime.utcnow()
                    }
                    if comment:
                        update_data["comment"] = comment

                    # Update and get document in one operation
                    updated_swipe = await swipes_collection.find_one_and_update(
                        {"_id": existing_swipe["_id"]},
                        {"$set": update_data},
                        return_document=True  # Return updated document
                    )

                    update_time = (time.time() - t2) * 1000
                    logger.info(f"      ⏱️  update with swipe_type: {update_time:.2f}ms")

                    # Deduct compliment count if comment provided
                    if comment and comment.strip():
                        t_deduct = time.time()
                        from app.services.compliment_service import ComplimentService
                        compliment_service = ComplimentService(db)

                        deduct_result = await compliment_service.deduct_compliment_count(
                            user_id=user_id,
                            counts=1,
                            reason=f"Sent comment to user {matched_profile_user_id}",
                            source="swipe_comment"
                        )

                        if deduct_result.get("success"):
                            logger.info(f"      ✅ Deducted 1 compliment - {(time.time() - t_deduct)*1000:.2f}ms")
                        else:
                            logger.error(f"      ❌ Failed to deduct compliment: {deduct_result.get('error')}")

                    # Deduct boost count if cosmic_boost
                    if swipe_type == "cosmic_boost":
                        t_deduct = time.time()
                        from app.services.boost_service import BoostService
                        boost_service = BoostService(db)

                        deduct_result = await boost_service.deduct_boost_count(
                            user_id=user_id,
                            counts=1,
                            reason=f"Used Cosmic Boost on user {matched_profile_user_id}",
                            source="cosmic_boost_swipe"
                        )

                        if deduct_result.get("success"):
                            logger.info(f"      ✅ Deducted 1 boost - {(time.time() - t_deduct)*1000:.2f}ms")
                        else:
                            logger.error(f"      ❌ Failed to deduct boost: {deduct_result.get('error')}")

                    # Note: Conversation creation moved to background task in endpoint

                    # Convert ObjectId to string
                    updated_swipe["_id"] = str(updated_swipe["_id"])

                    total_time = (time.time() - operation_start) * 1000
                    logger.info(f"      ✅ TOTAL TIME (update): {total_time:.2f}ms")

                    return True, "Swipe updated successfully", updated_swipe

                # Record does NOT exist - INSERT new record
                else:
                    t2 = time.time()

                    swipe_doc = {
                        "user_id": user_id,
                        "matched_profile_user_id": matched_profile_user_id,
                        "swipe_type": swipe_type,
                        "comment": comment if comment else "",
                        "created_at": datetime.utcnow()
                    }

                    # Insert into database
                    result = await swipes_collection.insert_one(swipe_doc)
                    swipe_doc["_id"] = result.inserted_id

                    insert_time = (time.time() - t2) * 1000
                    logger.info(f"      ⏱️  insert new swipe: {insert_time:.2f}ms")

                    # Deduct compliment count if comment provided
                    if comment and comment.strip():
                        t_deduct = time.time()
                        from app.services.compliment_service import ComplimentService
                        compliment_service = ComplimentService(db)

                        deduct_result = await compliment_service.deduct_compliment_count(
                            user_id=user_id,
                            counts=1,
                            reason=f"Sent comment to user {matched_profile_user_id}",
                            source="swipe_comment"
                        )

                        if deduct_result.get("success"):
                            logger.info(f"      ✅ Deducted 1 compliment - {(time.time() - t_deduct)*1000:.2f}ms")
                        else:
                            logger.error(f"      ❌ Failed to deduct compliment: {deduct_result.get('error')}")

                    # Deduct boost count if cosmic_boost
                    if swipe_type == "cosmic_boost":
                        t_deduct = time.time()
                        from app.services.boost_service import BoostService
                        boost_service = BoostService(db)

                        deduct_result = await boost_service.deduct_boost_count(
                            user_id=user_id,
                            counts=1,
                            reason=f"Used Cosmic Boost on user {matched_profile_user_id}",
                            source="cosmic_boost_swipe"
                        )

                        if deduct_result.get("success"):
                            logger.info(f"      ✅ Deducted 1 boost - {(time.time() - t_deduct)*1000:.2f}ms")
                        else:
                            logger.error(f"      ❌ Failed to deduct boost: {deduct_result.get('error')}")

                    # Note: Conversation creation moved to background task in endpoint

                    # Convert ObjectId to string
                    swipe_doc["_id"] = str(swipe_doc["_id"])

                    total_time = (time.time() - operation_start) * 1000
                    logger.info(f"      ✅ TOTAL TIME (insert): {total_time:.2f}ms")

                    return True, "Swipe recorded successfully", swipe_doc

        except Exception as e:
            total_time = (time.time() - operation_start) * 1000
            logger.error(f"      ❌ TOTAL TIME (error): {total_time:.2f}ms")
            logger.error(f"Error recording swipe: {e}")
            return False, f"Failed to record swipe: {str(e)}", None
    
    @staticmethod
    async def get_swiped_profile_ids(
        db: AsyncIOMotorDatabase,
        user_id: str
    ) -> List[str]:
        """
        Get list of profile IDs that current user has swiped on

        Returns matched_profile_user_id from all swipe records where user_id matches current user.

        Args:
            db: Database instance
            user_id: ID of the current user

        Returns:
            List of matched_profile_user_ids that current user has swiped on
        """
        try:
            swipes_collection = db.swipes

            # Simple query: Get all swipes where current user is the one who swiped
            swipes = await swipes_collection.find(
                {"user_id": user_id},
                {"matched_profile_user_id": 1, "_id": 0}
            ).to_list(length=None)

            # Extract matched_profile_user_id from each swipe record
            swiped_profile_ids = [swipe["matched_profile_user_id"] for swipe in swipes]

            return swiped_profile_ids

        except Exception as e:
            print(f"Error getting swiped profile IDs: {e}")
            return []
    
    @staticmethod
    async def get_user_swipes(
        db: AsyncIOMotorDatabase,
        user_id: str,
        swipe_type: Optional[str] = None,
        limit: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """
        Get all swipes performed by a user

        Args:
            db: Database instance
            user_id: ID of the user
            swipe_type: Optional filter by swipe type ('left', 'right', or 'cosmic_boost')
            limit: Optional limit on number of results

        Returns:
            List of swipe documents
        """
        try:
            swipes_collection = db.swipes
            
            # Build query
            query = {"user_id": user_id}
            
            if swipe_type:
                query["swipe_type"] = swipe_type
            
            # Execute query
            cursor = swipes_collection.find(query).sort("created_at", -1)
            
            if limit:
                cursor = cursor.limit(limit)
            
            swipes = await cursor.to_list(length=None)
            
            return swipes
            
        except Exception as e:
            print(f"Error getting user swipes: {e}")
            return []
    
    @staticmethod
    async def check_mutual_match(
        db: AsyncIOMotorDatabase,
        user_id: str,
        matched_profile_user_id: str
    ) -> bool:
        """
        Check if two users have both swiped right on each other (mutual match)

        Considers both 'right' and 'cosmic_boost' as positive swipes.

        Args:
            db: Database instance
            user_id: ID of the first user
            matched_profile_user_id: ID of the second user

        Returns:
            True if both users swiped right (or cosmic_boost) on each other
        """
        import time
        import logging

        logger = logging.getLogger(__name__)

        try:
            swipes_collection = db.swipes

            # OPTIMIZATION: Check both swipes in ONE query using aggregation
            t1 = time.time()
            pipeline = [
                {
                    "$match": {
                        "$or": [
                            {
                                "user_id": user_id,
                                "matched_profile_user_id": matched_profile_user_id,
                                "swipe_type": {"$in": ["right", "cosmic_boost"]}
                            },
                            {
                                "user_id": matched_profile_user_id,
                                "matched_profile_user_id": user_id,
                                "swipe_type": {"$in": ["right", "cosmic_boost"]}
                            }
                        ]
                    }
                },
                {
                    "$group": {
                        "_id": None,
                        "count": {"$sum": 1}
                    }
                }
            ]

            result = await swipes_collection.aggregate(pipeline).to_list(length=1)
            is_mutual = len(result) > 0 and result[0]["count"] == 2

            logger.info(f"      ⏱️  check mutual match (1 query): {(time.time() - t1)*1000:.2f}ms - is_mutual={is_mutual}")

            return is_mutual

        except Exception as e:
            print(f"Error checking mutual match: {e}")
            return False

    @staticmethod
    async def count_likes_received_by_user(
        db: AsyncIOMotorDatabase,
        user_id: str
    ) -> int:
        """
        Count how many likes (right swipes or cosmic_boost) a user has received

        Args:
            db: Database instance
            user_id: ID of the user

        Returns:
            Count of likes received
        """
        try:
            swipes_collection = db.swipes

            count = await swipes_collection.count_documents({
                "matched_profile_user_id": user_id,
                "swipe_type": {"$in": ["right", "cosmic_boost"]}
            })

            return count

        except Exception as e:
            print(f"Error counting likes received: {e}")
            return 0

    @staticmethod
    async def get_users_who_liked_me(
        db: AsyncIOMotorDatabase,
        user_id: str,
        limit: int = 10,
        exclude_user_ids: Optional[List[str]] = None,
        current_user_location: Optional[Dict[str, Any]] = None
    ) -> Tuple[List[Dict[str, Any]], int]:
        """
        Get users who have liked the current user (optimized with aggregation pipeline)

        This returns profiles where:
        1. They swiped right/cosmic_boost on current user
        2. Current user has NOT swiped on them yet (any direction - left, right, cosmic_boost)
        3. Sorted by: cosmic_boost first, then right swipes

        Args:
            db: Database instance
            user_id: ID of the current user
            limit: Number of results per page (default: 10)
            exclude_user_ids: List of user IDs to exclude (for cache-based pagination)
            current_user_location: Current user's location for distance calculation

        Returns:
            Tuple of (list of user profiles, total count)
        """
        import time
        import logging
        from bson import ObjectId

        logger = logging.getLogger(__name__)

        # Import helper functions from kundli endpoint
        from app.api.v1.endpoints.kundli import calculate_distance, calculate_age

        try:
            swipes_collection = db.swipes
            users_collection = db.users

            # OPTIMIZATION: Use aggregation pipeline to find users who liked me with exclusions
            t1 = time.time()
            print(exclude_user_ids)

            # Build query conditions
            query = {
                "matched_profile_user_id": user_id,
                "swipe_type": {"$in": ["right", "cosmic_boost"]}
            }

            # Add exclusion criteria if needed (cache-based pagination)
            if exclude_user_ids and len(exclude_user_ids) > 0:
                query["user_id"] = {"$nin": exclude_user_ids}

            # Get total count (for pagination metadata)
            total_count = await swipes_collection.count_documents(query)

            # Fetch limited swipes, sorted by _id descending (most recent first)
            all_swipes = await swipes_collection.find(query).sort("_id", -1).limit(limit).to_list(length=limit)

            logger.info(f"      ⏱️  find swipes: {(time.time() - t1)*1000:.2f}ms - {len(all_swipes)} swipes found (total: {total_count})")

            if not all_swipes:
                return [], 0

            # Apply limit (fetch exactly 10 records)
            paginated_swipes = all_swipes

            # Extract user IDs for batch fetch
            user_ids_to_fetch = [swipe["user_id"] for swipe in paginated_swipes]

            # OPTIMIZATION: Batch fetch all users in ONE query
            t2 = time.time()
            users = await users_collection.find({
                "_id": {"$in": [ObjectId(uid) for uid in user_ids_to_fetch]},
                "is_active": True
            }).to_list(length=None)
            logger.info(f"      ⏱️  batch fetch users: {(time.time() - t2)*1000:.2f}ms - {len(users)} users fetched")

            # Create user lookup map
            user_map = {str(user["_id"]): user for user in users}

            # OPTIMIZATION: Batch count likes for all users in ONE aggregation
            t3 = time.time()
            likes_pipeline = [
                {
                    "$match": {
                        "matched_profile_user_id": {"$in": user_ids_to_fetch},
                        "swipe_type": {"$in": ["right", "cosmic_boost"]}
                    }
                },
                {
                    "$group": {
                        "_id": "$matched_profile_user_id",
                        "count": {"$sum": 1}
                    }
                }
            ]
            likes_counts = await swipes_collection.aggregate(likes_pipeline).to_list(length=None)
            likes_map = {doc["_id"]: doc["count"] for doc in likes_counts}
            logger.info(f"      ⏱️  batch count likes: {(time.time() - t3)*1000:.2f}ms - {len(likes_counts)} users counted")

            # Get current user's location for distance calculation
            current_lat = None
            current_lon = None
            if isinstance(current_user_location, dict):
                current_lat = current_user_location.get("latitude")
                current_lon = current_user_location.get("longitude")

            # Build user profiles
            t4 = time.time()
            result = []
            for swipe in paginated_swipes:
                user_id_str = swipe["user_id"]
                user = user_map.get(user_id_str)

                if not user:
                    continue

                # Calculate distance
                distance_km = None
                user_location = user.get("current_location", {})
                if isinstance(user_location, dict):
                    user_lat = user_location.get("latitude")
                    user_lon = user_location.get("longitude")

                    if all([current_lat, current_lon, user_lat, user_lon]):
                        try:
                            distance_km = calculate_distance(
                                float(current_lat),
                                float(current_lon),
                                float(user_lat),
                                float(user_lon)
                            )
                        except (ValueError, TypeError):
                            distance_km = None

                # Get likes count from batch result
                how_many_like_got_matched_user = likes_map.get(user_id_str, 0)

                # Calculate age
                age = calculate_age(user.get("dob")) if user.get("dob") else None

                # Build user profile
                verified_status = user.get("verified_status", "unverified")
                user_profile = {
                    "user_id": user_id_str,
                    "profile_picture": user.get("profile_picture", ""),
                    "username": user.get("username", ""),
                    "name": user.get("name", ""),
                    "gender": user.get("gender", ""),
                    "age": age,
                    "is_cosmic_boosted": swipe["swipe_type"] == "cosmic_boost",
                    "verified_status": verified_status,  # New field: "unverified", "process", "verified"
                    "is_photo_verified": verified_status == "verified",  # Only "verified" status means truly verified
                    "is_premium": user.get("is_premium", False),
                    "distance_km": distance_km,
                    "how_many_like_got_matched_user": how_many_like_got_matched_user
                }

                result.append(user_profile)

            logger.info(f"      ⏱️  build profiles: {(time.time() - t4)*1000:.2f}ms")

            return result, total_count

        except Exception as e:
            print(f"Error getting users who liked me: {e}")
            import traceback
            traceback.print_exc()
            return [], 0

    @staticmethod
    async def get_users_i_liked(
        db: AsyncIOMotorDatabase,
        user_id: str,
        limit: int = 10,
        exclude_user_ids: Optional[List[str]] = None,
        current_user_location: Optional[Dict[str, Any]] = None
    ) -> Tuple[List[Dict[str, Any]], int]:
        """
        Get users that current user has liked (simplified with direct query)

        This returns profiles where:
        1. Current user swiped right/cosmic_boost on them
        2. Excludes user IDs in exclude_user_ids list (for pagination)

        Args:
            db: Database instance
            user_id: ID of the current user
            limit: Number of results per page (default: 10)
            exclude_user_ids: List of user IDs to exclude (for cache-based pagination)
            current_user_location: Current user's location for distance calculation

        Returns:
            Tuple of (list of user profiles, total count)
        """
        import time
        import logging
        from bson import ObjectId

        logger = logging.getLogger(__name__)

        # Import helper functions from kundli endpoint
        from app.api.v1.endpoints.kundli import calculate_distance, calculate_age

        try:
            swipes_collection = db.swipes
            users_collection = db.users

            # Simple query: Find swipes where current user liked others
            t1 = time.time()

            # Build query conditions
            query = {
                "user_id": user_id,
                "swipe_type": {"$in": ["right", "cosmic_boost"]}
            }

            # Add exclusion criteria if needed (cache-based pagination)
            if exclude_user_ids and len(exclude_user_ids) > 0:
                query["matched_profile_user_id"] = {"$nin": exclude_user_ids}

            # Get total count (for pagination metadata)
            total_count = await swipes_collection.count_documents(query)

            # Fetch limited swipes, sorted by _id descending (most recent first)
            swipes = await swipes_collection.find(query).sort("_id", -1).limit(limit).to_list(length=limit)

            logger.info(f"      ⏱️  find swipes: {(time.time() - t1)*1000:.2f}ms - {len(swipes)} swipes found (total: {total_count})")

            if not swipes:
                return [], 0

            # Extract user IDs for batch fetch
            user_ids_to_fetch = [swipe["matched_profile_user_id"] for swipe in swipes]

            # OPTIMIZATION: Batch fetch all users in ONE query
            t2 = time.time()
            users = await users_collection.find({
                "_id": {"$in": [ObjectId(uid) for uid in user_ids_to_fetch]},
                "is_active": True
            }).to_list(length=None)
            logger.info(f"      ⏱️  batch fetch users: {(time.time() - t2)*1000:.2f}ms - {len(users)} users fetched")

            # Create user lookup map
            user_map = {str(user["_id"]): user for user in users}

            # OPTIMIZATION: Batch count likes for all users in ONE aggregation
            t3 = time.time()
            likes_pipeline = [
                {
                    "$match": {
                        "matched_profile_user_id": {"$in": user_ids_to_fetch},
                        "swipe_type": {"$in": ["right", "cosmic_boost"]}
                    }
                },
                {
                    "$group": {
                        "_id": "$matched_profile_user_id",
                        "count": {"$sum": 1}
                    }
                }
            ]
            likes_counts = await swipes_collection.aggregate(likes_pipeline).to_list(length=None)
            likes_map = {doc["_id"]: doc["count"] for doc in likes_counts}
            logger.info(f"      ⏱️  batch count likes: {(time.time() - t3)*1000:.2f}ms - {len(likes_counts)} users counted")

            # Get current user's location for distance calculation
            current_lat = None
            current_lon = None
            if isinstance(current_user_location, dict):
                current_lat = current_user_location.get("latitude")
                current_lon = current_user_location.get("longitude")

            # Build user profiles
            t4 = time.time()
            result = []
            for swipe in swipes:
                user_id_str = swipe["matched_profile_user_id"]
                user = user_map.get(user_id_str)

                if not user:
                    continue

                # Calculate distance
                distance_km = None
                user_location = user.get("current_location", {})
                if isinstance(user_location, dict):
                    user_lat = user_location.get("latitude")
                    user_lon = user_location.get("longitude")

                    if all([current_lat, current_lon, user_lat, user_lon]):
                        try:
                            distance_km = calculate_distance(
                                float(current_lat),
                                float(current_lon),
                                float(user_lat),
                                float(user_lon)
                            )
                        except (ValueError, TypeError):
                            distance_km = None

                # Get likes count from batch result
                how_many_like_got_matched_user = likes_map.get(user_id_str, 0)

                # Calculate age
                age = calculate_age(user.get("dob")) if user.get("dob") else None

                # Build user profile
                verified_status = user.get("verified_status", "unverified")
                user_profile = {
                    "user_id": user_id_str,
                    "profile_picture": user.get("profile_picture", ""),
                    "username": user.get("username", ""),
                    "name": user.get("name", ""),
                    "gender": user.get("gender", ""),
                    "age": age,
                    "is_cosmic_boosted": swipe["swipe_type"] == "cosmic_boost",
                    "verified_status": verified_status,  # New field: "unverified", "process", "verified"
                    "is_photo_verified": verified_status == "verified",  # Only "verified" status means truly verified
                    "is_premium": user.get("is_premium", False),
                    "distance_km": distance_km,
                    "how_many_like_got_matched_user": how_many_like_got_matched_user
                }

                result.append(user_profile)

            logger.info(f"      ⏱️  build profiles: {(time.time() - t4)*1000:.2f}ms")

            return result, total_count

        except Exception as e:
            print(f"Error getting users I liked: {e}")
            import traceback
            traceback.print_exc()
            return [], 0

    @staticmethod
    async def get_swipe_statistics(
        db: AsyncIOMotorDatabase,
        user_id: str
    ) -> Dict[str, Any]:
        """
        Get swipe statistics for a user
        
        Args:
            db: Database instance
            user_id: ID of the user
        
        Returns:
            Dictionary with swipe statistics
        """
        try:
            swipes_collection = db.swipes
            
            # Count total swipes
            total_swipes = await swipes_collection.count_documents({"user_id": user_id})
            
            # Count right swipes
            right_swipes = await swipes_collection.count_documents({
                "user_id": user_id,
                "swipe_type": "right"
            })
            
            # Count left swipes
            left_swipes = await swipes_collection.count_documents({
                "user_id": user_id,
                "swipe_type": "left"
            })
            
            return {
                "total_swipes": total_swipes,
                "right_swipes": right_swipes,
                "left_swipes": left_swipes
            }
            
        except Exception as e:
            print(f"Error getting swipe statistics: {e}")
            return {
                "total_swipes": 0,
                "right_swipes": 0,
                "left_swipes": 0
            }

    @staticmethod
    async def get_mutual_matches(
        db: AsyncIOMotorDatabase,
        user_id: str,
        limit: int = 10,
        exclude_user_ids: Optional[List[str]] = None
    ) -> Tuple[List[Dict[str, Any]], int]:
        """
        Get all mutual matches for a user (profiles where both users liked each other)

        This returns profiles where:
        1. Current user swiped right/cosmic_boost on them
        2. They also swiped right/cosmic_boost on current user
        3. No conversation exists yet between the users

        Args:
            db: Database instance
            user_id: ID of the current user
            limit: Number of results per page (default: 10)
            exclude_user_ids: List of user IDs to exclude (for cache-based pagination)

        Returns:
            Tuple of (list of matched user profiles with minimal details, total count)
        """
        import time
        import logging

        logger = logging.getLogger(__name__)

        try:
            swipes_collection = db.swipes
            users_collection = db.users
            conversations_collection = db.conversations

            # OPTIMIZATION: Use aggregation pipeline to find mutual matches in ONE query
            t1 = time.time()

            # Build match criteria for exclusions
            match_criteria = []

            # Exclude already shown user IDs (cache-based pagination)
            if exclude_user_ids and len(exclude_user_ids) > 0:
                match_criteria.append({"user_id": {"$nin": exclude_user_ids}})

            pipeline = [
                # Stage 1: Find all swipes where current user liked someone
                {
                    "$match": {
                        "user_id": user_id,
                        "swipe_type": {"$in": ["right", "cosmic_boost"]}
                    }
                },
                # Stage 2: Lookup reverse swipes (did they like us back?)
                {
                    "$lookup": {
                        "from": "swipes",
                        "let": {"matched_id": "$matched_profile_user_id"},
                        "pipeline": [
                            {
                                "$match": {
                                    "$expr": {
                                        "$and": [
                                            {"$eq": ["$user_id", "$$matched_id"]},
                                            {"$eq": ["$matched_profile_user_id", user_id]},
                                            {"$in": ["$swipe_type", ["right", "cosmic_boost"]]}
                                        ]
                                    }
                                }
                            }
                        ],
                        "as": "reverse_swipe"
                    }
                },
                # Stage 3: Filter only mutual matches (reverse_swipe exists)
                {
                    "$match": {
                        "reverse_swipe": {"$ne": []}
                    }
                },
                # Stage 4: Lookup existing conversations
                {
                    "$lookup": {
                        "from": "conversations",
                        "let": {"matched_id": "$matched_profile_user_id"},
                        "pipeline": [
                            {
                                "$match": {
                                    "$expr": {
                                        "$and": [
                                            {"$eq": ["$user_id", user_id]},
                                            {"$eq": ["$other_user_id", "$$matched_id"]}
                                        ]
                                    }
                                }
                            }
                        ],
                        "as": "existing_conversation"
                    }
                },
                # Stage 5: Filter out users with existing conversations
                {
                    "$match": {
                        "existing_conversation": {"$eq": []}
                    }
                },
                # Stage 6: Project only the matched_profile_user_id
                {
                    "$project": {
                        "user_id": "$matched_profile_user_id",
                        "_id": 0
                    }
                }
            ]

            # Add exclusion criteria if needed
            if match_criteria:
                pipeline.append({"$match": {"$and": match_criteria}})

            # Execute aggregation
            mutual_match_docs = await swipes_collection.aggregate(pipeline).to_list(length=None)
            mutual_match_user_ids = [doc["user_id"] for doc in mutual_match_docs]

            logger.info(f"      ⏱️  aggregation (find mutual matches): {(time.time() - t1)*1000:.2f}ms - {len(mutual_match_user_ids)} mutual matches found")

            if not mutual_match_user_ids:
                return [], 0

            # Total count after filtering
            total_count = len(mutual_match_user_ids)

            # Apply limit (fetch exactly 10 records)
            paginated_user_ids = mutual_match_user_ids[:limit]

            # OPTIMIZATION: Fetch user profiles in batch
            t2 = time.time()
            matched_users = await users_collection.find({
                "_id": {"$in": [ObjectId(uid) for uid in paginated_user_ids]},
                "is_active": True
            }, {
                "_id": 1,
                "name": 1,
                "username": 1,
                "profile_picture": 1,
                "preferred_opening": 1
            }).to_list(length=None)
            logger.info(f"      ⏱️  batch fetch users: {(time.time() - t2)*1000:.2f}ms - {len(matched_users)} users fetched")

            # Build simplified response with only required fields
            t3 = time.time()
            result = []
            for user in matched_users:
                user_id_str = str(user["_id"])
                matched_profile = {
                    "user_id": user_id_str,  # For cache tracking
                    "other_user_id": user_id_str,
                    "other_user_name": user.get("name", ""),
                    "other_user_username": user.get("username", ""),
                    "other_user_photo_url": user.get("profile_picture"),
                    "other_preferred_opening": user.get("preferred_opening")
                }

                result.append(matched_profile)
            logger.info(f"      ⏱️  build profiles: {(time.time() - t3)*1000:.2f}ms")

            return result, total_count

        except Exception as e:
            print(f"Error getting mutual matches: {e}")
            import traceback
            traceback.print_exc()
            return [], 0

    @staticmethod
    async def create_conversation_with_comment(
        db: AsyncIOMotorDatabase,
        user_id: str,
        other_user_id: str,
        comment: str
    ) -> None:
        """
        Create bidirectional conversation and add comment as first message (background task)

        Creates TWO conversation documents:
        1. user_id -> other_user_id
        2. other_user_id -> user_id

        Then adds the comment as the first message in the conversation.
        Uses atomic upsert to prevent duplicates (race condition safe)

        Args:
            db: Database instance
            user_id: Current user ID (sender)
            other_user_id: Other user ID (recipient)
            comment: Comment text to add as first message
        """
        import logging
        from app.models.conversation import BiDirectionalConversation

        logger = logging.getLogger(__name__)

        try:
            conversations_collection = db.conversations
            users_collection = db.users

            # Generate deterministic shared conversation_id
            sorted_ids = sorted([user_id, other_user_id])
            conversation_id = f"conv_{sorted_ids[0]}_{sorted_ids[1]}"

            # Check if conversation already exists
            existing_conv = await conversations_collection.find_one({
                "conversation_id": conversation_id,
                "user_id": user_id
            })

            # Get both users' info
            current_user = await users_collection.find_one({"_id": ObjectId(user_id)})
            other_user = await users_collection.find_one({"_id": ObjectId(other_user_id)})

            if not current_user or not other_user:
                logger.warning(f"🔴 User not found: user_id={user_id}, other_user_id={other_user_id}")
                return

            # Create message object for the comment
            message_id = f"msg_{str(ObjectId())}"
            now = datetime.utcnow()

            message_obj = {
                "message_id": message_id,
                "conversation_id": conversation_id,
                "sender_id": user_id,
                "sender_name": current_user.get("name", "Unknown"),
                "sender_photo_url": current_user.get("profile_picture"),
                "message_type": "text",
                "message_text": comment,
                "attachments": [],
                "reply_to": None,
                "is_deleted": False,
                "is_edited": False,
                "is_read": False,  # New field: message starts as unread
                "read_at": None,  # New field: when message was read
                "created_at": now,
                "updated_at": now
            }

            last_msg_preview = comment[:100] if comment else "[text]"

            if existing_conv:
                # Conversation exists - just add the message
                logger.info(f"💬 Conversation exists, adding comment as message: {user_id} -> {other_user_id}")

                await conversations_collection.update_many(
                    {"conversation_id": conversation_id},
                    {
                        "$push": {"messages": message_obj},
                        "$set": {
                            "last_message_text": last_msg_preview,
                            "last_message_type": "text",
                            "last_message_sender_id": user_id,
                            "last_message_at": now,
                            "updated_at": now
                        }
                    }
                )

                # Increment unread count for recipient only
                await conversations_collection.update_one(
                    {
                        "conversation_id": conversation_id,
                        "user_id": other_user_id
                    },
                    {"$inc": {"unread_count": 1}}
                )

                logger.info(f"✅ Comment added as message to existing conversation")

                # Broadcast new message to both participants via WebSocket
                try:
                    from app.api.v1.endpoints.websocket_v2 import broadcast_new_message

                    await broadcast_new_message(
                        conversation_id=conversation_id,
                        message=message_obj,
                        sender_id=user_id
                    )
                    logger.info(f"✅ WebSocket broadcast sent for new message")
                except Exception as ws_error:
                    logger.warning(f"⚠️ WebSocket broadcast failed (non-critical): {ws_error}")
            else:
                # Create new conversation with the comment as first message
                logger.info(f"🆕 Creating new conversation with comment: {user_id} -> {other_user_id}")

                # Create conversation documents with the message
                conv_for_user = BiDirectionalConversation(
                    conversation_id=conversation_id,
                    user_id=user_id,
                    other_user_id=other_user_id,
                    other_user_name=other_user.get("name"),
                    other_user_username=other_user.get("username"),
                    other_user_photo_url=other_user.get("profile_picture"),
                    other_user_is_online=other_user.get("is_online", False),
                    other_user_last_seen=other_user.get("last_seen"),
                    other_user_is_verified=other_user.get("is_verified", False),
                    messages=[message_obj],
                    last_message_text=last_msg_preview,
                    last_message_type="text",
                    last_message_sender_id=user_id,
                    last_message_at=now
                )

                conv_for_other = BiDirectionalConversation(
                    conversation_id=conversation_id,
                    user_id=other_user_id,
                    other_user_id=user_id,
                    other_user_name=current_user.get("name"),
                    other_user_username=current_user.get("username"),
                    other_user_photo_url=current_user.get("profile_picture"),
                    other_user_is_online=current_user.get("is_online", False),
                    other_user_last_seen=current_user.get("last_seen"),
                    other_user_is_verified=current_user.get("is_verified", False),
                    messages=[message_obj],
                    last_message_text=last_msg_preview,
                    last_message_type="text",
                    last_message_sender_id=user_id,
                    last_message_at=now,
                    unread_count=1  # Recipient has 1 unread message
                )

                conv_user_dict = conv_for_user.model_dump(by_alias=True, exclude={"id"})
                conv_other_dict = conv_for_other.model_dump(by_alias=True, exclude={"id"})

                # Use atomic upsert to prevent race conditions
                await conversations_collection.update_one(
                    {
                        "user_id": user_id,
                        "other_user_id": other_user_id
                    },
                    {"$setOnInsert": conv_user_dict},
                    upsert=True
                )

                await conversations_collection.update_one(
                    {
                        "user_id": other_user_id,
                        "other_user_id": user_id
                    },
                    {"$setOnInsert": conv_other_dict},
                    upsert=True
                )

                logger.info(f"✅ Bidirectional conversation created with comment as first message")

                # Broadcast new conversation to both participants via WebSocket
                try:
                    from app.api.v1.endpoints.websocket_v2 import broadcast_conversation_created

                    # Get the created conversation for user
                    created_conv = await conversations_collection.find_one({
                        "conversation_id": conversation_id,
                        "user_id": user_id
                    })

                    if created_conv:
                        created_conv["_id"] = str(created_conv["_id"])
                        participant_ids = [user_id, other_user_id]

                        await broadcast_conversation_created(
                            conversation_id=str(created_conv["_id"]),
                            participant_ids=participant_ids,
                            conversation_data=created_conv
                        )
                        logger.info(f"✅ WebSocket broadcast sent for new conversation")
                except Exception as ws_error:
                    logger.warning(f"⚠️ WebSocket broadcast failed (non-critical): {ws_error}")

        except Exception as e:
            logger.error(f"🔴 Error creating conversation with comment: {e}")
            import traceback
            traceback.print_exc()

