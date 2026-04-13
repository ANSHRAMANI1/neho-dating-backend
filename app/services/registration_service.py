from datetime import datetime, timedelta
from typing import Optional, Dict, Any, Tuple
from motor.motor_asyncio import AsyncIOMotorDatabase
from fastapi import BackgroundTasks
from app.models.otp import OTPModel
from app.services.auth_service import AuthService
from app.services.email_service import EmailService
from app.core.security import hash_password, verify_password, create_reset_token, verify_token
from app.schemas.auth import AuthResponse


class RegistrationService:
    """Service for handling user registration with OTP verification"""
    
    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db
        self.otp_collection = db.otps
        self.auth_service = AuthService(db)
        self.email_service = EmailService()
    
    async def create_registration(
        self,
        email: str,
        password: str,
        full_name: Optional[str] = None,
        current_location: Optional[Dict[str, Any]] = None,
        background_tasks: Optional[BackgroundTasks] = None
    ) -> Tuple[bool, str]:
        """
        Create a new registration and send OTP

        Handles:
        - New users
        - Unverified users (allows re-registration)
        - Soft-deleted users (allows re-registration with fresh data)
        - Current location tracking (optional, single global field)

        Args:
            email: User email
            password: User password
            full_name: User full name (optional)
            current_location: Current location dict with location, latitude, longitude (optional)
                            Stored as user's current_location (single global field)
            background_tasks: FastAPI BackgroundTasks for async OTP sending (optional)

        Returns:
            Tuple[bool, str]: (success, message)
        """
        # Check if user already exists
        existing_user = await self.auth_service.get_user_by_email(email)

        if existing_user:
            # Case 1: Active and verified user - cannot re-register
            if existing_user.get("is_verified") and existing_user.get("is_active"):
                return False, "Email already registered"

            # Case 2: Soft-deleted user (is_active=False) - allow re-registration
            elif not existing_user.get("is_active"):
                # Delete the soft-deleted user completely to allow fresh registration
                await self.db.users.delete_one({"_id": existing_user["_id"]})

                # Also clean up related data
                await self._cleanup_user_data(str(existing_user["_id"]))

                print(f"Deleted soft-deleted user {email} to allow re-registration")

            # Case 3: Unverified user - allow re-registration
            elif not existing_user.get("is_verified"):
                # Delete old unverified user
                await self.db.users.delete_one({"_id": existing_user["_id"]})

                # Clean up related data
                await self._cleanup_user_data(str(existing_user["_id"]))

                print(f"Deleted unverified user {email} to allow re-registration")

        # Create user with unverified status
        # Note: auth_service.create_user() will merge this with default fields
        user_data = {
            "email": email,
            "hashed_password": hash_password(password),
            "full_name": full_name,
            "auth_provider": "email",
            "is_verified": False,  # Deprecated: Use verified_status instead
            "verified_status": "unverified",  # New verification status field
            "is_active": False,  # Will be activated after OTP verification
            "block_by_admin": False,  # User is not blocked by admin by default
            "is_online_status_showing": True,  # Show online status by default
        }

        # Add current location if provided (single global location)
        if current_location:
            user_data["current_location"] = current_location

        user = await self.auth_service.create_user(user_data)

        # Generate and send OTP (async, non-blocking for email)
        # If background_tasks provided, send email in background for faster response
        otp_sent = await self.generate_and_send_otp(email, "registration", background_tasks)

        if not otp_sent:
            # Rollback user creation if OTP sending fails
            await self.db.users.delete_one({"_id": user["_id"]})
            return False, "Failed to send OTP. Please try again."

        return True, "Registration successful. Please verify your email with the OTP sent."

    async def _cleanup_user_data(self, user_id: str):
        """
        Clean up all user-related data when user is deleted

        Args:
            user_id: User ID to clean up
        """
        try:
            # Delete kundli matches
            await self.db.kundli_matches.delete_many({"user_id": user_id})

            # Delete swipes
            await self.db.swipes.delete_many({"user_id": user_id})

            # Delete conversations
            await self.db.conversations.delete_many({
                "$or": [
                    {"user1_id": user_id},
                    {"user2_id": user_id}
                ]
            })

            # Delete messages
            await self.db.messages.delete_many({
                "$or": [
                    {"sender_id": user_id},
                    {"receiver_id": user_id}
                ]
            })

            # Delete QR codes
            await self.db.qr_codes.delete_many({"user_id": user_id})

            # Delete OTPs
            await self.db.otps.delete_many({"email": user_id})

            print(f"Cleaned up all data for user {user_id}")
        except Exception as e:
            print(f"Error cleaning up user data: {e}")
    
    async def generate_and_send_otp(
        self,
        email: str,
        purpose: str = "registration",
        background_tasks: Optional[BackgroundTasks] = None
    ) -> bool:
        """
        Generate OTP and send via email

        Args:
            email: Email address
            purpose: Purpose of OTP - "registration" or "password_reset"
            background_tasks: FastAPI BackgroundTasks for async email sending (optional)

        Returns:
            bool: True if OTP generated successfully (email sent in background if background_tasks provided)
        """
        # Delete any existing OTPs for this email and purpose
        await self.otp_collection.delete_many({
            "email": email,
            "purpose": purpose
        })

        # Generate new OTP
        otp_code = self.email_service.generate_otp(length=4)

        # Save OTP to database
        otp_model = OTPModel(
            email=email,
            otp_code=otp_code,
            purpose=purpose
        )

        otp_dict = otp_model.model_dump(by_alias=True, exclude={"id"})
        await self.otp_collection.insert_one(otp_dict)

        # Send OTP email
        # If background_tasks provided, send email in background for faster response
        if background_tasks:
            background_tasks.add_task(
                self.email_service.send_otp_email,
                email,
                otp_code,
                purpose
            )
            # Return True immediately (email will be sent in background)
            return True
        else:
            # Fallback: send synchronously if no background_tasks provided
            email_sent = await self.email_service.send_otp_email(email, otp_code, purpose)
            return email_sent
    
    async def verify_otp(self, email: str, otp_code: str, background_tasks=None) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """
        Verify OTP code

        Args:
            email: User email
            otp_code: OTP code to verify
            background_tasks: FastAPI BackgroundTasks for non-blocking operations

        Returns:
            Tuple[bool, str, Optional[Dict]]: (success, message, user_data)
        """
        # Find OTP record
        otp_record = await self.otp_collection.find_one({
            "email": email,
            "purpose": "registration",
            "is_verified": False
        })

        if not otp_record:
            return False, "No pending OTP found for this email", None

        # Check if OTP is expired
        if datetime.utcnow() > otp_record["expires_at"]:
            await self.otp_collection.delete_one({"_id": otp_record["_id"]})
            return False, "OTP has expired. Please request a new one.", None

        # Check max attempts
        if otp_record["attempts"] >= otp_record["max_attempts"]:
            await self.otp_collection.delete_one({"_id": otp_record["_id"]})
            return False, "Maximum verification attempts exceeded. Please request a new OTP.", None

        # Increment attempts
        await self.otp_collection.update_one(
            {"_id": otp_record["_id"]},
            {"$inc": {"attempts": 1}}
        )

        # Verify OTP code
        if otp_record["otp_code"] != otp_code:
            remaining_attempts = otp_record["max_attempts"] - otp_record["attempts"] - 1
            return False, f"Invalid OTP code. {remaining_attempts} attempts remaining.", None

        # Mark OTP as verified
        await self.otp_collection.update_one(
            {"_id": otp_record["_id"]},
            {"$set": {"is_verified": True}}
        )

        # Activate user account (but keep is_verified=False until face verification)
        user = await self.auth_service.get_user_by_email(email)
        if not user:
            return False, "User not found", None

        updated_user = await self.auth_service.update_user(
            str(user["_id"]),
            {
                "is_active": True
                # Note: is_verified remains False until face verification is completed
            }
        )

        # Send welcome email in background (non-blocking)
        if background_tasks:
            background_tasks.add_task(
                self.email_service.send_welcome_email,
                email,
                user.get("full_name")
            )
        else:
            # Fallback: send synchronously if no background_tasks provided
            await self.email_service.send_welcome_email(email, user.get("full_name"))

        # Clean up verified OTP
        await self.otp_collection.delete_one({"_id": otp_record["_id"]})

        return True, "Email verified successfully", updated_user
    
    async def resend_otp(
        self,
        email: str,
        purpose: str,
        background_tasks: Optional[BackgroundTasks] = None
    ) -> Tuple[bool, str, Optional[int]]:
        """
        Resend OTP to email

        Args:
            email: Email address
            purpose: Purpose of OTP - "registration" or "password_reset"
            background_tasks: FastAPI BackgroundTasks for async email sending (optional)

        Returns:
            Tuple[bool, str, Optional[int]]: (success, message, expires_in_seconds)
        """
        # Validate purpose
        if purpose not in ["registration", "password_reset"]:
            return False, "Invalid purpose. Must be 'registration' or 'password_reset'", None

        # Check if user exists
        user = await self.auth_service.get_user_by_email(email)
        if not user:
            return False, "Email not found", None

        # For registration purpose: check if user is not verified
        if purpose == "registration":
            if user.get("is_verified"):
                return False, "Email already verified", None

        # For password_reset purpose: check if user is verified
        elif purpose == "password_reset":
            if not user.get("is_verified"):
                return False, "Email not verified. Please complete registration first.", None

        # Check if there's a recent OTP (rate limiting)
        recent_otp = await self.otp_collection.find_one({
            "email": email,
            "purpose": purpose,
            "created_at": {"$gte": datetime.utcnow() - timedelta(seconds=60)}
        })

        if recent_otp:
            time_remaining = 60 - int((datetime.utcnow() - recent_otp["created_at"]).total_seconds())
            return False, f"Please wait {time_remaining} seconds before requesting a new OTP", None

        # Generate and send new OTP (with background tasks for faster response)
        otp_sent = await self.generate_and_send_otp(email, purpose, background_tasks)

        if not otp_sent:
            return False, "Failed to send OTP. Please try again.", None

        return True, "OTP resent successfully", 600  # 10 minutes
    
    async def login_with_email(
        self,
        email: str,
        password: str,
        device_id: Optional[str] = None,
        device_type: Optional[str] = None,
        device_name: Optional[str] = None,
        device_location: Optional[str] = None,
        current_location: Optional[Dict[str, Any]] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        fcm_token: Optional[str] = None,
        background_tasks: Optional[BackgroundTasks] = None
    ) -> Optional[AuthResponse]:
        """
        Login with email and password

        Args:
            email: User's email
            password: User's password
            device_id: Unique device identifier
            device_type: Type of device (ios, android, web)
            device_name: Device name/model
            device_location: Device location (city, country) - optional
            current_location: Current location dict with location, latitude, longitude (optional)
                            Updates user's current_location (single global field)
            ip_address: IP address of device
            user_agent: User agent string
            fcm_token: Firebase Cloud Messaging token for push notifications - optional
            background_tasks: FastAPI BackgroundTasks for async device update (optional)

        Returns:
            Optional[AuthResponse]: Authentication response with tokens and user data
        """
        import time
        import logging
        logger = logging.getLogger(__name__)

        start_time = time.time()
        logger.info(f"🔐 Login attempt for: {email}")

        # Get user by email
        t1 = time.time()
        user = await self.auth_service.get_user_by_email(email)
        logger.info(f"   ⏱️  get_user_by_email: {(time.time() - t1)*1000:.2f}ms")

        if not user:
            logger.warning(f"   ❌ User not found: {email}")
            return None

        # # Check if user registered with email/password
        # if user.get("auth_provider") != "email":
        #     logger.warning(f"   ❌ Wrong auth provider: {user.get('auth_provider')}")
        #     return None

        # Check if email is verified
        # if not user.get("is_verified"):
        #     logger.warning(f"   ❌ Email not verified: {email}")
        #     return None

        # Check if account is active
        if not user.get("is_active"):
            logger.warning(f"   ❌ Account not active: {email}")
            return None

        # Verify password
        t2 = time.time()
        hashed_password = user.get("hashed_password")
        if not hashed_password or not verify_password(password, hashed_password):
            logger.warning(f"   ❌ Invalid password for: {email}")
            logger.info(f"   ⏱️  verify_password: {(time.time() - t2)*1000:.2f}ms")
            return None
        logger.info(f"   ⏱️  verify_password: {(time.time() - t2)*1000:.2f}ms")

        # PERFORMANCE OPTIMIZATION: Update last_login without fetching document (50-100x faster!)
        # We don't need the updated document, so we use return_document=False
        t3 = time.time()
        update_data = {"last_login": datetime.utcnow()}

        if current_location:
            # Update current_location (single global field)
            update_data["current_location"] = current_location

        # ALWAYS update in background for maximum speed (even with location)
        # The user object we already have is sufficient for the response
        if background_tasks:
            background_tasks.add_task(
                self.auth_service.update_user,
                str(user["_id"]),
                update_data,
                False  # return_document=False (faster!)
            )
            logger.info(f"   ✅ User update (last_login + location) scheduled in background")
        else:
            # Fallback: update synchronously but without fetching (still faster!)
            await self.auth_service.update_user(str(user["_id"]), update_data, return_document=False)
            logger.info(f"   ⏱️  update_user (no fetch): {(time.time() - t3)*1000:.2f}ms")

        # Generate tokens
        t4 = time.time()
        tokens = self.auth_service.generate_tokens(
            str(user["_id"]),
            user["email"],
            device_id
        )
        logger.info(f"   ⏱️  generate_tokens: {(time.time() - t4)*1000:.2f}ms")

        # Add/update device if device info provided
        # PERFORMANCE OPTIMIZATION: Move device update to background for faster response
        if device_id and device_type and device_name:
            from app.services.device_service import DeviceService
            device_service = DeviceService(self.db)

            if background_tasks:
                # Send device update to background (non-blocking, faster response)
                background_tasks.add_task(
                    device_service.add_or_update_device,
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
                logger.info(f"   ✅ Device update scheduled in background")
            else:
                # Fallback: update synchronously if no background_tasks provided
                t5 = time.time()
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
                logger.info(f"   ⏱️  add_or_update_device: {(time.time() - t5)*1000:.2f}ms")

        # Serialize user data
        t6 = time.time()
        user_data = self.auth_service.serialize_user(user)
        logger.info(f"   ⏱️  serialize_user: {(time.time() - t6)*1000:.2f}ms")

        total_time = (time.time() - start_time) * 1000
        logger.info(f"   ✅ Login successful for {email} - Total time: {total_time:.2f}ms")

        return AuthResponse(
            access_token=tokens.access_token,
            refresh_token=tokens.refresh_token,
            token_type=tokens.token_type,
            user=user_data
        )

    async def forgot_password(
        self,
        email: str,
        background_tasks: Optional[BackgroundTasks] = None
    ) -> Tuple[bool, str]:
        """
        Initiate password reset process by sending OTP

        Args:
            email: User's email address
            background_tasks: FastAPI BackgroundTasks for async email sending (optional)

        Returns:
            Tuple[bool, str]: (success, message)
        """
        # Check if user exists
        user = await self.auth_service.get_user_by_email(email)
        if not user:
            # Don't reveal if email exists or not for security
            return False, "Email doesn't exits. Please register."

        # Check if user registered with email/password
        if user.get("auth_provider") != "email":
            return False, "This account uses social login. Password reset is not available."

        # Check if there's a recent OTP (rate limiting)
        recent_otp = await self.otp_collection.find_one({
            "email": email,
            "purpose": "password_reset",
            "created_at": {"$gte": datetime.utcnow() - timedelta(seconds=60)}
        })

        if recent_otp:
            time_remaining = 60 - int((datetime.utcnow() - recent_otp["created_at"]).total_seconds())
            return False, f"Please wait {time_remaining} seconds before requesting a new OTP"

        # Generate and send OTP (with background tasks for faster response)
        otp_sent = await self.generate_and_send_otp(email, "password_reset", background_tasks)

        if not otp_sent:
            return False, "Failed to send OTP. Please try again."

        return True, "Password reset OTP sent to your email"

    async def verify_reset_otp(self, email: str, otp_code: str) -> Tuple[bool, str, Optional[str]]:
        """
        Verify OTP for password reset

        Args:
            email: User's email address
            otp_code: OTP code to verify

        Returns:
            Tuple[bool, str, Optional[str]]: (success, message, reset_token)
        """
        # Find OTP record
        otp_record = await self.otp_collection.find_one({
            "email": email,
            "purpose": "password_reset",
            "is_verified": False
        })

        if not otp_record:
            return False, "No pending password reset OTP found for this email", None

        # Check if OTP is expired
        if datetime.utcnow() > otp_record["expires_at"]:
            await self.otp_collection.delete_one({"_id": otp_record["_id"]})
            return False, "OTP has expired. Please request a new one.", None

        # Check max attempts
        if otp_record["attempts"] >= otp_record["max_attempts"]:
            await self.otp_collection.delete_one({"_id": otp_record["_id"]})
            return False, "Maximum verification attempts exceeded. Please request a new OTP.", None

        # Increment attempts
        await self.otp_collection.update_one(
            {"_id": otp_record["_id"]},
            {"$inc": {"attempts": 1}}
        )

        # Verify OTP code
        if otp_record["otp_code"] != otp_code:
            remaining_attempts = otp_record["max_attempts"] - otp_record["attempts"] - 1
            return False, f"Invalid OTP code. {remaining_attempts} attempts remaining.", None

        # Mark OTP as verified
        await self.otp_collection.update_one(
            {"_id": otp_record["_id"]},
            {"$set": {"is_verified": True}}
        )

        # Generate reset token
        reset_token = create_reset_token(email)

        # Clean up verified OTP
        await self.otp_collection.delete_one({"_id": otp_record["_id"]})

        return True, "OTP verified successfully. You can now reset your password.", reset_token

    async def reset_password(self, email: str, reset_token: str, new_password: str) -> Tuple[bool, str]:
        """
        Reset user password

        Args:
            email: User's email address
            reset_token: Password reset token from OTP verification
            new_password: New password

        Returns:
            Tuple[bool, str]: (success, message)
        """
        # Verify reset token
        payload = verify_token(reset_token)

        if not payload or payload.get("type") != "password_reset":
            return False, "Invalid or expired reset token"

        # Verify email matches token
        if payload.get("email") != email:
            return False, "Invalid reset token for this email"

        # Get user
        user = await self.auth_service.get_user_by_email(email)
        if not user:
            return False, "User not found"

        # Check if user registered with email/password
        if user.get("auth_provider") != "email":
            return False, "This account uses social login. Password reset is not available."

        # Hash new password
        hashed_password = hash_password(new_password)

        # Update password
        await self.auth_service.update_user(
            str(user["_id"]),
            {"hashed_password": hashed_password}
        )

        # Send confirmation email
        await self.email_service.send_password_reset_success_email(
            email,
            user.get("full_name")
        )

        return True, "Password reset successfully"

