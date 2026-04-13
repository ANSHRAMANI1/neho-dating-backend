#!/usr/bin/env python3
"""
Neho Dating App Server
Production-ready server configuration with uvicorn
"""

import uvicorn
import sys
import os
import argparse
from app.core.config import settings


def find_available_port(start_port=8000, max_attempts=10):
    """Find an available port starting from start_port"""
    import socket

    for port in range(start_port, start_port + max_attempts):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind(('', port))
                return port
        except OSError:
            continue
    return None


def run_server(port=None, host="0.0.0.0"):
    """Run the FastAPI server with uvicorn"""

    # Determine port
    if port is None:
        port = int(os.getenv("PORT", 8000))

    # Try to find available port if specified port is in use
    available_port = find_available_port(port)
    if available_port is None:
        print(f"❌ Could not find an available port starting from {port}")
        sys.exit(1)

    if available_port != port:
        print(f"⚠️  Port {port} is in use, using port {available_port} instead")
        port = available_port

    # Server configuration
    config = {
        "app": "main:app",
        "host": host,
        "port": port,
        "reload": settings.DEBUG,
        "log_level": "info" if not settings.DEBUG else "debug",
        "access_log": True,
        "use_colors": True,
    }
    
    # Additional production settings
    if not settings.DEBUG:
        config.update({
            "workers": 4,  # Number of worker processes
            "loop": "uvloop",  # Use uvloop for better performance
            "http": "httptools",  # Use httptools for better performance
        })
    
    print("=" * 60)
    print(f"🚀 Starting {settings.APP_NAME}")
    print(f"📦 Version: {settings.APP_VERSION}")
    print(f"🌍 Environment: {'Development' if settings.DEBUG else 'Production'}")
    print(f"🔗 Server: http://{host}:{port}")
    print(f"📚 API Docs: http://localhost:{port}/docs")
    print(f"📖 ReDoc: http://localhost:{port}/redoc")
    print("=" * 60)
    print()

    # Run the server
    try:
        uvicorn.run(**config)
    except KeyboardInterrupt:
        print("\n\n👋 Server stopped by user")
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ Error starting server: {e}")
        sys.exit(1)


if __name__ == "__main__":
    # Parse command line arguments
    parser = argparse.ArgumentParser(description="Run Neho Dating App Server")
    parser.add_argument(
        "--port",
        type=int,
        default=None,
        help="Port to run the server on (default: 8000 or PORT env variable)"
    )
    parser.add_argument(
        "--host",
        type=str,
        default="0.0.0.0",
        help="Host to bind the server to (default: 0.0.0.0)"
    )

    args = parser.parse_args()
    run_server(port=args.port, host=args.host)

