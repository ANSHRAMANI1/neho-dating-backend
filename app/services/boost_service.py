"""
Boost Count Service

Manages user boost count operations
"""

from motor.motor_asyncio import AsyncIOMotorDatabase
from typing import Dict, Any, Optional, List
from datetime import datetime
from bson import ObjectId
import logging

logger = logging.getLogger(__name__)


class BoostService:
    """Service for managing user boost counts"""
    
    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db
        self.users_collection = db.users
        self.boost_history_collection = db.boost_history
    
    async def add_boost_count(
        self,
        user_id: str,
        counts: int,
        reason: Optional[str] = None,
        source: str = "manual"
    ) -> Dict[str, Any]:
        """
        Add boost count to user's account
        
        Args:
            user_id: User ID
            counts: Number of boosts to add (must be positive)
            reason: Optional reason for adding boosts
            source: Source of addition (manual, subscription, etc.)
            
        Returns:
            Dict with success status and updated boost info
        """
        try:
            if counts <= 0:
                return {
                    "success": False,
                    "error": "Counts must be positive"
                }
            
            # Update user's boost count
            result = await self.users_collection.find_one_and_update(
                {"_id": ObjectId(user_id)},
                {
                    "$inc": {"boost_count": counts},
                    "$set": {"updated_at": datetime.utcnow()}
                },
                return_document=True
            )
            
            if not result:
                return {
                    "success": False,
                    "error": "User not found"
                }
            
            # Log the transaction in boost history
            history_entry = {
                "user_id": user_id,
                "transaction_type": "add",
                "counts": counts,
                "reason": reason or f"Boosts added via {source}",
                "source": source,
                "balance_after": result.get("boost_count", 0),
                "created_at": datetime.utcnow()
            }
            await self.boost_history_collection.insert_one(history_entry)
            
            return {
                "success": True,
                "message": f"Successfully added {counts} boost(s)",
                "boost_count": result.get("boost_count", 0),
                "counts_added": counts,
                "reason": reason
            }
        except Exception as e:
            logger.error(f"Error adding boost count for {user_id}: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    async def deduct_boost_count(
        self,
        user_id: str,
        counts: int,
        reason: Optional[str] = None,
        source: str = "manual"
    ) -> Dict[str, Any]:
        """
        Deduct boost count from user's account
        
        Args:
            user_id: User ID
            counts: Number of boosts to deduct (must be positive)
            reason: Optional reason for deducting boosts
            source: Source of deduction (manual, usage, etc.)
            
        Returns:
            Dict with success status and updated boost info
        """
        try:
            if counts <= 0:
                return {
                    "success": False,
                    "error": "Counts must be positive"
                }
            
            # Check current balance
            user = await self.users_collection.find_one(
                {"_id": ObjectId(user_id)},
                {"boost_count": 1}
            )
            
            if not user:
                return {
                    "success": False,
                    "error": "User not found"
                }
            
            current_count = user.get("boost_count", 0)
            if current_count < counts:
                return {
                    "success": False,
                    "error": f"Insufficient boosts. Current balance: {current_count}, Required: {counts}"
                }
            
            # Deduct boost count
            result = await self.users_collection.find_one_and_update(
                {"_id": ObjectId(user_id)},
                {
                    "$inc": {"boost_count": -counts},
                    "$set": {"updated_at": datetime.utcnow()}
                },
                return_document=True
            )
            
            # Log the transaction in boost history
            history_entry = {
                "user_id": user_id,
                "transaction_type": "deduct",
                "counts": -counts,  # Negative to indicate deduction
                "reason": reason or f"Boosts deducted via {source}",
                "source": source,
                "balance_after": result.get("boost_count", 0),
                "created_at": datetime.utcnow()
            }
            await self.boost_history_collection.insert_one(history_entry)
            
            return {
                "success": True,
                "message": f"Successfully deducted {counts} boost(s)",
                "boost_count": result.get("boost_count", 0),
                "counts_deducted": counts,
                "reason": reason
            }
        except Exception as e:
            logger.error(f"Error deducting boost count for {user_id}: {e}")
            return {
                "success": False,
                "error": str(e)
            }

    async def get_boost_history(
        self,
        user_id: str,
        limit: int = 50,
        exclude_transaction_ids: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """
        Get boost transaction history for a user with pagination support

        Args:
            user_id: User ID
            limit: Maximum number of records to return
            exclude_transaction_ids: List of transaction IDs to exclude (for pagination)

        Returns:
            List of boost transactions
        """
        try:
            # Build query filter
            query_filter = {"user_id": user_id}

            # Exclude already shown transactions (for pagination)
            if exclude_transaction_ids:
                query_filter["_id"] = {"$nin": [ObjectId(tid) for tid in exclude_transaction_ids]}

            cursor = self.boost_history_collection.find(
                query_filter
            ).sort("created_at", -1).limit(limit)

            history = await cursor.to_list(length=limit)

            # Convert ObjectId to string
            for entry in history:
                entry["_id"] = str(entry["_id"])

            return history
        except Exception as e:
            logger.error(f"Error getting boost history for {user_id}: {e}")
            return []

