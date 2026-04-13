"""
Firebase Authentication Service

This service handles authentication using Firebase Authentication.
It verifies Firebase ID tokens and manages user data in MongoDB.
"""
from typing import Optional, Dict, Any
from firebase_admin import auth
from app.services.auth_service import AuthService
from app.schemas.auth import AuthResponse
import logging

logger = logging.getLogger(__name__)


class FirebaseAuthService:
    """Firebase Authentication service using Firebase Admin SDK"""
    
    def __init__(self, auth_service: AuthService):
        self.auth_service = auth_service
    
    async def verify_firebase_token(self, id_token: str) -> Optional[Dict[str, Any]]:
        """
        Verify Firebase ID token and extract user information
        
        Args:
            id_token: Firebase ID token from client
            
        Returns:
            Dict with user info or None if verification fails
        """
        try:
            # Verify the ID token using Firebase Admin SDK
            decoded_token = auth.verify_id_token(id_token)
            
            logger.info(f"✅ Firebase token verified for user: {decoded_token.get('uid')}")
            return decoded_token
            
        except auth.InvalidIdTokenError:
            logger.error("❌ Invalid Firebase ID token")
            return None
        except auth.ExpiredIdTokenError:
            logger.error("❌ Expired Firebase ID token")
            return None
        except Exception as e:
            logger.error(f"❌ Error verifying Firebase token: {e}")
            return None
    
    async def authenticate_with_firebase(
        self,
        id_token: str,
        device_id: Optional[str] = None,
        device_type: Optional[str] = None,
        device_name: Optional[str] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        device_location: Optional[str] = None,
        fcm_token: Optional[str] = None
    ) -> Optional[AuthResponse]:
        """
        Authenticate user with Firebase ID token
        
        This method:
        1. Verifies the Firebase ID token
        2. Extracts user information (email, name, photo, provider)
        3. Creates or updates user in MongoDB
        4. Generates JWT tokens for API access
        5. Manages device information
        
        Args:
            id_token: Firebase ID token from client
            device_id: Unique device identifier
            device_type: Type of device (ios, android, web)
            device_name: Device name/model
            ip_address: IP address of device
            user_agent: User agent string
            device_location: Device location (city, country)
            fcm_token: Firebase Cloud Messaging token for push notifications
            
        Returns:
            AuthResponse with tokens and user data, or None if authentication fails
        """
        # Verify Firebase ID token
        firebase_user = await self.verify_firebase_token(id_token)
        if not firebase_user:
            logger.error("❌ Firebase token verification failed")
            return None
        
        # Extract user information from Firebase token
        firebase_uid = firebase_user.get("uid")
        email = firebase_user.get("email")
        name = firebase_user.get("name")
        picture = firebase_user.get("picture")
        email_verified = firebase_user.get("email_verified", False)
        
        # Determine auth provider from Firebase token
        firebase_provider = firebase_user.get("firebase", {}).get("sign_in_provider", "unknown")
        
        # Map Firebase provider to our auth_provider format
        provider_mapping = {
            "google.com": "google",
            "apple.com": "apple",
            "password": "email",
            "phone": "phone"
        }
        auth_provider = provider_mapping.get(firebase_provider, firebase_provider)
        
        logger.info(f"🔐 Authenticating user: {email} (provider: {auth_provider}, firebase_uid: {firebase_uid})")
        
        if not firebase_uid or not email:
            logger.error("❌ Missing required user information from Firebase token")
            return None
        
        # Check if user exists by Firebase UID
        user = await self.auth_service.get_user_by_provider_id(auth_provider, firebase_uid)
        
        if not user:
            # Check if email already exists with different provider (only active users)
            existing_user = await self.auth_service.get_user_by_email(email, include_inactive=False)
            if existing_user:
                # Email exists with different provider and is active
                # Link the Firebase UID to existing account
                logger.info(f"📎 Linking Firebase UID to existing account: {email}")
                await self.auth_service.update_user(
                    str(existing_user["_id"]),
                    {
                        "provider_id": firebase_uid,
                        "auth_provider": auth_provider,
                        "is_verified": email_verified,  # Deprecated: Use verified_status instead
                        "verified_status": "unverified"  # Firebase users start as unverified
                    }
                )
                user = existing_user
            else:
                # Check if there's a soft-deleted user with this email
                soft_deleted_user = await self.auth_service.get_user_by_email(email, include_inactive=True)
                if soft_deleted_user and not soft_deleted_user.get("is_active"):
                    # Delete the soft-deleted user to allow re-registration
                    await self.auth_service.db.users.delete_one({"_id": soft_deleted_user["_id"]})
                    
                    # Clean up related data
                    from app.services.registration_service import RegistrationService
                    reg_service = RegistrationService(self.auth_service.db)
                    await reg_service._cleanup_user_data(str(soft_deleted_user["_id"]))
                    
                    logger.info(f"🗑️  Deleted soft-deleted user {email} to allow Firebase re-registration")
                
                # Create new user
                logger.info(f"✨ Creating new user: {email}")
                user_data = {
                    "email": email,
                    "full_name": name,
                    "profile_picture": picture,
                    "auth_provider": auth_provider,
                    "provider_id": firebase_uid,
                    "is_verified": email_verified,  # Deprecated: Use verified_status instead
                    "verified_status": "unverified",  # Firebase users start as unverified
                    "is_active": True,
                }
                user = await self.auth_service.create_user(user_data)
        else:
            # User exists - check if account is active
            if not user.get("is_active"):
                # Reactivate soft-deleted account
                logger.info(f"🔄 Reactivating soft-deleted account: {email}")
                await self.auth_service.update_user(
                    str(user["_id"]),
                    {"is_active": True}
                )
                user["is_active"] = True

        # Update last login
        await self.auth_service.update_last_login(str(user["_id"]))

        # Generate JWT tokens for API access
        tokens = self.auth_service.generate_tokens(
            str(user["_id"]),
            user["email"],
            device_id
        )

        # Add/update device if device info provided
        if device_id and device_type and device_name:
            from app.services.device_service import DeviceService
            device_service = DeviceService(self.auth_service.db)

            await device_service.add_or_update_device(
                str(user["_id"]),
                device_id,
                device_type,
                device_name,
                tokens.refresh_token,
                ip_address,
                user_agent,
                device_location,
                fcm_token
            )
            logger.info(f"📱 Device registered/updated: {device_name} ({device_type})")

        # Serialize user data
        user_data_response = self.auth_service.serialize_user(user)

        logger.info(f"✅ Authentication successful for: {email}")

        return AuthResponse(
            access_token=tokens.access_token,
            refresh_token=tokens.refresh_token,
            token_type=tokens.token_type,
            user=user_data_response
        )

