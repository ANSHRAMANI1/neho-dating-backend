"""
Logs management endpoints

Provides endpoints to view and delete server logs.
"""
from fastapi import APIRouter, HTTPException, status, Query
from typing import Literal, Optional, List
import os
import re
from app.core.logging_config import get_log_files, read_log_file, LOGS_DIR

router = APIRouter()


@router.get("/view")
async def view_logs(
    log_type: Literal["app", "error", "access"] = Query(
        default="app",
        description="Type of log to view: 'app' (all logs), 'error' (errors only), 'access' (HTTP requests)"
    ),
    lines: int = Query(
        default=100,
        ge=1,
        le=10000,
        description="Number of lines to read from the end of the log file (1-10000)"
    ),
    format: Literal["array", "string"] = Query(
        default="array",
        description="Output format: 'array' (list of lines) or 'string' (single text block)"
    )
):
    """
    View server logs

    **Parameters:**
    - **log_type**: Type of log to view
      - `app`: All application logs (INFO, WARNING, ERROR)
      - `error`: Error logs only (ERROR, CRITICAL)
      - `access`: HTTP access logs (all API requests)
    - **lines**: Number of lines to read from the end (default: 100, max: 10000)
    - **format**: Output format
      - `array`: Returns logs as array of lines (better for display)
      - `string`: Returns logs as single string (legacy format)

    **Returns:**
    - Log file content (last N lines) as array or string

    **Example:**
    ```
    GET /api/v1/logs/view?log_type=app&lines=50&format=array
    GET /api/v1/logs/view?log_type=error&lines=100&format=string
    GET /api/v1/logs/view?log_type=access&lines=200
    ```
    """
    try:
        # Read log file
        as_array = (format == "array")
        log_content = read_log_file(log_type, lines, as_array=as_array)

        # Get log file info
        log_files = get_log_files()
        log_file_path = log_files.get(f"{log_type}_log")

        # Get file size
        file_size = 0
        total_lines = 0
        if log_file_path and os.path.exists(log_file_path):
            file_size = os.path.getsize(log_file_path)
            # Count total lines in file
            try:
                with open(log_file_path, 'r', encoding='utf-8') as f:
                    total_lines = sum(1 for _ in f)
            except:
                total_lines = 0

        response = {
            "log_type": log_type,
            "format": format,
            "lines_requested": lines,
            "lines_returned": len(log_content) if as_array else log_content.count('\n'),
            "total_lines_in_file": total_lines,
            "file_path": log_file_path,
            "file_size_bytes": file_size,
            "file_size_mb": round(file_size / (1024 * 1024), 2),
        }

        # Add content based on format
        if as_array:
            response["logs"] = log_content
        else:
            response["content"] = log_content

        return response

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to read log file: {str(e)}"
        )


@router.delete("/delete")
async def delete_logs(
    log_type: Literal["app", "error", "access", "all"] = Query(
        default="all",
        description="Type of log to delete: 'app', 'error', 'access', or 'all'"
    )
):
    """
    Delete server logs
    
    **Parameters:**
    - **log_type**: Type of log to delete
      - `app`: Delete application logs only
      - `error`: Delete error logs only
      - `access`: Delete access logs only
      - `all`: Delete all logs
    
    **Returns:**
    - Success message with deleted files
    
    **Example:**
    ```
    DELETE /api/v1/logs/delete?log_type=app
    DELETE /api/v1/logs/delete?log_type=all
    ```
    
    **Warning:** This action cannot be undone!
    """
    try:
        log_files = get_log_files()
        deleted_files = []
        
        if log_type == "all":
            # Delete all log files
            for file_type, file_path in log_files.items():
                if os.path.exists(file_path):
                    os.remove(file_path)
                    deleted_files.append(file_path)
                    
                # Also delete backup files (.1, .2, etc.)
                for i in range(1, 11):
                    backup_file = f"{file_path}.{i}"
                    if os.path.exists(backup_file):
                        os.remove(backup_file)
                        deleted_files.append(backup_file)
        else:
            # Delete specific log file
            file_path = log_files.get(f"{log_type}_log")
            if file_path and os.path.exists(file_path):
                os.remove(file_path)
                deleted_files.append(file_path)
                
                # Also delete backup files (.1, .2, etc.)
                for i in range(1, 11):
                    backup_file = f"{file_path}.{i}"
                    if os.path.exists(backup_file):
                        os.remove(backup_file)
                        deleted_files.append(backup_file)
            else:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Log file not found: {log_type}"
                )
        
        return {
            "message": "Logs deleted successfully",
            "log_type": log_type,
            "deleted_files": deleted_files,
            "deleted_count": len(deleted_files)
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete log files: {str(e)}"
        )


@router.get("/search")
async def search_logs(
    log_type: Literal["app", "error", "access"] = Query(
        default="app",
        description="Type of log to search"
    ),
    query: Optional[str] = Query(
        None,
        description="Search query (case-insensitive substring match)"
    ),
    level: Optional[Literal["INFO", "WARNING", "ERROR", "CRITICAL"]] = Query(
        None,
        description="Filter by log level"
    ),
    lines: int = Query(
        default=1000,
        ge=1,
        le=10000,
        description="Maximum number of lines to search (from end of file)"
    )
):
    """
    Search and filter logs

    **Parameters:**
    - **log_type**: Type of log to search
    - **query**: Search text (case-insensitive)
    - **level**: Filter by log level (INFO, WARNING, ERROR, CRITICAL)
    - **lines**: Maximum lines to search from end of file

    **Returns:**
    - Filtered log lines matching the criteria

    **Example:**
    ```
    GET /api/v1/logs/search?log_type=app&query=error&level=ERROR
    GET /api/v1/logs/search?log_type=app&query=websocket&lines=500
    ```
    """
    try:
        # Read log file as array
        log_lines = read_log_file(log_type, lines, as_array=True)

        if isinstance(log_lines, list) and len(log_lines) == 1 and "not found" in log_lines[0].lower():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=log_lines[0]
            )

        # Filter by query (case-insensitive)
        if query:
            log_lines = [line for line in log_lines if query.lower() in line.lower()]

        # Filter by level
        if level:
            log_lines = [line for line in log_lines if f"[{level}]" in line]

        return {
            "log_type": log_type,
            "query": query,
            "level": level,
            "lines_searched": lines,
            "matches_found": len(log_lines),
            "logs": log_lines
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to search logs: {str(e)}"
        )


@router.get("/info")
async def get_logs_info():
    """
    Get information about all log files

    **Returns:**
    - Information about all log files (path, size, exists)

    **Example:**
    ```
    GET /api/v1/logs/info
    ```
    """
    try:
        log_files = get_log_files()
        info = {}

        for log_type, file_path in log_files.items():
            exists = os.path.exists(file_path)
            size = os.path.getsize(file_path) if exists else 0

            # Count total lines
            total_lines = 0
            if exists:
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        total_lines = sum(1 for _ in f)
                except:
                    total_lines = 0

            info[log_type] = {
                "path": file_path,
                "exists": exists,
                "size_bytes": size,
                "size_mb": round(size / (1024 * 1024), 2),
                "total_lines": total_lines
            }

        return {
            "logs_directory": LOGS_DIR,
            "log_files": info
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get log info: {str(e)}"
        )

