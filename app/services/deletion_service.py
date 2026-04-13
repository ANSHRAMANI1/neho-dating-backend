from motor.motor_asyncio import AsyncIOMotorDatabase
from typing import Dict, Any, Optional, Tuple
from datetime import datetime
from bson import ObjectId


class DeletionService:
    """Service for handling profile deletion and archiving"""
    
    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db
        self.users_collection = db.users
        self.deleted_profiles_collection = db.deleted_profiles
    
    async def delete_profile(
        self,
        user_id: str,
        reason: str
    ) -> Tuple[bool, str, Optional[str]]:
        """
        Delete user profile and archive it to deleted_profiles collection
        
        This performs the following steps:
        1. Fetch the complete user profile
        2. Create a deleted profile document with deletion metadata
        3. Store in deleted_profiles collection
        4. Soft delete the user (set is_active=False)
        5. Invalidate any cached data
        
        Args:
            user_id: ID of the user to delete
            reason: Reason for deletion provided by the user
        
        Returns:
            Tuple[bool, str, Optional[str]]: (success, message, deleted_profile_id)
        """
        try:
            # 1. Fetch the complete user profile
            user = await self.users_collection.find_one({"_id": ObjectId(user_id)})
            
            if not user:
                return False, "User not found", None
            
            if not user.get("is_active", True):
                return False, "User account is already deleted", None
            
            # 2. Create deleted profile document
            deleted_profile_doc = {
                "original_user_id": str(user["_id"]),
                "user_data": self._prepare_user_data_for_archive(user),
                "deletion_metadata": {
                    "reason": reason,
                    "deleted_at": datetime.utcnow(),
                    "deleted_by_user": True,
                    "user_email": user.get("email", ""),
                    "user_name": user.get("name", ""),
                    "username": user.get("username", ""),
                    "registration_date": user.get("created_at"),
                    "last_login": user.get("last_login")
                }
            }
            
            # 3. Store in deleted_profiles collection
            result = await self.deleted_profiles_collection.insert_one(deleted_profile_doc)
            deleted_profile_id = str(result.inserted_id)
            
            # 4. Soft delete the user (set is_active=False)
            await self.users_collection.update_one(
                {"_id": ObjectId(user_id)},
                {
                    "$set": {
                        "is_active": False,
                        "deleted_at": datetime.utcnow(),
                        "deletion_reason": reason,
                        "updated_at": datetime.utcnow()
                    }
                }
            )
            
            # 5. Optional: Clean up related data (swipes, matches, etc.)
            # This is done in the background to avoid blocking the response
            await self._cleanup_user_related_data(user_id)
            
            return True, "Profile deleted successfully", deleted_profile_id
            
        except Exception as e:
            print(f"Error deleting profile: {e}")
            return False, f"Failed to delete profile: {str(e)}", None
    
    def _prepare_user_data_for_archive(self, user: Dict[str, Any]) -> Dict[str, Any]:
        """
        Prepare user data for archiving
        
        Converts ObjectId to string and removes sensitive data if needed
        """
        user_copy = user.copy()
        
        # Convert ObjectId to string
        user_copy["_id"] = str(user_copy["_id"])
        
        # Optionally remove hashed password for security
        # (Keep it if you want full backup, remove it for privacy)
        # user_copy.pop("hashed_password", None)
        
        return user_copy
    
    async def _cleanup_user_related_data(self, user_id: str):
        """
        Clean up user-related data from other collections
        
        This can be expanded to clean up:
        - Swipes
        - Matches
        - QR codes
        - etc.
        """
        try:
            # Mark user's swipes as deleted (optional - you may want to keep for analytics)
            swipes_collection = self.db.swipes
            await swipes_collection.update_many(
                {"user_id": user_id},
                {"$set": {"user_deleted": True, "updated_at": datetime.utcnow()}}
            )
            
            # Mark matches as deleted (optional)
            kundli_matches_collection = self.db.kundli_matches
            await kundli_matches_collection.update_many(
                {"$or": [{"user_id": user_id}, {"matched_user_id": user_id}]},
                {"$set": {"user_deleted": True, "updated_at": datetime.utcnow()}}
            )
            
            print(f"Cleaned up related data for user {user_id}")
            
        except Exception as e:
            print(f"Error cleaning up user related data: {e}")
            # Don't fail the deletion if cleanup fails
    
    async def get_deleted_profile(self, deleted_profile_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve a deleted profile by its ID
        
        Args:
            deleted_profile_id: ID of the deleted profile document
        
        Returns:
            Deleted profile document or None
        """
        try:
            deleted_profile = await self.deleted_profiles_collection.find_one(
                {"_id": ObjectId(deleted_profile_id)}
            )
            return deleted_profile
        except Exception as e:
            print(f"Error retrieving deleted profile: {e}")
            return None
    
    async def get_deleted_profiles_by_email(self, email: str) -> list:
        """
        Get all deleted profiles for a specific email
        
        Useful for checking if a user has deleted their account before
        """
        try:
            deleted_profiles = await self.deleted_profiles_collection.find(
                {"deletion_metadata.user_email": email}
            ).to_list(length=None)
            return deleted_profiles
        except Exception as e:
            print(f"Error retrieving deleted profiles by email: {e}")
            return []

