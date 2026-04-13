"""
Logging configuration for the application

All logs are written to files with timestamps and rotation.
Terminal output is suppressed for cleaner console.
"""
import logging
import os
from logging.handlers import RotatingFileHandler
from datetime import datetime

# Create logs directory if it doesn't exist
LOGS_DIR = "logs"
os.makedirs(LOGS_DIR, exist_ok=True)

# Log file paths
APP_LOG_FILE = os.path.join(LOGS_DIR, "app.log")
ERROR_LOG_FILE = os.path.join(LOGS_DIR, "error.log")
ACCESS_LOG_FILE = os.path.join(LOGS_DIR, "access.log")

# Custom formatter with timestamp
class TimestampFormatter(logging.Formatter):
    """Custom formatter with timestamp"""
    
    def format(self, record):
        # Add timestamp to the record
        record.timestamp = datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]
        return super().format(record)


def setup_logging():
    """
    Setup logging configuration
    
    - All logs go to files with rotation (max 10MB per file, keep 10 backups)
    - Terminal output is suppressed (only critical errors shown)
    - Separate files for app logs and error logs
    """
    
    # Root logger configuration
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)
    
    # Remove all existing handlers (suppress terminal output)
    root_logger.handlers.clear()
    
    # Custom formatter with timestamp
    formatter = TimestampFormatter(
        fmt='[%(timestamp)s] [%(levelname)s] [%(name)s] %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # ==================== APP LOG FILE HANDLER ====================
    # Rotating file handler for all logs (INFO and above)
    app_file_handler = RotatingFileHandler(
        APP_LOG_FILE,
        maxBytes=10 * 1024 * 1024,  # 10MB
        backupCount=10,
        encoding='utf-8'
    )
    app_file_handler.setLevel(logging.INFO)
    app_file_handler.setFormatter(formatter)
    root_logger.addHandler(app_file_handler)
    
    # ==================== ERROR LOG FILE HANDLER ====================
    # Rotating file handler for errors only (ERROR and above)
    error_file_handler = RotatingFileHandler(
        ERROR_LOG_FILE,
        maxBytes=10 * 1024 * 1024,  # 10MB
        backupCount=10,
        encoding='utf-8'
    )
    error_file_handler.setLevel(logging.ERROR)
    error_file_handler.setFormatter(formatter)
    root_logger.addHandler(error_file_handler)
    
    # ==================== UVICORN ACCESS LOG ====================
    # Configure uvicorn access logger to write to file
    access_logger = logging.getLogger("uvicorn.access")
    access_logger.handlers.clear()
    access_logger.propagate = False
    
    access_file_handler = RotatingFileHandler(
        ACCESS_LOG_FILE,
        maxBytes=10 * 1024 * 1024,  # 10MB
        backupCount=10,
        encoding='utf-8'
    )
    access_file_handler.setLevel(logging.INFO)
    access_file_handler.setFormatter(TimestampFormatter(
        fmt='[%(timestamp)s] [ACCESS] %(message)s'
    ))
    access_logger.addHandler(access_file_handler)
    
    # ==================== SUPPRESS TERMINAL OUTPUT ====================
    # Only show CRITICAL errors in terminal (for debugging server crashes)
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.CRITICAL)
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)
    
    # Suppress uvicorn default terminal output
    logging.getLogger("uvicorn").handlers.clear()
    logging.getLogger("uvicorn").propagate = True
    logging.getLogger("uvicorn.error").handlers.clear()
    logging.getLogger("uvicorn.error").propagate = True
    
    # Log startup message
    root_logger.info("=" * 80)
    root_logger.info("🚀 Logging system initialized")
    root_logger.info(f"   - App logs: {APP_LOG_FILE}")
    root_logger.info(f"   - Error logs: {ERROR_LOG_FILE}")
    root_logger.info(f"   - Access logs: {ACCESS_LOG_FILE}")
    root_logger.info(f"   - Terminal output: SUPPRESSED (only CRITICAL errors shown)")
    root_logger.info("=" * 80)


def get_log_files():
    """
    Get list of all log files
    
    Returns:
        dict: Dictionary with log file paths
    """
    return {
        "app_log": APP_LOG_FILE,
        "error_log": ERROR_LOG_FILE,
        "access_log": ACCESS_LOG_FILE
    }


def read_log_file(log_type: str, lines: int = 100, as_array: bool = False):
    """
    Read last N lines from a log file

    Args:
        log_type: Type of log file ('app', 'error', 'access')
        lines: Number of lines to read from the end (default: 100)
        as_array: If True, return list of lines; if False, return joined string

    Returns:
        str or list: Log file content (last N lines)
    """
    log_files = {
        "app": APP_LOG_FILE,
        "error": ERROR_LOG_FILE,
        "access": ACCESS_LOG_FILE
    }

    log_file = log_files.get(log_type)
    if not log_file or not os.path.exists(log_file):
        error_msg = f"Log file not found: {log_type}"
        return [error_msg] if as_array else error_msg

    try:
        with open(log_file, 'r', encoding='utf-8') as f:
            # Read all lines
            all_lines = f.readlines()
            # Get last N lines
            last_lines = all_lines[-lines:]

            if as_array:
                # Return as array of strings (strip newlines)
                return [line.rstrip('\n\r') for line in last_lines]
            else:
                # Return as joined string
                return ''.join(last_lines)
    except Exception as e:
        error_msg = f"Error reading log file: {str(e)}"
        return [error_msg] if as_array else error_msg

