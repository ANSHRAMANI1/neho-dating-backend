from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from contextlib import asynccontextmanager
import os
from app.core.config import settings
from app.core.database import connect_to_mongo, close_mongo_connection, is_database_connected, get_database
from app.core.redis_client import redis_client
from app.core.redis_websocket_manager import redis_ws_manager
from app.core.indexes import ensure_indexes
from app.core.firebase import initialize_firebase
from app.api.v1.router import api_router
from app.middleware.database_check import DatabaseCheckMiddleware
from app.middleware.request_timing import RequestTimingMiddleware
from app.core.logging_config import setup_logging
from app.cronjobs.scheduler import init_scheduler, shutdown_scheduler
import logging

# Setup logging (all logs go to files, terminal output suppressed)
setup_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan events

    Handles startup and shutdown gracefully, allowing the server to start
    even if MongoDB connection fails (degraded mode)
    """
    # Startup
    logger.info("🚀 Starting application...")

    # Try to connect to MongoDB
    try:
        db_connected = await connect_to_mongo()
        if db_connected:
            logger.info("✅ MongoDB connection established")

            # Ensure all indexes are created (automatic optimization)
            try:
                db = get_database()
                await ensure_indexes(db)
            except Exception as idx_error:
                logger.warning(f"⚠️  Index creation warning: {idx_error}")
        else:
            logger.warning("⚠️  MongoDB connection failed - Server running in DEGRADED MODE")
            logger.warning("   Database-dependent endpoints will return 503 Service Unavailable")
    except Exception as e:
        logger.error(f"❌ Unexpected error during MongoDB connection: {e}")
        logger.warning("⚠️  Server running in DEGRADED MODE")

    # Try to connect to Redis (non-blocking)
    try:
        await redis_client.connect()
        logger.info("✅ Redis connection established")

        # Start Redis pub/sub for WebSocket broadcasting
        try:
            await redis_ws_manager.start_pubsub()
            logger.info("✅ Redis WebSocket pub/sub started")
        except Exception as pubsub_error:
            logger.warning(f"⚠️  Redis pub/sub failed to start: {pubsub_error}")
            logger.warning("   WebSocket broadcasting will use fallback mode")
    except Exception as e:
        logger.error(f"❌ Redis connection failed: {e}")
        logger.warning("   Caching will be disabled")

    # Initialize Firebase Admin SDK for push notifications
    try:
        firebase_initialized = initialize_firebase()
        if not firebase_initialized:
            logger.warning("⚠️  Firebase Admin SDK initialization failed")
            logger.warning("   Push notifications will not be available")
    except Exception as e:
        logger.error(f"❌ Firebase initialization error: {e}")
        logger.warning("   Push notifications will not be available")

    # Initialize Cronjob Scheduler
    try:
        init_scheduler()
        logger.info("✅ Cronjob scheduler initialized")
    except Exception as e:
        logger.error(f"❌ Cronjob scheduler initialization error: {e}")
        logger.warning("   Scheduled tasks will not run")

    logger.info("✅ Application startup complete")

    yield

    # Shutdown
    logger.info("🛑 Shutting down application...")

    # Shutdown cronjob scheduler
    try:
        shutdown_scheduler()
        logger.info("✅ Cronjob scheduler shut down")
    except Exception as e:
        logger.error(f"❌ Error shutting down cronjob scheduler: {e}")

    try:
        await close_mongo_connection()
        logger.info("✅ MongoDB connection closed")
    except Exception as e:
        logger.error(f"❌ Error closing MongoDB connection: {e}")

    try:
        # Stop Redis pub/sub first
        await redis_ws_manager.stop_pubsub()
        logger.info("✅ Redis WebSocket pub/sub stopped")
    except Exception as e:
        logger.error(f"❌ Error stopping Redis pub/sub: {e}")

    try:
        await redis_client.close()
        logger.info("✅ Redis connection closed")
    except Exception as e:
        logger.error(f"❌ Error closing Redis connection: {e}")

    logger.info("✅ Application shutdown complete")


# Create FastAPI applications
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="A modern dating app with Google and Apple authentication",
    lifespan=lifespan
)


# Global exception handler for database connection errors
@app.exception_handler(RuntimeError)
async def database_exception_handler(request: Request, exc: RuntimeError):
    """
    Handle database connection errors gracefully

    Returns 503 Service Unavailable when database is not connected
    """
    if "Database is not connected" in str(exc):
        logger.error(f"Database unavailable for request: {request.url.path}")
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "status_code": 503,
                "message": "Database service is temporarily unavailable",
                "detail": "The server is running in degraded mode. Please try again later.",
                "error": "SERVICE_UNAVAILABLE"
            }
        )
    # Re-raise other RuntimeErrors
    raise exc


# Add Request Timing Middleware (FIRST - to capture total time including all middleware)
app.add_middleware(RequestTimingMiddleware)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Add database check middleware (checks DB connectivity before processing requests)
app.add_middleware(DatabaseCheckMiddleware)

# Include API router
app.include_router(api_router, prefix="/api/v1")


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "Welcome to Neho Dating App API",
        "version": settings.APP_VERSION,
        "docs": "/docs",
        "database_status": "connected" if is_database_connected() else "disconnected"
    }


@app.get("/health")
async def health_check():
    """
    Health check endpoint

    Returns the health status of the application and its dependencies
    """
    db_connected = is_database_connected()

    # Determine overall health status
    overall_status = "healthy" if db_connected else "degraded"
    status_code = status.HTTP_200_OK if db_connected else status.HTTP_503_SERVICE_UNAVAILABLE

    response = {
        "status": overall_status,
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "services": {
            "database": "connected" if db_connected else "disconnected",
            "api": "operational"
        }
    }

    if not db_connected:
        response["warning"] = "Server is running in degraded mode - database unavailable"

    return JSONResponse(
        status_code=status_code,
        content=response
    )


@app.get("/.well-known/assetlinks.json")
async def get_assetlinks():
    """
    Serve assetlinks.json for Android App Links verification

    This endpoint is required for Android App Links to work properly.
    It verifies that your app is authorized to open links for your domain.

    More info: https://developer.android.com/training/app-links/verify-android-applinks
    """
    # Get the absolute path to assetlinks.json file
    assetlinks_path = os.path.join(os.path.dirname(__file__), "assetlinks.json")

    # Check if file exists
    if not os.path.exists(assetlinks_path):
        logger.error(f"assetlinks.json not found at {assetlinks_path}")
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": "assetlinks.json not found"}
        )

    # Return the file with correct content-type
    return FileResponse(
        path=assetlinks_path,
        media_type="application/json",
        headers={
            "Cache-Control": "public, max-age=3600",  # Cache for 1 hour
            "Access-Control-Allow-Origin": "*"  # Allow cross-origin requests
        }
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.DEBUG
    )

