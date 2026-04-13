"""
Request Timing Middleware
Tracks total request processing time including all middleware overhead
"""

import time
import logging
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response
from typing import Callable

logger = logging.getLogger(__name__)


class RequestTimingMiddleware(BaseHTTPMiddleware):
    """
    Middleware to track total request processing time
    
    This captures the FULL request lifecycle including:
    - Network time (client → server)
    - All middleware processing (CORS, Auth, Database check, etc.)
    - Request parsing & validation
    - Endpoint execution
    - Response serialization
    - Network time (server → client)
    """
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """
        Process request and track timing

        Args:
            request: Incoming HTTP request
            call_next: Next middleware/endpoint in chain

        Returns:
            HTTP response with timing headers
        """
        # Start timing
        start_time = time.time()

        # Extract request info
        method = request.method
        path = request.url.path
        client_host = request.client.host if request.client else "unknown"

        # Log request start (only for API endpoints, not static files)
        if path.startswith("/api/"):
            logger.info(f"🌐 [{method}] {path} - Request started from {client_host}")

        # Process request through middleware chain and endpoint
        try:
            # Time before calling next middleware/endpoint
            before_next = time.time()

            response = await call_next(request)

            # Time after endpoint execution
            after_next = time.time()

            # Calculate times
            total_time_ms = (after_next - start_time) * 1000
            endpoint_time_ms = (after_next - before_next) * 1000
            middleware_overhead_ms = total_time_ms - endpoint_time_ms

            # Add timing headers to response
            response.headers["X-Total-Time"] = f"{total_time_ms:.2f}ms"
            response.headers["X-Endpoint-Time"] = f"{endpoint_time_ms:.2f}ms"
            response.headers["X-Middleware-Overhead"] = f"{middleware_overhead_ms:.2f}ms"

            # Log completion with timing (only for API endpoints)
            if path.startswith("/api/"):
                status_code = response.status_code

                # Color-code based on time
                if total_time_ms < 100:
                    emoji = "⚡"  # Very fast
                elif total_time_ms < 500:
                    emoji = "✅"  # Fast
                elif total_time_ms < 1000:
                    emoji = "⚠️"   # Moderate
                else:
                    emoji = "🐌"  # Slow

                logger.info(
                    f"{emoji} [{method}] {path} - "
                    f"Status: {status_code} - "
                    f"Total: {total_time_ms:.2f}ms "
                    f"(Endpoint: {endpoint_time_ms:.2f}ms + Middleware: {middleware_overhead_ms:.2f}ms)"
                )

                # Log detailed breakdown for slow requests
                if total_time_ms > 1000:
                    logger.warning(
                        f"🐌 SLOW REQUEST DETECTED:\n"
                        f"   Method: {method}\n"
                        f"   Path: {path}\n"
                        f"   Status: {status_code}\n"
                        f"   Total Time: {total_time_ms:.2f}ms\n"
                        f"   Endpoint Time: {endpoint_time_ms:.2f}ms\n"
                        f"   Middleware Overhead: {middleware_overhead_ms:.2f}ms\n"
                        f"   Client: {client_host}\n"
                        f"   ⚠️  This request took longer than 1 second!"
                    )

            return response

        except Exception as e:
            # Calculate time even on error
            total_time_ms = (time.time() - start_time) * 1000

            if path.startswith("/api/"):
                logger.error(
                    f"❌ [{method}] {path} - "
                    f"Error: {str(e)} - "
                    f"Time: {total_time_ms:.2f}ms"
                )

            # Re-raise exception to be handled by FastAPI
            raise

