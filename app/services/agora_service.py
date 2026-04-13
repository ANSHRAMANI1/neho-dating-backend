"""
Agora RTC Token Generation Service

This service generates RTC tokens for Agora voice and video calls.
Tokens are required for users to join Agora channels securely.
"""

import time
from typing import Optional, Dict, Any
from agora_token_builder import RtcTokenBuilder
from app.core.config import settings


class AgoraService:
    """Service for generating Agora RTC tokens"""
    
    def __init__(self):
        self.app_id = settings.AGORA_APP_ID
        self.app_certificate = settings.AGORA_APP_CERTIFICATE
        
        if not self.app_id or not self.app_certificate:
            raise ValueError("Agora App ID and Certificate must be configured in environment variables")
    
    def generate_rtc_token(
        self,
        channel_name: str,
        uid: int = 0,
        role: int = 1,  # 1 = Publisher (can send and receive), 2 = Subscriber (receive only)
        expiration_time_in_seconds: int = 3600  # Default: 1 hour
    ) -> str:
        """
        Generate Agora RTC token for voice/video calls
        
        Args:
            channel_name: Unique channel name (e.g., conversation_id)
            uid: User ID (0 means Agora will assign one automatically)
            role: User role (1 = Publisher, 2 = Subscriber)
            expiration_time_in_seconds: Token validity duration in seconds
        
        Returns:
            RTC token string
        """
        # Calculate privilege expiration timestamp
        current_timestamp = int(time.time())
        privilege_expired_ts = current_timestamp + expiration_time_in_seconds
        
        # Generate token
        token = RtcTokenBuilder.buildTokenWithUid(
            self.app_id,
            self.app_certificate,
            channel_name,
            uid,
            role,
            privilege_expired_ts
        )
        
        return token
    
    def generate_call_credentials(
        self,
        conversation_id: str,
        current_user_id: str,
        matched_user_id: str,
        call_type: str = "video",  # "video" or "audio"
        expiration_time_in_seconds: int = 3600
    ) -> Dict[str, Any]:
        """
        Generate complete call credentials for a conversation
        
        Args:
            conversation_id: Conversation ID (used as channel name)
            current_user_id: Current user's ID
            matched_user_id: Matched user's ID
            call_type: Type of call ("video" or "audio")
            expiration_time_in_seconds: Token validity duration
        
        Returns:
            Dictionary containing:
            - app_id: Agora App ID
            - channel_name: Channel name for the call
            - token: RTC token
            - uid: User ID (0 for auto-assignment)
            - call_type: Type of call
            - expires_at: Token expiration timestamp
            - current_user_id: Current user's ID
            - matched_user_id: Matched user's ID
        """
        # Use conversation_id as channel name
        channel_name = conversation_id
        
        # Generate token (uid=0 means Agora assigns automatically)
        token = self.generate_rtc_token(
            channel_name=channel_name,
            uid=0,  # Auto-assign UID
            role=1,  # Publisher (can send and receive)
            expiration_time_in_seconds=expiration_time_in_seconds
        )
        
        # Calculate expiration timestamp
        expires_at = int(time.time()) + expiration_time_in_seconds
        
        return {
            "app_id": self.app_id,
            "channel_name": channel_name,
            "token": token,
            "uid": 0,  # 0 means Agora will auto-assign
            "call_type": call_type,
            "expires_at": expires_at,
            "expiration_time_seconds": expiration_time_in_seconds,
            "current_user_id": current_user_id,
            "matched_user_id": matched_user_id
        }
    
    def is_configured(self) -> bool:
        """Check if Agora is properly configured"""
        return bool(self.app_id and self.app_certificate)


# Singleton instance
_agora_service: Optional[AgoraService] = None


def get_agora_service() -> AgoraService:
    """Get or create Agora service instance"""
    global _agora_service
    
    if _agora_service is None:
        _agora_service = AgoraService()
    
    return _agora_service

