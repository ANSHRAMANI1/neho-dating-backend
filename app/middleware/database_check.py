"""
Middleware to check database connectivity before processing requests
"""
from fastapi import Request, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from app.core.database import is_database_connected
import logging

logger = logging.getLogger(__name__)


class DatabaseCheckMiddleware(BaseHTTPMiddleware):
    """
    Middleware to check if database is connected before processing requests
    
    Allows certain endpoints to work without database (health check, root, docs)
    Returns 503 Service Unavailable for other endpoints when database is down
    """
    
    # Endpoints that don't require database connection
    ALLOWED_WITHOUT_DB = {
        "/",
        "/health",
        "/docs",
        "/redoc",
        "/openapi.json",
    }
    
    async def dispatch(self, request: Request, call_next):
        """
        Check database connectivity before processing request
        
        Args:
            request: The incoming request
            call_next: The next middleware or route handler
            
        Returns:
            Response from the next handler or 503 error
        """
        # Allow certain endpoints without database
        if request.url.path in self.ALLOWED_WITHOUT_DB:
            return await call_next(request)
        
        # Allow static files and docs
        if request.url.path.startswith("/static") or request.url.path.startswith("/docs"):
            return await call_next(request)
        
        # Check if database is connected
        if not is_database_connected():
            logger.warning(f"Database unavailable - rejecting request to {request.url.path}")
            return JSONResponse(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                content={
                    "status_code": 503,
                    "message": "Database service is temporarily unavailable",
                    "detail": "The server is running in degraded mode. Please try again later.",
                    "error": "SERVICE_UNAVAILABLE",
                    "path": request.url.path
                }
            )
        
        # Database is connected, proceed with request
        return await call_next(request)

