"""
Rewards Points Service

Manages user rewards points and daily streak tracking
"""

from motor.motor_asyncio import AsyncIOMotorDatabase
from typing import Dict, Any, Optional, List
from datetime import datetime, date, timedelta
from bson import ObjectId
import logging

logger = logging.getLogger(__name__)


class RewardsService:
    """Service for managing rewards points and daily streaks"""
    
    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db
        self.users_collection = db.users
        self.rewards_history_collection = db.rewards_history
    
    async def get_user_rewards(self, user_id: str) -> Optional[Dict[str, Any]]:
        """
        Get user's current rewards points and streak information
        
        Args:
            user_id: User ID
            
        Returns:
            Dict with rewards_points, daily_streak_count, last_streak_date
        """
        try:
            user = await self.users_collection.find_one(
                {"_id": ObjectId(user_id)},
                {
                    "rewards_points": 1,
                    "daily_streak_count": 1,
                    "last_streak_date": 1
                }
            )
            
            if not user:
                return None
            
            return {
                "user_id": user_id,
                "rewards_points": user.get("rewards_points", 0),
                "daily_streak_count": user.get("daily_streak_count", 0),
                "last_streak_date": user.get("last_streak_date"),
                "continues_strike_count": user.get("daily_streak_count", 0)  # Alias for compatibility
            }
        except Exception as e:
            logger.error(f"Error getting user rewards for {user_id}: {e}")
            return None
    
    async def add_rewards_points(
        self,
        user_id: str,
        points: int,
        reason: Optional[str] = None,
        source: str = "manual"
    ) -> Dict[str, Any]:
        """
        Add rewards points to user's account
        
        Args:
            user_id: User ID
            points: Number of points to add (must be positive)
            reason: Optional reason for adding points
            source: Source of points (manual, daily_streak, profile_completion, etc.)
            
        Returns:
            Dict with success status and updated rewards info
        """
        try:
            if points <= 0:
                return {
                    "success": False,
                    "error": "Points must be positive"
                }
            
            # Update user's rewards points
            result = await self.users_collection.find_one_and_update(
                {"_id": ObjectId(user_id)},
                {
                    "$inc": {"rewards_points": points},
                    "$set": {"updated_at": datetime.utcnow()}
                },
                return_document=True
            )
            
            if not result:
                return {
                    "success": False,
                    "error": "User not found"
                }
            
            # Log the transaction in rewards history
            history_entry = {
                "user_id": user_id,
                "transaction_type": "add",
                "points": points,
                "reason": reason or f"Points added via {source}",
                "source": source,
                "balance_after": result.get("rewards_points", 0),
                "created_at": datetime.utcnow()
            }
            await self.rewards_history_collection.insert_one(history_entry)
            
            return {
                "success": True,
                "message": f"Successfully added {points} points",
                "rewards_points": result.get("rewards_points", 0),
                "points_added": points,
                "reason": reason
            }
        except Exception as e:
            logger.error(f"Error adding rewards points for {user_id}: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    async def use_rewards_points(
        self,
        user_id: str,
        points: int,
        reason: Optional[str] = None,
        source: str = "manual",
        admin_rewards_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Deduct rewards points from user's account

        Args:
            user_id: User ID
            points: Number of points to deduct (must be positive)
            reason: Optional reason for using points
            source: Source of deduction (manual, boost_purchase, etc.)
            admin_rewards_id: Optional admin reward ID associated with this deduction

        Returns:
            Dict with success status and updated rewards info
        """
        try:
            if points <= 0:
                return {
                    "success": False,
                    "error": "Points must be positive"
                }

            # Check if user has enough points
            user = await self.users_collection.find_one(
                {"_id": ObjectId(user_id)},
                {"rewards_points": 1}
            )

            if not user:
                return {
                    "success": False,
                    "error": "User not found"
                }

            current_points = user.get("rewards_points", 0)
            if current_points < points:
                return {
                    "success": False,
                    "error": f"Insufficient points. You have {current_points} points but need {points}",
                    "current_points": current_points,
                    "required_points": points
                }

            # Deduct points from user's account
            result = await self.users_collection.find_one_and_update(
                {"_id": ObjectId(user_id)},
                {
                    "$inc": {"rewards_points": -points},
                    "$set": {"updated_at": datetime.utcnow()}
                },
                return_document=True
            )

            # Log the transaction in rewards history
            history_entry = {
                "user_id": user_id,
                "transaction_type": "use",
                "points": -points,
                "reason": reason or f"Points used via {source}",
                "source": source,
                "balance_after": result.get("rewards_points", 0),
                "created_at": datetime.utcnow()
            }

            # Add admin_rewards_id if provided
            if admin_rewards_id:
                history_entry["admin_rewards_id"] = admin_rewards_id

            await self.rewards_history_collection.insert_one(history_entry)

            return {
                "success": True,
                "message": f"Successfully used {points} points",
                "rewards_points": result.get("rewards_points", 0),
                "points_used": points,
                "reason": reason
            }
        except Exception as e:
            logger.error(f"Error using rewards points for {user_id}: {e}")
            return {
                "success": False,
                "error": str(e)
            }

    async def check_and_update_daily_streak(self, user_id: str) -> Dict[str, Any]:
        """
        Check and update user's daily streak

        This should be called when user opens the app (e.g., when calling top-matches API)
        - If user hasn't opened app today, increment streak and add 1 point
        - If user already opened app today, do nothing
        - If streak was broken (missed a day), reset to 1

        Args:
            user_id: User ID

        Returns:
            Dict with streak info and whether points were added
        """
        try:
            user = await self.users_collection.find_one(
                {"_id": ObjectId(user_id)},
                {
                    "daily_streak_count": 1,
                    "last_streak_date": 1,
                    "rewards_points": 1
                }
            )

            if not user:
                return {
                    "success": False,
                    "error": "User not found"
                }

            today = date.today().isoformat()  # YYYY-MM-DD format
            last_streak_date = user.get("last_streak_date")
            current_streak = user.get("daily_streak_count", 0)

            # If user already opened app today, don't update
            if last_streak_date == today:
                return {
                    "success": True,
                    "already_claimed_today": True,
                    "daily_streak_count": current_streak,
                    "last_streak_date": last_streak_date,
                    "points_added": 0,
                    "message": "Daily streak already claimed today"
                }

            # Check if streak should continue or reset
            new_streak = 1
            streak_continued = False

            if last_streak_date:
                # Parse last streak date
                last_date = date.fromisoformat(last_streak_date)
                today_date = date.today()
                days_diff = (today_date - last_date).days

                if days_diff == 1:
                    # Streak continues (user came back next day)
                    new_streak = current_streak + 1
                    streak_continued = True
                # else: streak broken (days_diff > 1), reset to 1

            # Update user's streak and add 1 point
            result = await self.users_collection.find_one_and_update(
                {"_id": ObjectId(user_id)},
                {
                    "$set": {
                        "daily_streak_count": new_streak,
                        "last_streak_date": today,
                        "continues_strike_count": new_streak,  # Update continues_strike_count as well
                        "updated_at": datetime.utcnow()
                    },
                    "$inc": {"rewards_points": 1}
                },
                return_document=True
            )

            # Log the daily streak reward
            history_entry = {
                "user_id": user_id,
                "transaction_type": "add",
                "points": 1,
                "reason": f"Daily streak reward (Day {new_streak})",
                "source": "daily_streak",
                "balance_after": result.get("rewards_points", 0),
                "created_at": datetime.utcnow()
            }
            await self.rewards_history_collection.insert_one(history_entry)

            return {
                "success": True,
                "already_claimed_today": False,
                "daily_streak_count": new_streak,
                "last_streak_date": today,
                "points_added": 1,
                "streak_continued": streak_continued,
                "message": f"Daily streak updated! Day {new_streak}. +1 point earned.",
                "total_rewards_points": result.get("rewards_points", 0)
            }
        except Exception as e:
            logger.error(f"Error updating daily streak for {user_id}: {e}")
            return {
                "success": False,
                "error": str(e)
            }

    async def get_rewards_history(
        self,
        user_id: str,
        limit: int = 50,
        exclude_transaction_ids: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """
        Get user's rewards transaction history with cache-based pagination

        Args:
            user_id: User ID
            limit: Maximum number of records to return
            exclude_transaction_ids: List of transaction IDs to exclude (for cache-based pagination)

        Returns:
            List of reward transactions
        """
        try:
            # Build query filter
            query_filter = {"user_id": user_id}

            # Exclude already shown transactions (for pagination)
            if exclude_transaction_ids:
                from bson import ObjectId
                query_filter["_id"] = {"$nin": [ObjectId(tid) for tid in exclude_transaction_ids]}

            cursor = self.rewards_history_collection.find(
                query_filter
            ).sort("created_at", -1).limit(limit)

            history = await cursor.to_list(length=limit)

            # Convert ObjectId to string
            for entry in history:
                entry["_id"] = str(entry["_id"])

            return history
        except Exception as e:
            logger.error(f"Error getting rewards history for {user_id}: {e}")
            return []

    async def get_admin_rewards_with_deduction_status(self, user_id: str) -> List[Dict[str, Any]]:
        """
        Get all admin rewards with is_deducted flag based on user's deduction history

        Logic:
        1. Collect all deducted rewards points history for the user
        2. Extract all admin_rewards_ids from the history
        3. Get all admin rewards from admin_rewards collection
        4. Mark is_deducted=True for rewards that user has deducted

        Args:
            user_id: User ID

        Returns:
            List of admin rewards with is_deducted flag
        """
        try:
            # Step 1: Get all deduction history for this user with admin_rewards_id
            deduction_history = await self.rewards_history_collection.find({
                "user_id": user_id,
                "transaction_type": "use",
                "admin_rewards_id": {"$exists": True, "$ne": None}
            }).to_list(length=None)

            # Step 2: Extract all admin_rewards_ids that user has deducted
            deducted_reward_ids = set()
            for entry in deduction_history:
                admin_rewards_id = entry.get("admin_rewards_id")
                if admin_rewards_id:
                    deducted_reward_ids.add(admin_rewards_id)

            logger.info(f"User {user_id} has deducted {len(deducted_reward_ids)} admin rewards")

            # Step 3: Get all admin rewards
            admin_rewards_collection = self.db.admin_rewards
            all_admin_rewards = await admin_rewards_collection.find().to_list(length=None)

            # Step 4: Add is_deducted flag to each reward
            rewards_with_status = []
            for reward in all_admin_rewards:
                reward_id = str(reward["reward_id"])
                reward["reward_id"] = reward_id  # Convert ObjectId to string
                reward["is_deducted"] = reward_id in deducted_reward_ids
                rewards_with_status.append(reward)

            logger.info(f"Retrieved {len(rewards_with_status)} admin rewards for user {user_id}")
            return rewards_with_status

        except Exception as e:
            logger.error(f"Error getting admin rewards with deduction status for {user_id}: {e}")
            return []

    async def get_current_week_streak_days(self, user_id: str) -> List[str]:
        """
        Get list of day names (Sun, Mon, Tue, etc.) when user logged in during the current week

        Logic:
        1. Get current week start (Sunday) and end (Saturday) dates
        2. Query rewards_history collection for daily_streak entries in current week
        3. Extract unique dates and convert to day names

        Args:
            user_id: User ID

        Returns:
            List of day names (e.g., ["Sun", "Mon", "Tue", "Wed"])
        """
        try:
            # Get current date
            today = datetime.now().date()

            # Calculate current week's Sunday (start of week)
            # weekday(): Monday=0, Sunday=6
            days_since_sunday = (today.weekday() + 1) % 7
            week_start = today - timedelta(days=days_since_sunday)

            # Calculate current week's Saturday (end of week)
            week_end = week_start + timedelta(days=6)

            # Convert to datetime for MongoDB query (start of day and end of day)
            week_start_datetime = datetime.combine(week_start, datetime.min.time())
            week_end_datetime = datetime.combine(week_end, datetime.max.time())

            logger.info(f"Querying rewards history for user {user_id} from {week_start_datetime} to {week_end_datetime}")

            # Query rewards_history for daily_streak entries in current week
            streak_entries = await self.rewards_history_collection.find({
                "user_id": user_id,
                "source": "daily_streak",
                "created_at": {
                    "$gte": week_start_datetime,
                    "$lte": week_end_datetime
                }
            }).to_list(length=None)

            # Extract unique dates and convert to day names
            logged_days = set()
            day_names_map = {
                0: "Mon",
                1: "Tue",
                2: "Wed",
                3: "Thu",
                4: "Fri",
                5: "Sat",
                6: "Sun"
            }

            for entry in streak_entries:
                created_at = entry.get("created_at")
                if created_at:
                    # Get the date part
                    entry_date = created_at.date()
                    # Get day name
                    day_name = day_names_map[entry_date.weekday()]
                    logged_days.add(day_name)

            # Convert to sorted list (Sun, Mon, Tue, Wed, Thu, Fri, Sat order)
            day_order = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
            sorted_days = [day for day in day_order if day in logged_days]

            logger.info(f"User {user_id} logged in on days: {sorted_days}")
            return sorted_days

        except Exception as e:
            logger.error(f"Error getting current week streak days for {user_id}: {e}")
            return []

    async def collect_reward(
        self,
        user_id: str,
        admin_reward_id: str
    ) -> Dict[str, Any]:
        """
        Collect a reward from admin_rewards collection

        Logic:
        1. Fetch admin_reward by reward_id (not _id)
        2. Deduct max_count from user's rewards_points
        3. Add deduction record to rewards_history
        4. Check reward_type:
           - If "compliment": Add rewards_count to user's compliment_count
           - If "boost": Add rewards_count to user's boost_count
           - Otherwise: Return success without doing anything
        5. Increment claimed_count in admin_rewards
        6. Add transaction to appropriate history collection

        Args:
            user_id: User ID
            admin_reward_id: Admin reward ID (reward_id field, not _id)

        Returns:
            Dict with success status, reward details, and updated balance
        """
        try:
            # Step 1: Fetch admin reward by reward_id field
            admin_rewards_collection = self.db.admin_rewards
            admin_reward = await admin_rewards_collection.find_one({"reward_id": admin_reward_id})

            if not admin_reward:
                return {
                    "success": False,
                    "error": "Admin reward not found"
                }

            # Extract reward details
            reward_type = admin_reward.get("reward_type", "")
            rewards_count = admin_reward.get("rewards_count", 0)
            title = admin_reward.get("title", "")
            max_count = admin_reward.get("max_count", 0)
            claimed_count = admin_reward.get("claimed_count", 0)
            is_active = admin_reward.get("is_active", True)

            # Check if reward is active
            if not is_active:
                return {
                    "success": False,
                    "error": "This reward is not active"
                }

            # Check if max claims reached
            if claimed_count >= max_count:
                return {
                    "success": False,
                    "error": "This reward has reached its maximum claim limit"
                }

            # Step 2: Deduct max_count from user's rewards_points
            # Check if user has enough points
            user = await self.users_collection.find_one(
                {"_id": ObjectId(user_id)},
                {"rewards_points": 1}
            )

            if not user:
                return {
                    "success": False,
                    "error": "User not found"
                }

            current_points = user.get("rewards_points", 0)
            if current_points < max_count:
                return {
                    "success": False,
                    "error": f"Insufficient rewards points. Current balance: {current_points}, Required: {max_count}"
                }

            # Deduct points from user
            result = await self.users_collection.find_one_and_update(
                {"_id": ObjectId(user_id)},
                {
                    "$inc": {"rewards_points": -max_count},
                    "$set": {"updated_at": datetime.utcnow()}
                },
                return_document=True
            )

            if not result:
                return {
                    "success": False,
                    "error": "Failed to deduct rewards points"
                }

            rewards_points_after = result.get("rewards_points", 0)

            # Step 3: Add deduction record to rewards_history
            history_entry = {
                "user_id": user_id,
                "transaction_type": "use",
                "points": max_count,
                "reason": f"Collected reward: {title}",
                "source": "admin_reward",
                "admin_rewards_id": admin_reward_id,
                "balance_after": rewards_points_after,
                "created_at": datetime.utcnow()
            }
            await self.rewards_history_collection.insert_one(history_entry)

            logger.info(f"Deducted {max_count} points from user {user_id}, new balance: {rewards_points_after}")
            logger.info(f"Processing reward collection: user={user_id}, reward_type={reward_type}, count={rewards_count}")

            balance_after = 0

            # Step 2: Process based on reward_type
            if reward_type == "compliment":
                # Add to user's compliment_count
                from app.services.compliment_service import ComplimentService
                compliment_service = ComplimentService(self.db)

                result = await compliment_service.add_compliment_count(
                    user_id=user_id,
                    counts=rewards_count,
                    reason=f"Collected reward: {title}",
                    source="admin_reward"
                )

                if not result.get("success"):
                    return {
                        "success": False,
                        "error": result.get("error", "Failed to add compliment count")
                    }

                balance_after = result.get("compliment_count", 0)

            elif reward_type == "boost":
                # Add to user's boost_count
                from app.services.boost_service import BoostService
                boost_service = BoostService(self.db)

                result = await boost_service.add_boost_count(
                    user_id=user_id,
                    counts=rewards_count,
                    reason=f"Collected reward: {title}",
                    source="admin_reward"
                )

                if not result.get("success"):
                    return {
                        "success": False,
                        "error": result.get("error", "Failed to add boost count")
                    }

                balance_after = result.get("boost_count", 0)

            else:
                # Unknown reward type - just return success without doing anything
                logger.info(f"Unknown reward_type '{reward_type}' - skipping reward processing")
                return {
                    "success": True,
                    "message": f"Reward type '{reward_type}' is not yet supported",
                    "reward_type": reward_type,
                    "rewards_count": rewards_count,
                    "balance_after": 0,
                    "points_deducted": max_count,
                    "rewards_points_after": rewards_points_after
                }

            # Step 5: Increment claimed_count in admin_rewards
            await admin_rewards_collection.update_one(
                {"reward_id": admin_reward_id},
                {
                    "$inc": {"claimed_count": 1},
                    "$set": {"updated_at": datetime.utcnow()}
                }
            )

            logger.info(f"Successfully collected reward: user={user_id}, type={reward_type}, count={rewards_count}, balance={balance_after}, points_deducted={max_count}")

            return {
                "success": True,
                "message": f"Successfully collected {rewards_count} {reward_type}(s)",
                "reward_type": reward_type,
                "rewards_count": rewards_count,
                "balance_after": balance_after,
                "points_deducted": max_count,
                "rewards_points_after": rewards_points_after
            }

        except Exception as e:
            logger.error(f"Error collecting reward for user {user_id}: {e}")
            return {
                "success": False,
                "error": str(e)
            }


