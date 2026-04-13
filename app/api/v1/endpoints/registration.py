from fastapi import APIRouter, HTTPException, status, Request, BackgroundTasks
from app.core.database import get_database
from app.services.registration_service import RegistrationService
from app.schemas.registration import (
    RegisterRequest,
    RegisterResponse,
    VerifyOTPRequest,
    ResendOTPRequest,
    ResendOTPResponse,
    LoginRequest,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    VerifyResetOTPRequest,
    VerifyResetOTPResponse,
    ResetPasswordRequest,
    ResetPasswordResponse
)
from app.schemas.auth import AuthResponse


router = APIRouter()


@router.post("/register", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED)
async def register(request: RegisterRequest, req: Request, background_tasks: BackgroundTasks):
    """
    Register a new user with email and password

    - **email**: Valid email address
    - **password**: Password (min 8 chars, must contain uppercase, lowercase, and digit)
    - **confirm_password**: Must match password
    - **full_name**: Optional full name
    - **device_info**: Optional device information (device_id, device_type, device_name)
    - **current_location**: Optional current location (location, latitude, longitude)

    After successful registration, an OTP will be sent to the email address.

    **Location Tracking**: If current_location is provided, it will be stored
    as the user's current_location (single global location field).
    Format: {"location": "Memnagar, Ahmedabad", "latitude": 23.04, "longitude": 72.53}

    **Performance**: OTP email is sent in background for faster response (< 1 second)
    """
    db = get_database()
    registration_service = RegistrationService(db)

    # Extract current_location if provided
    current_location = None
    if request.current_location:
        current_location = {
            "location": request.current_location.location,
            "latitude": request.current_location.latitude,
            "longitude": request.current_location.longitude
        }

    success, message = await registration_service.create_registration(
        email=request.email,
        password=request.password,
        full_name=request.full_name,
        current_location=current_location,
        background_tasks=background_tasks  # Pass background tasks for async OTP sending
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message
        )

    return RegisterResponse(
        message=message,
        email=request.email,
        otp_sent=True
    )

@router.post("/verify-otp", response_model=AuthResponse, status_code=status.HTTP_200_OK)
async def verify_otp(request: VerifyOTPRequest, background_tasks: BackgroundTasks):
    """
    Verify OTP code sent to email

    - **email**: Email address used during registration
    - **otp_code**: 4-digit OTP code received via email

    After successful verification, returns access token and user data.
    Welcome email is sent in the background.
    """
    db = get_database()
    registration_service = RegistrationService(db)

    success, message, user = await registration_service.verify_otp(
        email=request.email,
        otp_code=request.otp_code,
        background_tasks=background_tasks
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message
        )

    # Generate tokens for the verified user
    tokens = registration_service.auth_service.generate_tokens(
        str(user["_id"]),
        user["email"]
    )

    # Serialize user data
    user_data = registration_service.auth_service.serialize_user(user)

    return AuthResponse(
        access_token=tokens.access_token,
        refresh_token=tokens.refresh_token,
        token_type=tokens.token_type,
        user=user_data
    )


@router.post("/resend-otp", response_model=ResendOTPResponse, status_code=status.HTTP_200_OK)
async def resend_otp(request: ResendOTPRequest, background_tasks: BackgroundTasks):
    """
    Resend OTP code to email for registration or password reset

    - **email**: Email address
    - **purpose**: Purpose of OTP - "registration" or "password_reset"

    **For registration**: Resends OTP to unverified email addresses
    **For password_reset**: Resends OTP for forgot password flow

    Rate limited to once per 60 seconds.

    **Performance**: OTP email is sent in background for faster response (< 1 second)
    """
    db = get_database()
    registration_service = RegistrationService(db)

    success, message, expires_in = await registration_service.resend_otp(
        request.email,
        request.purpose,
        background_tasks  # Pass background tasks for async OTP sending
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message
        )

    return ResendOTPResponse(
        message=message,
        email=request.email,
        expires_in_seconds=expires_in or 600
    )


