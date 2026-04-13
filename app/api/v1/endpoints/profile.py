from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from typing import Dict, Any
from bson import ObjectId
from app.api.dependencies import get_current_active_user
from app.core.database import get_database
from app.services.profile_service import ProfileService
from app.services.app_configuration_service import AppConfigurationService
from app.services.background_tasks import generate_kundli_matches_background
from app.schemas.profile import (
    CompleteProfileRequest,
    ProfileCompletionResponse,
    UpdateProfileRequest,
    ProfileUpdateResponse,
    UserProfileFullResponse
)
from app.schemas.user import UserResponse


router = APIRouter()


@router.post("/complete", response_model=ProfileCompletionResponse, status_code=status.HTTP_200_OK)
async def complete_profile(
    profile_data: CompleteProfileRequest,
    background_tasks: BackgroundTasks,
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Complete user profile after registration

    This endpoint should be called after user registration and email verification
    to complete the user's dating profile with all required information.

    **Required Fields:**
    - name: Full name
    - username: Unique username (3-30 characters, alphanumeric and underscore only)
    - gender: User's gender
    - dob: Date of birth (YYYY-MM-DD format, must be 18+)
    - preferred_meeting_gender: Gender preference for matches

    **Optional Fields - Basic Info:**
    - bio: User bio/description (max 500 characters)
    - language: List of languages spoken (e.g., ["English", "Hindi", "Gujarati"])
    - religion: Religion (e.g., "Hindu", "Christian", "Muslim")
    - height: User's height (e.g., "5'10\"")

    **Optional Fields - Birth Details:**
    - place_of_birth: Birth place
    - place_birth_latitude: Latitude of birth place (-90 to 90)
    - place_birth_longitude: Longitude of birth place (-180 to 180)
    - birth_time: Birth time (HH:MM AM/PM format)

    **Optional Fields - Professional:**
    - work: Work information object with work_role and company_name
    - education: Education information object with college_name and passing_year

    **Optional Fields - Location:**
    - current_location: Current location object with location, latitude, and longitude

    **Optional Fields - Preferences:**
    - reason_for_joining: Why joining the app
    - preferred_distance_km: Preferred distance for matches (1-500 km)
    - distance_anywhere: Whether to match with people anywhere
    - relationship_goal: List of relationship goals
    - interests: List of interests
    - values_in_person: List of values important to the user
    - preferred_opening: Preferred conversation opener

    **Optional Fields - Lifestyle & Family:**
    - lifestyle: Lifestyle information (drinking, smoking, workout, star_sign)
    - family: Family information (have_kids, want_kids)

    **Optional Fields - Media & Gamification:**
    - photos_url: List of photo URLs (max 6)
    - boost_count: Number of profile boosts available (default: 0)
    - streak_count: Current streak count (default: 0)

    **Optional Fields - Subscription:**
    - plan_details: Subscription plan details object

    **Auto-calculated Fields:**
    - how_much_profile_completed: Profile completion percentage (0-100) - automatically calculated

    Requires authentication.
    """
    db = get_database()
    profile_service = ProfileService(db)
    
    # Check if profile is already completed
    if current_user.get("profile_completed"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Profile already completed. Use PUT /api/v1/profile/update to update your profile."
        )
    
    # Convert Pydantic model to dict
    profile_dict = profile_data.model_dump(exclude_none=True)

    # Complete profile
    success, message, updated_user, kundli_generated = await profile_service.complete_profile(
        str(current_user["_id"]),
        profile_dict,
        background_tasks  # Pass background_tasks for QR code generation
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message
        )

    # Schedule background task to calculate/recalculate matches if user has kundli
    # This runs whenever profile is completed, regardless of whether kundli was just generated
    if "kundli" in updated_user and updated_user["kundli"]:
        user_id = str(current_user["_id"])
        user_gender = updated_user.get("gender", "Unknown")
        print(f"Scheduling background task to generate kundli matches and AI compatibility for user {user_id}")
        background_tasks.add_task(
            generate_kundli_matches_background,
            db,
            user_id,
            updated_user["kundli"],
            user_gender
        )

    # Serialize user data
    user_data = profile_service.serialize_user_profile(updated_user, include_sensitive=False)

    return ProfileCompletionResponse(
        message=message,
        profile_completed=True,
        user=user_data
    )


@router.put("/update", response_model=ProfileUpdateResponse, status_code=status.HTTP_200_OK)
async def update_profile(
    profile_data: UpdateProfileRequest,
    background_tasks: BackgroundTasks,
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Update user profile

    Update any profile fields. All fields are optional.
    Only provided fields will be updated.

    **Important: Partial Object Updates**
    For nested objects (work, education, current_location, lifestyle, family, plan_details),
    you can update individual fields without affecting other fields in the same object.

    Example: If your current work is {"work_role": "Engineer", "company_name": "ABC Corp"}
    and you send {"work": {"work_role": "Senior Engineer"}}, the result will be:
    {"work_role": "Senior Engineer", "company_name": "ABC Corp"} (company_name is preserved)

    **Updatable Fields - Basic Info:**
    - name: Full name
    - username: Unique username
    - gender: User's gender
    - dob: Date of birth (YYYY-MM-DD)
    - bio: User bio/description (max 500 characters)
    - language: List of languages spoken
    - religion: Religion
    - height: User's height

    **Updatable Fields - Birth Details:**
    - place_of_birth: Birth place
    - place_birth_latitude: Latitude of birth place (-90 to 90)
    - place_birth_longitude: Longitude of birth place (-180 to 180)
    - birth_time: Birth time (HH:MM AM/PM)

    **Updatable Fields - Professional:**
    - work: Work information (work_role, company_name)
    - education: Education information (college_name, passing_year)

    **Updatable Fields - Location:**
    - current_location: Current location (location, latitude, longitude)

    **Updatable Fields - Preferences:**
    - reason_for_joining: Why joining the app
    - preferred_meeting_gender: Gender preference for matches
    - preferred_distance_km: Preferred distance for matches (1-500 km)
    - distance_anywhere: Whether to match with people anywhere
    - relationship_goal: List of relationship goals
    - interests: List of interests
    - values_in_person: List of values
    - preferred_opening: Preferred conversation opener

    **Updatable Fields - Lifestyle & Family:**
    - lifestyle: Lifestyle information (drinking, smoking, workout, star_sign)
    - family: Family information (have_kids, want_kids)

    **Updatable Fields - Media & Gamification:**
    - photos_url: List of photo URLs (max 6)
    - boost_count: Number of profile boosts available
    - streak_count: Current streak count

    **Updatable Fields - Subscription:**
    - plan_details: Subscription plan details

    **Auto-calculated Fields:**
    - how_much_profile_completed: Profile completion percentage - automatically recalculated on every update

    **Response:**
    Returns the complete updated user profile with all fields including the recalculated profile completion percentage.

    Requires authentication.
    """
    db = get_database()
    profile_service = ProfileService(db)
    
    # Convert Pydantic model to dict, excluding None values
    profile_dict = profile_data.model_dump(exclude_none=True)
    
    if not profile_dict:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No data provided for update"
        )
    
    # Update profile
    success, message, updated_user, kundli_regenerated = await profile_service.update_profile(
        str(current_user["_id"]),
        profile_dict
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message
        )

    # Schedule background task to recalculate matches if user has kundli
    # This runs whenever profile is updated, regardless of whether kundli was regenerated
    if "kundli" in updated_user and updated_user["kundli"]:
        user_id = str(current_user["_id"])
        user_gender = updated_user.get("gender", "Unknown")
        print(f"Scheduling background task to recalculate kundli matches and AI compatibility for user {user_id}")
        background_tasks.add_task(
            generate_kundli_matches_background,
            db,
            user_id,
            updated_user["kundli"],
            user_gender
        )

    # Serialize user data - returns ALL user fields
    user_data = profile_service.serialize_user_profile(updated_user, include_sensitive=False)

    return ProfileUpdateResponse(
        status_code=200,
        message="Profile updated successfully",
        user=user_data
    )


