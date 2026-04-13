from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks, Query
from typing import Dict, Any, List
from bson import ObjectId
from app.api.dependencies import get_current_active_user
from app.core.database import get_database
from app.services.auth_service import AuthService
from app.services.profile_service import ProfileService
from app.services.deletion_service import DeletionService
from app.services.app_configuration_service import AppConfigurationService
from app.services.background_tasks import generate_kundli_matches_background
from app.schemas.user import UserResponse, UserUpdate, UserProfileResponse, UserFullResponse, UserUpdateResponse
from app.schemas.auth import ChangePasswordRequest, ChangePasswordResponse
from app.schemas.deletion import DeleteProfileRequest, DeleteProfileResponse


router = APIRouter()


@router.get("/me", response_model=UserFullResponse)
async def get_current_user_profile(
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

    return UserFullResponse(
        status_code=200,
        message="User profile retrieved successfully",
        user=user_data,
        app_configuration=app_configuration
    )


@router.get("/search", response_model=Dict[str, Any])
async def search_users(
    query: str = Query(..., min_length=1, description="Search query for name or username"),
    limit: int = Query(10, ge=1, le=50, description="Maximum number of results (default: 10, max: 50)"),
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Search users by name or username (partial match for autocomplete)

    **Search Logic:**
    - Case-insensitive partial matching
    - Searches both full name and username
    - Returns only active users
    - Excludes current user from results

    **Query Parameters:**
    - query: Search string (minimum 1 character)
    - limit: Maximum number of results (default: 10, max: 50)

    **Response Fields:**
    - profile_picture: User's profile picture URL
    - user_id: User's unique ID
    - name: User's full name
    - username: User's username

    **Use Case:** Autocomplete search for finding users

    Requires authentication.
    """
    db = get_database()
    users_collection = db.users

    current_user_id = str(current_user["_id"])

    # Build search query with case-insensitive regex for partial matching
    # MongoDB regex with 'i' flag for case-insensitive search
    search_pattern = {"$regex": query, "$options": "i"}

    # Search in both name and username fields
    search_query = {
        "$or": [
            {"name": search_pattern},
            {"username": search_pattern}
        ],
        "is_active": True,  # Only active users
        "_id": {"$ne": ObjectId(current_user_id)}  # Exclude current user
    }

    # Execute search with limit
    users_cursor = users_collection.find(
        search_query,
        {
            "_id": 1,
            "profile_picture": 1,
            "name": 1,
            "username": 1
        }
    ).limit(limit)

    users = await users_cursor.to_list(length=limit)

    # Format results
    results = []
    for user in users:
        results.append({
            "user_id": str(user["_id"]),
            "profile_picture": user.get("profile_picture", ""),
            "name": user.get("name", ""),
            "username": user.get("username", "")
        })

    return {
        "total_results": len(results),
        "query": query,
        "users": results,
        "message": f"Found {len(results)} user(s) matching '{query}'"
    }


@router.put("/me", response_model=UserUpdateResponse, status_code=status.HTTP_200_OK)
async def update_current_user_profile(
    user_update: UserUpdate,
    background_tasks: BackgroundTasks,
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Update current user's profile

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
    update_dict = user_update.model_dump(exclude_none=True)

    # Convert nested Pydantic models to dict
    if 'work' in update_dict and update_dict['work'] is not None:
        update_dict['work'] = dict(update_dict['work'])
    if 'education' in update_dict and update_dict['education'] is not None:
        update_dict['education'] = dict(update_dict['education'])
    if 'current_location' in update_dict and update_dict['current_location'] is not None:
        update_dict['current_location'] = dict(update_dict['current_location'])
    if 'lifestyle' in update_dict and update_dict['lifestyle'] is not None:
        update_dict['lifestyle'] = dict(update_dict['lifestyle'])
    if 'family' in update_dict and update_dict['family'] is not None:
        update_dict['family'] = dict(update_dict['family'])
    if 'plan_details' in update_dict and update_dict['plan_details'] is not None:
        update_dict['plan_details'] = dict(update_dict['plan_details'])

    if not update_dict:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No data provided for update"
        )

    # Update profile using ProfileService
    success, message, updated_user, kundli_regenerated = await profile_service.update_profile(
        str(current_user["_id"]),
        update_dict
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
    user_data = profile_service.serialize_user_profile(updated_user, include_sensitive=False, exclude_kundli=True)

    return UserUpdateResponse(
        status_code=200,
        message="User profile updated successfully",
        user=user_data
    )


@router.get("/{user_id}", response_model=UserFullResponse)
async def get_user_profile(
    user_id: str,
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Get user profile by user ID

    Returns complete profile information for the specified user ID including:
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

    # Validate ObjectId format
    try:
        ObjectId(user_id)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid user ID format"
        )

    # Get user from database
    user = await profile_service.users_collection.find_one({"_id": ObjectId(user_id)})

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

    return UserFullResponse(
        status_code=200,
        message="User profile retrieved successfully",
        user=user_data,
        app_configuration=app_configuration
    )


@router.delete("/me", response_model=DeleteProfileResponse, status_code=status.HTTP_200_OK)
async def delete_current_user(
    deletion_request: DeleteProfileRequest,
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Delete current user's account

    This endpoint performs the following actions:
    1. Archives the complete user profile to `deleted_profiles` collection
    2. Stores the deletion reason and metadata
    3. Soft deletes the user account (sets is_active=False)
    4. Cleans up related data (swipes, matches)

    **Required Fields:**
    - **reason**: Reason for deleting the profile (1-500 characters)

    **What happens to your data:**
    - Your profile is archived in a separate collection for record-keeping
    - Your account is deactivated (soft delete)
    - Your swipes and matches are marked as deleted
    - You can contact support to permanently delete all data

    Requires authentication.
    """
    db = get_database()
    deletion_service = DeletionService(db)

    user_id = str(current_user["_id"])

    # Delete profile and archive to deleted_profiles collection
    success, message, deleted_profile_id = await deletion_service.delete_profile(
        user_id,
        deletion_request.reason
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message
        )

    return DeleteProfileResponse(
        success=True,
        message=message,
        deleted_profile_id=deleted_profile_id
    )


@router.post("/change-password", response_model=ChangePasswordResponse, status_code=status.HTTP_200_OK)
async def change_password(
    request: ChangePasswordRequest,
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Change current user's password

    Allows users to change their password by providing:
    - **current_password**: Current password for verification
    - **new_password**: New password to set

    **Requirements:**
    - User must be authenticated
    - User must have registered with email/password (not OAuth)
    - Current password must be correct

    **Returns:**
    - Success message if password changed successfully

    **Errors:**
    - 400: If user registered with OAuth (Google/Apple)
    - 401: If current password is incorrect
    """
    db = get_database()
    auth_service = AuthService(db)

    # Change password
    success, message = await auth_service.change_password(
        str(current_user["_id"]),
        request.current_password,
        request.new_password
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST if "only available" in message else status.HTTP_401_UNAUTHORIZED,
            detail=message
        )

    return ChangePasswordResponse(
        status_code=200,
        message=message
    )