@router.post("/login", response_model=AuthResponse, status_code=status.HTTP_200_OK)
async def login(login_request: LoginRequest, request: Request, background_tasks: BackgroundTasks):
    """
    Login with email and password

    - **email**: Registered email address
    - **password**: Account password
    - **device_info**: Optional device information (device_id, device_type, device_name)
    - **current_location**: Optional current location (location, latitude, longitude)

    Returns access token, refresh token, and user data.

    **Device Management:**
    If device_info is provided, the device will be registered/updated in the user's device list.
    The same device_id will be used for subsequent logins from the same device.

    **Location Tracking:**
    If current_location is provided, the user's current_location (single global field)
    will be updated with the latest location.
    Format: {"location": "Memnagar, Ahmedabad", "latitude": 23.04, "longitude": 72.53}

    **Performance**: Device registration is done in background for faster response (< 1 second)
    """
    db = get_database()
    registration_service = RegistrationService(db)

    # Extract device info if provided
    device_id = None
    device_type = None
    device_name = None
    device_location = None
    fcm_token = None

    if login_request.device_info:
        device_id = login_request.device_info.device_id
        device_type = login_request.device_info.device_type
        device_name = login_request.device_info.device_name
        device_location = login_request.device_info.device_location
        fcm_token = login_request.device_info.fcm_token

    # Extract current_location if provided
    current_location = None
    if login_request.current_location:
        current_location = {
            "location": login_request.current_location.location,
            "latitude": login_request.current_location.latitude,
            "longitude": login_request.current_location.longitude
        }

    # Get client IP and user agent
    ip_address = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent")

    result = await registration_service.login_with_email(
        email=login_request.email,
        password=login_request.password,
        device_id=device_id,
        device_type=device_type,
        device_name=device_name,
        device_location=device_location,
        current_location=current_location,
        ip_address=ip_address,
        user_agent=user_agent,
        fcm_token=fcm_token,
        background_tasks=background_tasks  # Pass background tasks for async device update
    )

    if not result:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password, or email not verified"
        )

    return result


@router.post("/forgot-password", response_model=ForgotPasswordResponse, status_code=status.HTTP_200_OK)
async def forgot_password(request: ForgotPasswordRequest, background_tasks: BackgroundTasks):
    """
    Initiate password reset process

    - **email**: Registered email address

    Sends a 4-digit OTP to the email address for password reset verification.

    **Performance**: OTP email is sent in background for faster response (< 1 second)
    """
    db = get_database()
    registration_service = RegistrationService(db)

    success, message = await registration_service.forgot_password(
        request.email,
        background_tasks  # Pass background tasks for async OTP sending
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message
        )

    return ForgotPasswordResponse(
        message=message,
        email=request.email,
        otp_sent=True
    )


@router.post("/verify-reset-otp", response_model=VerifyResetOTPResponse, status_code=status.HTTP_200_OK)
async def verify_reset_otp(request: VerifyResetOTPRequest):
    """
    Verify OTP for password reset

    - **email**: Email address used in forgot-password
    - **otp_code**: 4-digit OTP code received via email

    Returns a reset token that must be used to complete the password reset.
    """
    db = get_database()
    registration_service = RegistrationService(db)

    success, message, reset_token = await registration_service.verify_reset_otp(
        email=request.email,
        otp_code=request.otp_code
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message
        )

    return VerifyResetOTPResponse(
        message=message,
        email=request.email,
        reset_token=reset_token
    )


@router.post("/reset-password", response_model=ResetPasswordResponse, status_code=status.HTTP_200_OK)
async def reset_password(request: ResetPasswordRequest):
    """
    Reset password with verified OTP token

    - **email**: Email address
    - **reset_token**: Token received from verify-reset-otp endpoint
    - **new_password**: New password (min 8 chars, must contain uppercase, lowercase, and digit)
    - **confirm_password**: Must match new_password

    Completes the password reset process.
    """
    db = get_database()
    registration_service = RegistrationService(db)

    success, message = await registration_service.reset_password(
        email=request.email,
        reset_token=request.reset_token,
        new_password=request.new_password
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message
        )

    return ResetPasswordResponse(
        message=message,
        email=request.email
    )