@router.get("/me/full", response_model=UserProfileFullResponse)
async def get_full_profile(
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Get current user's complete profile

    Returns all profile information including:
    - Basic info (name, username, bio, language, religion, height)
    - Birth details (place, coordinates, time)
    - Professional info (work, education)
    - Location (current_location)
    - Preferences (interests, relationship goals, distance, etc.)
    - Lifestyle & Family
    - Media (photos)
    - Gamification (boost_count, streak_count)
    - Subscription (plan_details)
    - Profile completion percentage
    - Account status and timestamps
    - App configuration (app_current_version, last_supported_version, maintenance)

    **Note:** Kundli data is excluded from this response.

    Requires authentication.
    """
    db = get_database()
    profile_service = ProfileService(db)
    app_config_service = AppConfigurationService(db)

    # Fetch fresh user data from database
    user_id = str(current_user["_id"])
    user = await profile_service.users_collection.find_one({"_id": ObjectId(user_id)})

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )

    if not user.get("is_active"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive"
        )

    # Serialize user data - exclude kundli
    user_data = profile_service.serialize_user_profile(
        user,
        include_sensitive=False,
        exclude_kundli=True
    )

    # Fetch app configuration
    app_configuration = await app_config_service.get_app_configuration()

    return UserProfileFullResponse(
        status_code=200,
        message="Profile retrieved successfully",
        user=user_data,
        app_configuration=app_configuration
    )


@router.get("/username/{username}", response_model=UserProfileFullResponse)
async def get_profile_by_username(
    username: str,
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Get user profile by username

    Returns complete profile information for the specified username including:
    - Basic info (name, username, bio, language, religion, height)
    - Birth details (place, coordinates, time)
    - Professional info (work, education)
    - Location (current_location)
    - Preferences (interests, relationship goals, distance, etc.)
    - Lifestyle & Family
    - Media (photos)
    - Gamification (boost_count, streak_count)
    - Subscription (plan_details)
    - Profile completion percentage
    - Account status and timestamps
    - App configuration (app_current_version, last_supported_version, maintenance)

    **Note:** Kundli data is excluded from this response.

    Requires authentication.
    """
    db = get_database()
    profile_service = ProfileService(db)
    app_config_service = AppConfigurationService(db)

    user = await profile_service.get_profile_by_username(username)

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )

    if not user.get("is_active"):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )

    # Serialize user data - exclude kundli
    user_data = profile_service.serialize_user_profile(
        user,
        include_sensitive=False,
        exclude_kundli=True
    )

    # Fetch app configuration
    app_configuration = await app_config_service.get_app_configuration()

    return UserProfileFullResponse(
        status_code=200,
        message="Profile retrieved successfully",
        user=user_data,
        app_configuration=app_configuration
    )


@router.get("/check-username/{username}")
async def check_username_availability(username: str):
    """
    Check if username is available (Public endpoint - no authentication required)

    Returns whether the specified username is available for use.
    This endpoint is publicly accessible to allow username validation during registration.

    **Parameters:**
    - **username**: Username to check (3-30 characters, alphanumeric and underscore only)

    **Returns:**
    - **username**: The username that was checked
    - **available**: Boolean indicating if username is available
    - **message**: Human-readable message about availability

    **Validation:**
    - Username can only contain letters, numbers, and underscores
    - Special characters like dots, hyphens, etc. are not allowed
    """
    import re

    # Validate username format - only letters, numbers, and underscores
    if not re.match(r'^[a-zA-Z0-9_]+$', username):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "msg": "Value error, Username can only contain letters, numbers, and underscores",
                "input": username
            }
        )

    db = get_database()
    profile_service = ProfileService(db)

    is_available = await profile_service.check_username_availability(username)

    return {
        "username": username,
        "available": is_available,
        "message": "Username is available" if is_available else "Username is already taken"
    }

