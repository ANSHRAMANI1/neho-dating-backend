"""
Compatibility Cache Service

This service handles caching of compatibility comparison results to avoid
regenerating AI compatibility data for the same user pairs.
"""

from motor.motor_asyncio import AsyncIOMotorDatabase
from typing import Dict, Any, Optional, Tuple
from datetime import datetime, date, time
import hashlib
import json


class CompatibilityCacheService:
    """Service for caching compatibility comparison results"""

    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db
        self.cache_collection = db.compatibility_comparisons

    def _serialize_for_json(self, obj: Any) -> Any:
        """
        Recursively convert date/time objects to strings for JSON serialization

        Args:
            obj: Object to serialize (can be dict, list, date, time, etc.)

        Returns:
            JSON-serializable version of the object
        """
        if isinstance(obj, (datetime, date)):
            return obj.strftime("%Y-%m-%d") if isinstance(obj, date) else obj.isoformat()
        elif isinstance(obj, time):
            return obj.strftime("%H:%M:%S")
        elif isinstance(obj, dict):
            return {key: self._serialize_for_json(value) for key, value in obj.items()}
        elif isinstance(obj, list):
            return [self._serialize_for_json(item) for item in obj]
        else:
            return obj

    def _generate_cache_key(
        self,
        current_user_id: str,
        matched_user_id: Optional[str] = None,
        matched_user_birth_data: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Generate a unique cache key for the comparison

        The cache key is based on:
        - current_user_id
        - matched_user_id (if provided)
        - matched_user_birth_data (if provided)

        Returns:
            MD5 hash of the comparison parameters
        """
        if matched_user_id:
            # For registered user comparison: sort IDs to ensure same key regardless of order
            user_ids = sorted([current_user_id, matched_user_id])
            key_data = {
                "type": "registered_users",
                "user_ids": user_ids
            }
        else:
            # For birth data comparison: include current_user_id and birth data
            # Serialize birth data to handle date/time objects
            serialized_birth_data = self._serialize_for_json(matched_user_birth_data)
            key_data = {
                "type": "birth_data",
                "current_user_id": current_user_id,
                "birth_data": serialized_birth_data
            }

        # Convert to JSON string and generate MD5 hash
        key_string = json.dumps(key_data, sort_keys=True)
        cache_key = hashlib.md5(key_string.encode()).hexdigest()

        return cache_key
    
    async def get_cached_comparison(
        self,
        current_user_id: str,
        matched_user_id: Optional[str] = None,
        matched_user_birth_data: Optional[Dict[str, Any]] = None
    ) -> Optional[Dict[str, Any]]:
        """
        Get cached compatibility comparison result
        
        Args:
            current_user_id: ID of the current user
            matched_user_id: ID of the matched user (if registered)
            matched_user_birth_data: Birth data of matched user (if not registered)
        
        Returns:
            Cached comparison result or None if not found
        """
        try:
            cache_key = self._generate_cache_key(
                current_user_id,
                matched_user_id,
                matched_user_birth_data
            )
            
            cached_result = await self.cache_collection.find_one({"cache_key": cache_key})
            
            if cached_result:
                print(f"✅ Cache HIT for key: {cache_key}")
                return cached_result.get("comparison_result")
            else:
                print(f"❌ Cache MISS for key: {cache_key}")
                return None
                
        except Exception as e:
            print(f"Error getting cached comparison: {e}")
            return None
    
    async def store_comparison(
        self,
        current_user_id: str,
        matched_user_id: Optional[str] = None,
        matched_user_birth_data: Optional[Dict[str, Any]] = None,
        comparison_result: Dict[str, Any] = None,
        request_data: Dict[str, Any] = None
    ) -> Tuple[bool, str]:
        """
        Store compatibility comparison result in cache
        
        Args:
            current_user_id: ID of the current user
            matched_user_id: ID of the matched user (if registered)
            matched_user_birth_data: Birth data of matched user (if not registered)
            comparison_result: The compatibility comparison result
            request_data: Original request data
        
        Returns:
            Tuple[bool, str]: (success, message)
        """
        try:
            cache_key = self._generate_cache_key(
                current_user_id,
                matched_user_id,
                matched_user_birth_data
            )

            # Serialize all data to handle date/time objects
            serialized_birth_data = self._serialize_for_json(matched_user_birth_data) if matched_user_birth_data else None
            serialized_comparison_result = self._serialize_for_json(comparison_result) if comparison_result else None
            serialized_request_data = self._serialize_for_json(request_data) if request_data else None

            # Check if document already exists
            existing_doc = await self.cache_collection.find_one({"cache_key": cache_key})

            if existing_doc:
                # Update existing document
                await self.cache_collection.update_one(
                    {"cache_key": cache_key},
                    {
                        "$set": {
                            "comparison_result": serialized_comparison_result,
                            "last_accessed_at": datetime.utcnow()
                        },
                        "$inc": {"access_count": 1}
                    }
                )
                print(f"✅ Updated existing cache entry with key: {cache_key}")
            else:
                # Insert new document
                cache_doc = {
                    "cache_key": cache_key,
                    "current_user_id": current_user_id,
                    "matched_user_id": matched_user_id,
                    "matched_user_birth_data": serialized_birth_data,
                    "comparison_result": serialized_comparison_result,
                    "request_data": serialized_request_data,
                    "created_at": datetime.utcnow(),
                    "last_accessed_at": datetime.utcnow(),
                    "access_count": 1
                }
                await self.cache_collection.insert_one(cache_doc)
                print(f"✅ Stored new comparison in cache with key: {cache_key}")

            return True, "Comparison result cached successfully"
            
        except Exception as e:
            print(f"Error storing comparison in cache: {e}")
            return False, f"Failed to cache comparison: {str(e)}"
    
    async def update_access_stats(self, cache_key: str) -> None:
        """
        Update access statistics for a cached comparison
        
        Args:
            cache_key: The cache key to update
        """
        try:
            await self.cache_collection.update_one(
                {"cache_key": cache_key},
                {
                    "$inc": {"access_count": 1},
                    "$currentDate": {"last_accessed_at": True}
                }
            )
        except Exception as e:
            print(f"Error updating access stats: {e}")

