from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from app.core.config import settings
from typing import Optional


class Database:
    """Simple MongoDB database connection manager"""

    client: Optional[AsyncIOMotorClient] = None
    db: Optional[AsyncIOMotorDatabase] = None


db = Database()


async def connect_to_mongo():
    """
    ULTRA-OPTIMIZED MongoDB connection with aggressive connection pooling for maximum performance

    Read Preference:
    - Development: 'nearest' (read from nearest replica, faster for dev)
    - Production: 'primary' (read from primary, ensures consistency)

    Returns:
        bool: True if connected successfully, False otherwise
    """
    print("Connecting to MongoDB...")
    print(f"   - Environment: {settings.ENVIRONMENT}")
    print(f"   - Read Preference: {settings.mongodb_read_preference}")

    try:
        # Map read preference string to the correct value
        # Use string values that Motor/PyMongo accepts directly
        read_pref_map = {
            "primary": "primary",
            "primaryPreferred": "primaryPreferred",
            "secondary": "secondary",
            "secondaryPreferred": "secondaryPreferred",
            "nearest": "nearest",
        }

        read_preference = read_pref_map.get(
            settings.mongodb_read_preference,
            "primary"
        )

        # ULTRA-OPTIMIZED connection settings for maximum performance
        db.client = AsyncIOMotorClient(
            settings.MONGODB_URL,
            maxPoolSize=100,             # Increased: Max connections in pool (more concurrent requests)
            minPoolSize=20,              # Increased: Min connections to maintain (avoid connection overhead)
            maxIdleTimeMS=300000,        # Increased: Keep connections alive longer (5 minutes)
            serverSelectionTimeoutMS=3000,  # Reduced: Fail fast if server unavailable (3s)
            connectTimeoutMS=5000,       # Reduced: Faster connection timeout (5s)
            socketTimeoutMS=10000,       # Reduced: Faster socket timeout (10s)
            waitQueueTimeoutMS=2000,     # NEW: Max time to wait for connection from pool (2s)
            retryWrites=True,            # NEW: Retry failed writes automatically
            retryReads=True,             # NEW: Retry failed reads automatically
            compressors='zlib',          # Use only zlib (snappy requires python-snappy package)
            readPreference=read_preference,  # Environment-based read preference
        )
        db.db = db.client[settings.MONGODB_DB_NAME]

        # Test the connection
        await db.client.admin.command('ping')

        print("✅ Connected to MongoDB successfully!")
        print(f"   - Database: {settings.MONGODB_DB_NAME}")
        print(f"   - Connection pool: 20-100 connections (ULTRA-OPTIMIZED)")
        print(f"   - Compression: zlib")
        print(f"   - Retry: enabled")
        print(f"   - Read Preference: {read_preference}")

        return True

    except Exception as e:
        print(f"❌ Failed to connect to MongoDB: {e}")
        return False





async def close_mongo_connection():
    """Close MongoDB connection"""
    print("Closing MongoDB connection...")

    if db.client:
        db.client.close()
        db.client = None
        db.db = None

    print("MongoDB connection closed!")


def get_database() -> AsyncIOMotorDatabase:
    """
    Get database instance

    Raises:
        RuntimeError: If database is not connected
    """
    if db.db is None:
        raise RuntimeError(
            "Database is not connected. "
            "Please check MongoDB connection and restart the server."
        )
    return db.db


def is_database_connected() -> bool:
    """
    Check if database is connected

    Returns:
        bool: True if database is connected, False otherwise
    """
    return db.db is not None and db.client is not None

