"""
Compliment Count Service

Manages user compliment count operations
"""

from motor.motor_asyncio import AsyncIOMotorDatabase
from typing import Dict, Any, Optional, List
from datetime import datetime
from bson import ObjectId
import logging

logger = logging.getLogger(__name__)


class ComplimentService:
    """Service for managing user compliment counts"""
    
    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db
        self.users_collection = db.users
        self.compliment_history_collection = db.compliment_history
    
    async def add_compliment_count(
        self,
        user_id: str,
        counts: int,
        reason: Optional[str] = None,
        source: str = "manual"
    ) -> Dict[str, Any]:
        """
        Add compliment count to user's account
        
        Args:
            user_id: User ID
            counts: Number of compliments to add (must be positive)
            reason: Optional reason for adding compliments
            source: Source of addition (manual, subscription, etc.)
            
        Returns:
            Dict with success status and updated compliment info
        """
        try:
            if counts <= 0:
                return {
                    "success": False,
                    "error": "Counts must be positive"
                }
            
            # Update user's compliment count
            result = await self.users_collection.find_one_and_update(
                {"_id": ObjectId(user_id)},
                {
                    "$inc": {"compliment_count": counts},
                    "$set": {"updated_at": datetime.utcnow()}
                },
                return_document=True
            )
            
            if not result:
                return {
                    "success": False,
                    "error": "User not found"
                }
            
            # Log the transaction in compliment history
            history_entry = {
                "user_id": user_id,
                "transaction_type": "add",
                "counts": counts,
                "reason": reason or f"Compliments added via {source}",
                "source": source,
                "balance_after": result.get("compliment_count", 0),
                "created_at": datetime.utcnow()
            }
            await self.compliment_history_collection.insert_one(history_entry)
            
            return {
                "success": True,
                "message": f"Successfully added {counts} compliment(s)",
                "compliment_count": result.get("compliment_count", 0),
                "counts_added": counts,
                "reason": reason
            }
        except Exception as e:
            logger.error(f"Error adding compliment count for {user_id}: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    async def deduct_compliment_count(
        self,
        user_id: str,
        counts: int,
        reason: Optional[str] = None,
        source: str = "manual"
    ) -> Dict[str, Any]:
        """
        Deduct compliment count from user's account
        
        Args:
            user_id: User ID
            counts: Number of compliments to deduct (must be positive)
            reason: Optional reason for deducting compliments
            source: Source of deduction (manual, usage, etc.)
            
        Returns:
            Dict with success status and updated compliment info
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
                {"compliment_count": 1}
            )
            
            if not user:
                return {
                    "success": False,
                    "error": "User not found"
                }
            
            current_count = user.get("compliment_count", 0)
            if current_count < counts:
                return {
                    "success": False,
                    "error": f"Insufficient compliments. Current balance: {current_count}, Required: {counts}"
                }
            
            # Deduct compliment count
            result = await self.users_collection.find_one_and_update(
                {"_id": ObjectId(user_id)},
                {
                    "$inc": {"compliment_count": -counts},
                    "$set": {"updated_at": datetime.utcnow()}
                },
                return_document=True
            )
            
            # Log the transaction in compliment history
            history_entry = {
                "user_id": user_id,
                "transaction_type": "deduct",
                "counts": -counts,  # Negative to indicate deduction
                "reason": reason or f"Compliments deducted via {source}",
                "source": source,
                "balance_after": result.get("compliment_count", 0),
                "created_at": datetime.utcnow()
            }
            await self.compliment_history_collection.insert_one(history_entry)
            
            return {
                "success": True,
                "message": f"Successfully deducted {counts} compliment(s)",
                "compliment_count": result.get("compliment_count", 0),
                "counts_deducted": counts,
                "reason": reason
            }
        except Exception as e:
            logger.error(f"Error deducting compliment count for {user_id}: {e}")
            return {
                "success": False,
                "error": str(e)
            }

    async def get_compliment_history(
        self,
        user_id: str,
        limit: int = 50,
        exclude_transaction_ids: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """
        Get compliment transaction history for a user with pagination support

        Args:
            user_id: User ID
            limit: Maximum number of records to return
            exclude_transaction_ids: List of transaction IDs to exclude (for pagination)

        Returns:
            List of compliment transactions
        """
        try:
            # Build query filter
            query_filter = {"user_id": user_id}

            # Exclude already shown transactions (for pagination)
            if exclude_transaction_ids:
                query_filter["_id"] = {"$nin": [ObjectId(tid) for tid in exclude_transaction_ids]}

            cursor = self.compliment_history_collection.find(
                query_filter
            ).sort("created_at", -1).limit(limit)

            history = await cursor.to_list(length=limit)

            # Convert ObjectId to string
            for entry in history:
                entry["_id"] = str(entry["_id"])

            return history
        except Exception as e:
            logger.error(f"Error getting compliment history for {user_id}: {e}")
            return []

