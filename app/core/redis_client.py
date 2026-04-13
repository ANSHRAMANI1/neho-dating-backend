"""
Redis client for caching and session management

This module provides a Redis client with connection pooling for:
- User profile caching
- Match data caching
- Session management
- Rate limiting
"""
import json
import redis.asyncio as redis
from typing import Optional, Any
from app.core.config import settings


class RedisClient:
    """Redis client with connection pooling"""
    
    def __init__(self):
        self.client: Optional[redis.Redis] = None
        self.enabled = False
    
    async def connect(self):
        """Connect to Redis with connection pooling"""
        try:
            # Get Redis configuration from environment
            redis_host = getattr(settings, 'REDIS_HOST', 'localhost')
            redis_port = getattr(settings, 'REDIS_PORT', 6379)
            redis_db = getattr(settings, 'REDIS_DB', 0)
            redis_password = getattr(settings, 'REDIS_PASSWORD', None)
            
            print(f"Connecting to Redis at {redis_host}:{redis_port}...")
            
            # Create Redis connection pool
            self.client = redis.Redis(
                host=redis_host,
                port=redis_port,
                db=redis_db,
                password=redis_password,
                decode_responses=True,  # Automatically decode responses to strings
                max_connections=50,  # Connection pool size
                socket_connect_timeout=5,  # 5 seconds connection timeout
                socket_timeout=5,  # 5 seconds socket timeout
                retry_on_timeout=True,  # Retry on timeout
                health_check_interval=30,  # Health check every 30 seconds
            )
            
            # Test connection
            await self.client.ping()
            self.enabled = True
            print("✅ Connected to Redis successfully!")
            print(f"   - Host: {redis_host}:{redis_port}")
            print(f"   - Database: {redis_db}")
            print(f"   - Max Connections: 50")
            
        except Exception as e:
            print(f"⚠️  Redis connection failed: {e}")
            print("   Application will continue without caching")
            self.enabled = False
            self.client = None
    
    async def close(self):
        """Close Redis connection"""
        if self.client:
            await self.client.close()
            print("Redis connection closed!")
    
    async def get(self, key: str) -> Optional[Any]:
        """
        Get value from Redis cache
        
        Args:
            key: Cache key
            
        Returns:
            Cached value or None if not found or Redis is disabled
        """
        if not self.enabled or not self.client:
            return None
        
        try:
            value = await self.client.get(key)
            if value:
                # Try to parse as JSON
                try:
                    return json.loads(value)
                except json.JSONDecodeError:
                    return value
            return None
        except Exception as e:
            print(f"Redis GET error for key '{key}': {e}")
            return None
    
    async def set(
        self,
        key: str,
        value: Any,
        expire: Optional[int] = None
    ) -> bool:
        """
        Set value in Redis cache
        
        Args:
            key: Cache key
            value: Value to cache (will be JSON serialized if dict/list)
            expire: Expiration time in seconds (optional)
            
        Returns:
            True if successful, False otherwise
        """
        if not self.enabled or not self.client:
            return False
        
        try:
            # Serialize value if it's a dict or list
            if isinstance(value, (dict, list)):
                value = json.dumps(value)
            
            if expire:
                await self.client.setex(key, expire, value)
            else:
                await self.client.set(key, value)
            
            return True
        except Exception as e:
            print(f"Redis SET error for key '{key}': {e}")
            return False
    
    async def delete(self, key: str) -> bool:
        """
        Delete key from Redis cache
        
        Args:
            key: Cache key to delete
            
        Returns:
            True if successful, False otherwise
        """
        if not self.enabled or not self.client:
            return False
        
        try:
            await self.client.delete(key)
            return True
        except Exception as e:
            print(f"Redis DELETE error for key '{key}': {e}")
            return False
    
    async def delete_pattern(self, pattern: str) -> int:
        """
        Delete all keys matching a pattern
        
        Args:
            pattern: Pattern to match (e.g., "user:*")
            
        Returns:
            Number of keys deleted
        """
        if not self.enabled or not self.client:
            return 0
        
        try:
            keys = []
            async for key in self.client.scan_iter(match=pattern):
                keys.append(key)
            
            if keys:
                return await self.client.delete(*keys)
            return 0
        except Exception as e:
            print(f"Redis DELETE_PATTERN error for pattern '{pattern}': {e}")
            return 0
    
    async def exists(self, key: str) -> bool:
        """
        Check if key exists in Redis
        
        Args:
            key: Cache key
            
        Returns:
            True if key exists, False otherwise
        """
        if not self.enabled or not self.client:
            return False
        
        try:
            return await self.client.exists(key) > 0
        except Exception as e:
            print(f"Redis EXISTS error for key '{key}': {e}")
            return False
    
    async def expire(self, key: str, seconds: int) -> bool:
        """
        Set expiration time for a key
        
        Args:
            key: Cache key
            seconds: Expiration time in seconds
            
        Returns:
            True if successful, False otherwise
        """
        if not self.enabled or not self.client:
            return False
        
        try:
            return await self.client.expire(key, seconds)
        except Exception as e:
            print(f"Redis EXPIRE error for key '{key}': {e}")
            return False
    
    async def increment(self, key: str, amount: int = 1) -> Optional[int]:
        """
        Increment a counter
        
        Args:
            key: Cache key
            amount: Amount to increment by (default: 1)
            
        Returns:
            New value after increment, or None if failed
        """
        if not self.enabled or not self.client:
            return None
        
        try:
            return await self.client.incrby(key, amount)
        except Exception as e:
            print(f"Redis INCREMENT error for key '{key}': {e}")
            return None


# Global Redis client instance
redis_client = RedisClient()


async def get_redis_client() -> RedisClient:
    """Get Redis client instance"""
    return redis_client


# Cache key generators
def get_user_cache_key(user_id: str) -> str:
    """Generate cache key for user profile"""
    return f"user:{user_id}"


def get_matches_cache_key(user_id: str) -> str:
    """Generate cache key for user's matches"""
    return f"matches:{user_id}"


def get_top_matches_cache_key(user_id: str, limit: int) -> str:
    """Generate cache key for user's top matches"""
    return f"top_matches:{user_id}:{limit}"


def get_swipe_profiles_cache_key(user_id: str, limit: int) -> str:
    """Generate cache key for swipe profiles"""
    return f"swipe_profiles:{user_id}:{limit}"

