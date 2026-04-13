from motor.motor_asyncio import AsyncIOMotorDatabase
from typing import Optional, Dict, Any, Tuple, List
from datetime import datetime
from bson import ObjectId
import uuid


class AdminService:
    """Service for admin operations"""

    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db
        self.users_collection = db["users"]
        self.admin_rewards_collection = db["admin_rewards"]

    async def block_user(self, user_id: str, reason: Optional[str] = None) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """
        Block a user by admin

        Sets is_active=False and block_by_admin=True

        Args:
            user_id: User ID to block
            reason: Optional reason for blocking

        Returns:
            Tuple of (success, message, user_data)
        """
        try:
            # Validate ObjectId format
            try:
                ObjectId(user_id)
            except Exception:
                return False, "Invalid user ID format", None

            # Check if user exists
            user = await self.users_collection.find_one({"_id": ObjectId(user_id)})

            if not user:
                return False, "User not found", None

            # Check if user is already blocked
            if user.get("block_by_admin"):
                return False, "User is already blocked by admin", None

            # Update user - set is_active=False and block_by_admin=True
            update_data = {
                "is_active": False,
                "block_by_admin": True,
                "updated_at": datetime.utcnow()
            }

            # Add block reason if provided
            if reason:
                update_data["block_reason"] = reason
                update_data["blocked_at"] = datetime.utcnow()

            result = await self.users_collection.find_one_and_update(
                {"_id": ObjectId(user_id)},
                {"$set": update_data},
                return_document=True
            )

            if not result:
                return False, "Failed to block user", None

            # Broadcast admin block event via WebSocket
            from app.core.redis_websocket_manager import redis_ws_manager

            admin_block_event = {
                "type": "admin_blocked",
                "user_id": user_id,
                "blocked_at": datetime.utcnow().isoformat(),
                "reason": reason,
                "message": "Your account has been blocked by admin"
            }

            # Send to the blocked user if they have active WebSocket connections
            try:
                await redis_ws_manager.send_to_user_conversations(user_id, admin_block_event)
            except Exception as ws_error:
                print(f"Warning: Failed to broadcast admin block event via WebSocket: {ws_error}")

            return True, "User blocked successfully", result

        except Exception as e:
            print(f"Error blocking user: {e}")
            return False, f"Failed to block user: {str(e)}", None

    async def unblock_user(self, user_id: str) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """
        Unblock a user by admin

        Sets is_active=True and block_by_admin=False

        Args:
            user_id: User ID to unblock

        Returns:
            Tuple of (success, message, user_data)
        """
        try:
            # Validate ObjectId format
            try:
                ObjectId(user_id)
            except Exception:
                return False, "Invalid user ID format", None

            # Check if user exists
            user = await self.users_collection.find_one({"_id": ObjectId(user_id)})

            if not user:
                return False, "User not found", None

            # Check if user is blocked by admin
            if not user.get("block_by_admin"):
                return False, "User is not blocked by admin", None

            # Update user - set is_active=True and block_by_admin=False
            update_data = {
                "is_active": True,
                "block_by_admin": False,
                "updated_at": datetime.utcnow()
            }

            # Remove block reason and blocked_at if they exist
            unset_data = {}
            if "block_reason" in user:
                unset_data["block_reason"] = ""
            if "blocked_at" in user:
                unset_data["blocked_at"] = ""

            update_query = {"$set": update_data}
            if unset_data:
                update_query["$unset"] = unset_data

            result = await self.users_collection.find_one_and_update(
                {"_id": ObjectId(user_id)},
                update_query,
                return_document=True
            )

            if not result:
                return False, "Failed to unblock user", None

            # Broadcast admin unblock event via WebSocket
            from app.core.redis_websocket_manager import redis_ws_manager

            admin_unblock_event = {
                "type": "admin_unblocked",
                "user_id": user_id,
                "unblocked_at": datetime.utcnow().isoformat(),
                "message": "Your account has been unblocked by admin"
            }

            # Send to the unblocked user if they have active WebSocket connections
            try:
                await redis_ws_manager.send_to_user_conversations(user_id, admin_unblock_event)
            except Exception as ws_error:
                print(f"Warning: Failed to broadcast admin unblock event via WebSocket: {ws_error}")

            return True, "User unblocked successfully", result

        except Exception as e:
            print(f"Error unblocking user: {e}")
            return False, f"Failed to unblock user: {str(e)}", None

    # ==================== Admin Rewards Management ====================

    async def create_admin_reward(
        self,
        title: str,
        body: str,
        max_count: int
    ) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """
        Create a new admin reward

        Args:
            title: Title of the reward
            body: Description/body of the reward
            max_count: Maximum count/limit for this reward

        Returns:
            Tuple of (success, message, reward_data)
        """
        try:
            # Generate unique admin_rewards_id
            admin_rewards_id = str(ObjectId())

            # Create reward document
            reward_doc = {
                "_id": ObjectId(admin_rewards_id),
                "title": title,
                "body": body,
                "max_count": max_count,
                "created_at": datetime.utcnow(),
                "updated_at": datetime.utcnow()
            }

            # Insert into database
            await self.admin_rewards_collection.insert_one(reward_doc)

            return True, "Admin reward created successfully", reward_doc

        except Exception as e:
            print(f"Error creating admin reward: {e}")
            return False, f"Failed to create admin reward: {str(e)}", None

    async def update_admin_reward(
        self,
        admin_rewards_id: str,
        title: Optional[str] = None,
        body: Optional[str] = None,
        max_count: Optional[int] = None
    ) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """
        Update an existing admin reward

        Args:
            admin_rewards_id: ID of the reward to update
            title: New title (optional)
            body: New body (optional)
            max_count: New max_count (optional)

        Returns:
            Tuple of (success, message, reward_data)
        """
        try:
            # Validate ObjectId format
            try:
                ObjectId(admin_rewards_id)
            except Exception:
                return False, "Invalid admin_rewards_id format", None

            # Check if reward exists
            reward = await self.admin_rewards_collection.find_one({"_id": ObjectId(admin_rewards_id)})

            if not reward:
                return False, "Admin reward not found", None

            # Build update data
            update_data = {
                "updated_at": datetime.utcnow()
            }

            if title is not None:
                update_data["title"] = title
            if body is not None:
                update_data["body"] = body
            if max_count is not None:
                update_data["max_count"] = max_count

            # Check if there's anything to update
            if len(update_data) == 1:  # Only updated_at
                return False, "No fields to update", None

            # Update reward
            result = await self.admin_rewards_collection.find_one_and_update(
                {"_id": ObjectId(admin_rewards_id)},
                {"$set": update_data},
                return_document=True
            )

            if not result:
                return False, "Failed to update admin reward", None

            return True, "Admin reward updated successfully", result

        except Exception as e:
            print(f"Error updating admin reward: {e}")
            return False, f"Failed to update admin reward: {str(e)}", None

    async def delete_admin_reward(self, admin_rewards_id: str) -> Tuple[bool, str]:
        """
        Delete an admin reward

        Args:
            admin_rewards_id: ID of the reward to delete

        Returns:
            Tuple of (success, message)
        """
        try:
            # Validate ObjectId format
            try:
                ObjectId(admin_rewards_id)
            except Exception:
                return False, "Invalid admin_rewards_id format"

            # Check if reward exists
            reward = await self.admin_rewards_collection.find_one({"_id": ObjectId(admin_rewards_id)})

            if not reward:
                return False, "Admin reward not found"

            # Delete reward
            result = await self.admin_rewards_collection.delete_one({"_id": ObjectId(admin_rewards_id)})

            if result.deleted_count == 0:
                return False, "Failed to delete admin reward"

            return True, "Admin reward deleted successfully"

        except Exception as e:
            print(f"Error deleting admin reward: {e}")
            return False, f"Failed to delete admin reward: {str(e)}"

    async def get_all_admin_rewards(self) -> Tuple[bool, str, List[Dict[str, Any]]]:
        """
        Get all admin rewards

        Returns:
            Tuple of (success, message, list of rewards)
        """
        try:
            # Fetch all rewards sorted by created_at descending
            cursor = self.admin_rewards_collection.find({}).sort("created_at", -1)
            rewards = await cursor.to_list(length=None)

            # Convert ObjectId to string for JSON serialization
            for reward in rewards:
                reward["_id"] = str(reward["_id"])

            return True, "Admin rewards retrieved successfully", rewards

        except Exception as e:
            print(f"Error getting admin rewards: {e}")
            return False, f"Failed to get admin rewards: {str(e)}", []

