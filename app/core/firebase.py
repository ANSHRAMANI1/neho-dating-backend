"""
Firebase Admin SDK initialization

This module initializes Firebase Admin SDK for push notifications
"""
import firebase_admin
from firebase_admin import credentials
import os
import logging

logger = logging.getLogger(__name__)

# Global variable to track initialization
_firebase_initialized = False


def initialize_firebase():
    """
    Initialize Firebase Admin SDK
    
    This should be called once during application startup
    """
    global _firebase_initialized
    
    if _firebase_initialized:
        logger.info("Firebase Admin SDK already initialized")
        return True
    
    try:
        # Path to Firebase credentials file
        cred_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
            "neho-dating-firebase-adminsdk-fbsvc-5c67523047.json"
        )
        
        if not os.path.exists(cred_path):
            logger.error(f"Firebase credentials file not found at {cred_path}")
            return False
        
        # Initialize Firebase Admin SDK
        cred = credentials.Certificate(cred_path)
        firebase_admin.initialize_app(cred)
        
        _firebase_initialized = True
        logger.info("✅ Firebase Admin SDK initialized successfully")
        return True
        
    except Exception as e:
        logger.error(f"❌ Failed to initialize Firebase Admin SDK: {e}")
        return False


def is_firebase_initialized() -> bool:
    """Check if Firebase Admin SDK is initialized"""
    return _firebase_initialized

