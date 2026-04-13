from fastapi import APIRouter, Depends, HTTPException, status, Query, Body, BackgroundTasks
from typing import Dict, Any, List, Optional
from app.api.dependencies import get_current_active_user
from app.core.database import get_database
from app.services.kundli_service import KundliService
from app.services.swipe_service import SwipeService
from app.services.ai_compatibility_service import AICompatibilityService
from app.services.compatibility_compare_service import CompatibilityCompareService
from app.services.daily_cosmic_insights_service import DailyCosmicInsightsService
from app.services.realtime_notification_service import RealtimeNotificationService
from app.core.redis_client import redis_client
from app.models.swipe import SwipeRequest, SwipeResponse
from app.schemas.compatibility import (
    CompatibilityCompareRequest,
    CompatibilityCompareResponse,
    UserBasicInfo,
    CompatibilityDimensions,
    SaveCompareMatchRequest,
    SaveCompareMatchResponse,
    GetCompareMatchHistoryResponse,
    CompareMatchHistoryItem
)
from app.schemas.mutual_matches import MutualMatchesResponse
from bson import ObjectId
from datetime import datetime


router = APIRouter()


def normalize_gender(gender: str) -> str:
    """
    Normalize gender value to camelCase format
    Male/male -> male, Female/female -> female, Non-Binary/non-binary/nonBinary -> nonBinary
    """
    if not gender:
        return gender

    gender_lower = gender.lower().strip()
    if gender_lower == "male":
        return "male"
    elif gender_lower == "female":
        return "female"
    elif gender_lower in ["non-binary", "nonbinary"]:
        return "nonBinary"
    else:
        # If already in correct format, return as is
        if gender in ["male", "female", "nonBinary"]:
            return gender
        # Otherwise, try to normalize
        return gender.lower()


def calculate_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Calculate distance between two coordinates using Haversine formula
    Returns distance in kilometers

    Args:
        lat1: Latitude of first location
        lon1: Longitude of first location
        lat2: Latitude of second location
        lon2: Longitude of second location

    Returns:
        Distance in kilometers (rounded to 1 decimal place)
    """
    from math import radians, sin, cos, sqrt, atan2

    # Earth's radius in kilometers
    R = 6371.0

    # Convert degrees to radians
    lat1_rad = radians(lat1)
    lon1_rad = radians(lon1)
    lat2_rad = radians(lat2)
    lon2_rad = radians(lon2)

    # Differences
    dlat = lat2_rad - lat1_rad
    dlon = lon2_rad - lon1_rad

    # Haversine formula
    a = sin(dlat / 2)**2 + cos(lat1_rad) * cos(lat2_rad) * sin(dlon / 2)**2
    c = 2 * atan2(sqrt(a), sqrt(1 - a))

    distance = R * c

    return round(distance, 1)


def calculate_common_fields(current_user: Dict[str, Any], matched_user: Dict[str, Any]) -> Dict[str, Any]:
    """
    Calculate common/matching fields between current user and matched user
    Returns a dictionary with common values for highlighting in UI
    """
    common_data = {}

    # Common Languages
    current_languages = set(current_user.get("language", []))
    matched_languages = set(matched_user.get("language", []))
    common_languages = list(current_languages & matched_languages)
    common_data["common_languages"] = common_languages

    # Common Interests
    current_interests = set(current_user.get("interests", []))
    matched_interests = set(matched_user.get("interests", []))
    common_interests = list(current_interests & matched_interests)
    common_data["common_interests"] = common_interests

    # Common Values
    current_values = set(current_user.get("values_in_person", []))
    matched_values = set(matched_user.get("values_in_person", []))
    common_values = list(current_values & matched_values)
    common_data["common_values"] = common_values

    # Common Relationship Goals
    current_goals = set(current_user.get("relationship_goal", []))
    matched_goals = set(matched_user.get("relationship_goal", []))
    common_relationship_goals = list(current_goals & matched_goals)
    common_data["common_relationship_goals"] = common_relationship_goals

    # Same Religion
    current_religion = current_user.get("religion", "").lower().strip() if current_user.get("religion") else ""
    matched_religion = matched_user.get("religion", "").lower().strip() if matched_user.get("religion") else ""
    common_data["same_religion"] = current_religion == matched_religion if current_religion and matched_religion else False

    # Same Education (College)
    current_education = current_user.get("education", {})
    matched_education = matched_user.get("education", {})
    current_college = current_education.get("college_name", "").lower().strip() if isinstance(current_education, dict) else ""
    matched_college = matched_education.get("college_name", "").lower().strip() if isinstance(matched_education, dict) else ""
    common_data["same_college"] = current_college == matched_college if current_college and matched_college else False

    # Same Company
    current_work = current_user.get("work", {})
    matched_work = matched_user.get("work", {})
    current_company = current_work.get("company_name", "").lower().strip() if isinstance(current_work, dict) else ""
    matched_company = matched_work.get("company_name", "").lower().strip() if isinstance(matched_work, dict) else ""
    common_data["same_company"] = current_company == matched_company if current_company and matched_company else False

    # Calculate Distance Between Locations
    distance_text = ""
    current_location = current_user.get("current_location", {})
    matched_location = matched_user.get("current_location", {})

    if isinstance(current_location, dict) and isinstance(matched_location, dict):
        current_lat = current_location.get("latitude")
        current_lon = current_location.get("longitude")
        matched_lat = matched_location.get("latitude")
        matched_lon = matched_location.get("longitude")

        # Check if both users have valid coordinates
        if all([current_lat, current_lon, matched_lat, matched_lon]):
            try:
                distance_km = calculate_distance(
                    float(current_lat),
                    float(current_lon),
                    float(matched_lat),
                    float(matched_lon)
                )

                # Format distance text
                if distance_km < 1:
                    distance_text = "Less than 1 kilometer away"
                elif distance_km == 1:
                    distance_text = "1 kilometer away"
                else:
                    distance_text = f"{distance_km} kilometers away"
            except (ValueError, TypeError):
                distance_text = ""

    common_data["distance"] = distance_text

    # Lifestyle Matches
    current_lifestyle = current_user.get("lifestyle", {})
    matched_lifestyle = matched_user.get("lifestyle", {})
    if isinstance(current_lifestyle, dict) and isinstance(matched_lifestyle, dict):
        lifestyle_matches = {}

        # Drinking
        if current_lifestyle.get("drinking") and matched_lifestyle.get("drinking"):
            lifestyle_matches["drinking_match"] = current_lifestyle.get("drinking", "").lower() == matched_lifestyle.get("drinking", "").lower()

        # Smoking
        if current_lifestyle.get("smoking") and matched_lifestyle.get("smoking"):
            lifestyle_matches["smoking_match"] = current_lifestyle.get("smoking", "").lower() == matched_lifestyle.get("smoking", "").lower()

        # Workout
        if current_lifestyle.get("workout") and matched_lifestyle.get("workout"):
            lifestyle_matches["workout_match"] = current_lifestyle.get("workout", "").lower() == matched_lifestyle.get("workout", "").lower()

        # Star Sign
        if current_lifestyle.get("star_sign") and matched_lifestyle.get("star_sign"):
            lifestyle_matches["star_sign_match"] = current_lifestyle.get("star_sign", "").lower() == matched_lifestyle.get("star_sign", "").lower()

        common_data["lifestyle_matches"] = lifestyle_matches
    else:
        common_data["lifestyle_matches"] = {}

    # Family Preferences Match
    current_family = current_user.get("family", {})
    matched_family = matched_user.get("family", {})
    if isinstance(current_family, dict) and isinstance(matched_family, dict):
        family_matches = {}

        # Want Kids
        if current_family.get("want_kids") and matched_family.get("want_kids"):
            family_matches["want_kids_match"] = current_family.get("want_kids", "").lower() == matched_family.get("want_kids", "").lower()

        common_data["family_matches"] = family_matches
    else:
        common_data["family_matches"] = {}

    return common_data


@router.get("/my-matches", response_model=Dict[str, Any])
async def get_my_kundli_matches(
    current_user: Dict[str, Any] = Depends(get_current_active_user),
    sort_order: str = Query("asc", description="Sort order: 'asc' (ascending) or 'desc' (descending)"),
    min_score: Optional[float] = Query(None, description="Minimum score filter (0-100)", ge=0, le=100),
    max_score: Optional[float] = Query(None, description="Maximum score filter (0-100)", ge=0, le=100),
    gender_filter: Optional[List[str]] = Query(None, description="Filter by genders: ['male', 'female', 'nonBinary']"),
    limit: Optional[int] = Query(None, description="Maximum number of results", ge=1, le=1000)
):
    """
    Get current user's kundli matching scores with all other users

    Returns a list of matches sorted by score with user details.

    **Query Parameters:**
    - sort_order: 'asc' for ascending (default), 'desc' for descending
    - min_score: Filter matches with score >= min_score
    - max_score: Filter matches with score <= max_score
    - gender_filter: Filter matches by genders (list): ['male', 'female', 'nonBinary']
    - limit: Maximum number of results to return

    Requires authentication.
    """
    db = get_database()
    users_collection = db.users

    # Check if user has kundli
    if not current_user.get("kundli"):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Kundli not found. Please complete your profile with birth details."
        )

    user_id = str(current_user["_id"])

    # Get matches from kundli_matches collection
    matches = await KundliService.get_user_matches(
        db,
        user_id,
        sort_order=sort_order,
        min_score=min_score,
        max_score=max_score,
        gender_filter=gender_filter,
        limit=limit
    )

    if not matches:
        return {
            "total_matches": 0,
            "matches": [],
            "message": "No kundli matches found yet."
        }

    # Fetch user details for each match
    matches_list = []

    for match in matches:
        try:
            matched_user_id = match["matched_user_id"]
            matched_user = await users_collection.find_one({"_id": ObjectId(matched_user_id)})

            if matched_user and matched_user.get("is_active"):
                matches_list.append({
                    "user_id": matched_user_id,
                    "name": matched_user.get("name"),
                    "username": matched_user.get("username"),
                    "gender": normalize_gender(match["matched_user_gender"]),
                    "age": calculate_age(matched_user.get("dob")) if matched_user.get("dob") else None,
                    "cosmic_score": match.get("cosmic_score", 0),
                    "general_score": match.get("general_score", 0),
                    "compatibility": get_compatibility_label(match.get("cosmic_score", 0)),
                    "photos_url": matched_user.get("photos_url", [])[:1]  # First photo only
                })
        except Exception as e:
            print(f"Error fetching user {matched_user_id}: {e}")
            continue

    return {
        "total_matches": len(matches_list),
        "matches": matches_list,
        "sort_order": sort_order,
        "filters_applied": {
            "min_score": min_score,
            "max_score": max_score,
            "gender": gender_filter,
            "limit": limit
        }
    }


@router.get("/match-with/{matched_user_id}", response_model=Dict[str, Any])
async def get_match_with_user(
    matched_user_id: str,
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Get kundli matching score with a specific user

    Returns detailed matching information.

    Requires authentication.
    """
    db = get_database()
    users_collection = db.users

    # Check if current user has kundli
    if not current_user.get("kundli"):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Your kundli not found. Please complete your profile with birth details."
        )

    # Get the other user
    try:
        other_user = await users_collection.find_one({"_id": ObjectId(matched_user_id)})
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid user ID"
        )

    if not other_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )

    if not other_user.get("is_active"):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )

    # Check if other user has kundli
    if not other_user.get("kundli"):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Other user's kundli not found"
        )

    # Get match from kundli_matches collection
    user_id = str(current_user["_id"])
    match = await KundliService.get_match_between_users(db, user_id, matched_user_id)

    if match:
        return {
            "user_id": matched_user_id,
                "username": matched_user.get("username"),
                "profile_picture": matched_user.get("profile_picture"),
                "gender": normalize_gender(matched_user.get("gender")),
                "dob": matched_user.get("dob"),
                "age": calculate_age(matched_user.get("dob")) if matched_user.get("dob") else None,
            "compatibility": get_compatibility_label(match.get("cosmic_score", 0)),
            "message": f"Cosmic score: {match.get('cosmic_score', 0)}%, General score: {match.get('general_score', 0)}%"
        }
    else:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Match not found. This user may not have a kundli yet."
        )


@router.post("/regenerate-matches", response_model=Dict[str, Any])
async def regenerate_kundli_matches(
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Manually regenerate kundli matches with all users

    This recalculates matching scores with all users who have kundlis.
    Useful if you want to refresh your matches.

    Requires authentication.
    """
    db = get_database()

    # Check if user has kundli
    if not current_user.get("kundli"):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Kundli not found. Please complete your profile with birth details."
        )

    user_id = str(current_user["_id"])
    user_gender = current_user.get("gender", "Unknown")

    # Regenerate matches
    success = await KundliService.update_mutual_matches(
        db,
        user_id,
        current_user["kundli"],
        user_gender
    )

    if success:
        # Count matches from kundli_matches collection
        kundli_matches_collection = db.kundli_matches
        match_count = await kundli_matches_collection.count_documents({"user_id": user_id})

        return {
            "success": True,
            "message": "Kundli matches regenerated successfully",
            "total_matches": match_count
        }
    else:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to regenerate matches"
        )


def calculate_age(dob_str: str) -> Optional[int]:
    """Calculate age from date of birth string (YYYY-MM-DD)"""
    try:
        from datetime import datetime
        dob = datetime.strptime(dob_str, "%Y-%m-%d")
        today = datetime.today()
        age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
        return age
    except Exception:
        return None


def get_compatibility_label(score: int) -> str:
    """Get compatibility label based on score"""
    if score < 18:
        return "Low"
    elif score < 24:
        return "Average"
    elif score < 28:
        return "Good"
    else:
        return "Very Good"


def build_filters_response(
    normalized_genders: List[str],
    score_type: str,
    max_distance: Optional[float] = None,
    min_age: Optional[int] = None,
    max_age: Optional[int] = None,
    looking_for: Optional[List[str]] = None,
    interests: Optional[List[str]] = None,
    min_height: Optional[int] = None,
    max_height: Optional[int] = None,
    workout: Optional[str] = None,
    drinking: Optional[str] = None,
    smoking: Optional[str] = None,
    star_sign: Optional[str] = None,
    religion: Optional[str] = None
) -> Dict[str, Any]:
    """Build filters object for API response"""
    applied_filters = {
        "genders": normalized_genders,
        "score_type": score_type
    }

    # Add basic filters if applied
    if max_distance is not None:
        applied_filters["max_distance"] = max_distance
    if min_age is not None:
        applied_filters["min_age"] = min_age
    if max_age is not None:
        applied_filters["max_age"] = max_age

    # Add advanced filters if applied
    if looking_for:
        applied_filters["looking_for"] = looking_for
    if interests:
        applied_filters["interests"] = interests
    if min_height is not None:
        applied_filters["min_height"] = min_height
    if max_height is not None:
        applied_filters["max_height"] = max_height
    if workout:
        applied_filters["workout"] = workout
    if drinking:
        applied_filters["drinking"] = drinking
    if smoking:
        applied_filters["smoking"] = smoking
    if star_sign:
        applied_filters["star_sign"] = star_sign
    if religion:
        applied_filters["religion"] = religion

    return applied_filters


@router.get("/top-matches", response_model=Dict[str, Any])
async def get_top_kundli_matches(
    background_tasks: BackgroundTasks,
    genders: List[str] = Query(..., description="Filter by genders: ['male', 'female', 'nonBinary']"),
    score_type: str = Query(..., description="Score type: 'cosmic' or 'general'"),
    cursor: Optional[str] = Query(None, description="Cursor for pagination (pass 'next' from previous response, or omit to start fresh)"),
    current_latitude: Optional[float] = Query(None, ge=-90, le=90, description="Current latitude (optional, overrides database location)"),
    current_longitude: Optional[float] = Query(None, ge=-180, le=180, description="Current longitude (optional, overrides database location)"),
    # Basic Filters
    max_distance: Optional[float] = Query(None, ge=1, description="Maximum distance in km (optional)"),
    min_age: Optional[int] = Query(None, ge=18, le=100, description="Minimum age (optional)"),
    max_age: Optional[int] = Query(None, ge=18, le=100, description="Maximum age (optional)"),
    # Advanced Filters
    looking_for: Optional[List[str]] = Query(None, description="Filter by relationship goals as list (optional, e.g., ['Long-term partner', 'Marriage'])"),
    interests: Optional[List[str]] = Query(None, description="Filter by interests as list (optional, e.g., ['Yoga', 'Meditation', 'Travel'])"),
    min_height: Optional[int] = Query(None, ge=120, le=250, description="Minimum height in cm (optional, e.g., 150)"),
    max_height: Optional[int] = Query(None, ge=120, le=250, description="Maximum height in cm (optional, e.g., 200)"),
    workout: Optional[str] = Query(None, description="Filter by workout habit (optional)"),
    drinking: Optional[str] = Query(None, description="Filter by drinking habit (optional)"),
    smoking: Optional[str] = Query(None, description="Filter by smoking habit (optional)"),
    star_sign: Optional[str] = Query(None, description="Filter by star sign (optional)"),
    religion: Optional[str] = Query(None, description="Filter by religion (optional)"),
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    import time
    import logging
    logger = logging.getLogger(__name__)

    start_time = time.time()

    db = get_database()
    users_collection = db.users
    kundli_matches_collection = db.kundli_matches

    # Track daily streak and add rewards point (only once per day)
    from app.services.rewards_service import RewardsService
    rewards_service = RewardsService(db)
    user_id = str(current_user["_id"])

    logger.info(f"🎯 TOP-MATCHES request for user {user_id}")

    # VALIDATION: Check required parameters
    if not genders or len(genders) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="genders parameter is required and cannot be empty"
        )

    # VALIDATION: Ensure genders is a list
    if not isinstance(genders, list):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="genders must be an array of strings"
        )

    # VALIDATION: Remove empty strings from genders array
    genders = [g.strip() for g in genders if isinstance(g, str) and g.strip()]
    if len(genders) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="genders parameter cannot contain only empty strings"
        )

    # VALIDATION: Check score_type
    if score_type not in ["cosmic", "general"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="score_type must be either 'cosmic' or 'general'"
        )

    # VALIDATION: Check age range logic
    if min_age is not None and max_age is not None and min_age > max_age:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="min_age cannot be greater than max_age"
        )

    # VALIDATION: Check height range logic
    if min_height is not None and max_height is not None and min_height > max_height:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="min_height cannot be greater than max_height"
        )

    # VALIDATION: Check latitude/longitude - both must be provided together
    if (current_latitude is not None and current_longitude is None) or \
       (current_latitude is None and current_longitude is not None):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Both current_latitude and current_longitude must be provided together"
        )

    # ==================== FILTER VALIDATION & NORMALIZATION ====================
    # Handle incorrect types, empty arrays, empty strings, etc.

    # VALIDATION: Array filters (looking_for, interests)
    # - Treat empty arrays as None
    # - Remove empty strings from arrays
    # - Treat arrays with only empty strings as None
    if looking_for is not None:
        if not isinstance(looking_for, list):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="looking_for must be an array of strings"
            )
        # Remove empty strings
        looking_for = [item.strip() for item in looking_for if isinstance(item, str) and item.strip()]
        if len(looking_for) == 0:
            looking_for = None
            logger.info(f"   ⚠️  looking_for is empty/invalid, treating as None")

    if interests is not None:
        if not isinstance(interests, list):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="interests must be an array of strings"
            )
        # Remove empty strings
        interests = [item.strip() for item in interests if isinstance(item, str) and item.strip()]
        if len(interests) == 0:
            interests = None
            logger.info(f"   ⚠️  interests is empty/invalid, treating as None")



    if workout is not None:
        if not isinstance(workout, str):
            workout = str(workout).strip()
            logger.info(f"   ⚠️  workout was not string, converted to: {workout}")
        else:
            workout = workout.strip()
        if workout == "":
            workout = None
            logger.info(f"   ⚠️  workout is empty string, treating as None")

    if drinking is not None:
        if not isinstance(drinking, str):
            drinking = str(drinking).strip()
            logger.info(f"   ⚠️  drinking was not string, converted to: {drinking}")
        else:
            drinking = drinking.strip()
        if drinking == "":
            drinking = None
            logger.info(f"   ⚠️  drinking is empty string, treating as None")

    if smoking is not None:
        if not isinstance(smoking, str):
            smoking = str(smoking).strip()
            logger.info(f"   ⚠️  smoking was not string, converted to: {smoking}")
        else:
            smoking = smoking.strip()
        if smoking == "":
            smoking = None
            logger.info(f"   ⚠️  smoking is empty string, treating as None")

    if star_sign is not None:
        if not isinstance(star_sign, str):
            star_sign = str(star_sign).strip()
            logger.info(f"   ⚠️  star_sign was not string, converted to: {star_sign}")
        else:
            star_sign = star_sign.strip()
        if star_sign == "":
            star_sign = None
            logger.info(f"   ⚠️  star_sign is empty string, treating as None")

    if religion is not None:
        if not isinstance(religion, str):
            religion = str(religion).strip()
            logger.info(f"   ⚠️  religion was not string, converted to: {religion}")
        else:
            religion = religion.strip()
        if religion == "":
            religion = None
            logger.info(f"   ⚠️  religion is empty string, treating as None")

    # VALIDATION: Numeric filters (min_age, max_age, max_distance)
    # - Ensure they are numbers (int or float)
    # - Treat 0 or negative as None for max_distance
    if max_distance is not None:
        if not isinstance(max_distance, (int, float)):
            try:
                max_distance = float(max_distance)
                logger.info(f"   ⚠️  max_distance was not number, converted to: {max_distance}")
            except (ValueError, TypeError):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="max_distance must be a number"
                )
        if max_distance <= 0:
            max_distance = None
            logger.info(f"   ⚠️  max_distance is <= 0, treating as None")

    if min_age is not None:
        if not isinstance(min_age, int):
            try:
                min_age = int(min_age)
                logger.info(f"   ⚠️  min_age was not integer, converted to: {min_age}")
            except (ValueError, TypeError):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="min_age must be an integer"
                )

    if max_age is not None:
        if not isinstance(max_age, int):
            try:
                max_age = int(max_age)
                logger.info(f"   ⚠️  max_age was not integer, converted to: {max_age}")
            except (ValueError, TypeError):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="max_age must be an integer"
                )

    if min_height is not None:
        if not isinstance(min_height, int):
            try:
                min_height = int(min_height)
                logger.info(f"   ⚠️  min_height was not integer, converted to: {min_height}")
            except (ValueError, TypeError):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="min_height must be an integer"
                )

    if max_height is not None:
        if not isinstance(max_height, int):
            try:
                max_height = int(max_height)
                logger.info(f"   ⚠️  max_height was not integer, converted to: {max_height}")
            except (ValueError, TypeError):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="max_height must be an integer"
                )

    # Check and update daily streak (this will add 1 point if it's a new day)
    t1 = time.time()
    await rewards_service.check_and_update_daily_streak(user_id)
    logger.info(f"   ⏱️  check_and_update_daily_streak: {(time.time() - t1)*1000:.2f}ms")

    # Check if user has kundli
    if not current_user.get("kundli"):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Kundli not found. Please complete your profile with birth details."
        )

    # Validate score_type
    if score_type not in ["cosmic", "general"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid score_type. Must be 'cosmic' or 'general'"
        )

    # Validate and normalize genders
    allowed_genders = ["male", "female", "nonBinary"]
    normalized_genders = [normalize_gender(g) for g in genders]
    for gender in normalized_genders:
        if gender not in allowed_genders:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid gender: {gender}. Must be one of: {', '.join(allowed_genders)}"
            )

    user_id = str(current_user["_id"])

    # Get list of already swiped profile IDs (always exclude swiped profiles)
    t2 = time.time()
    swiped_profile_ids = await SwipeService.get_swiped_profile_ids(db, user_id)
    logger.info(f"   ⏱️  get_swiped_profile_ids: {(time.time() - t2)*1000:.2f}ms - {len(swiped_profile_ids)} swiped")

    # Determine which score field to sort by
    score_field = f"{score_type}_score"

    # Cache-based pagination to handle dynamic sorting (distance-based)
    # Cache key: top_matches_shown:{user_id}:{score_type}
    # Stores list of already shown matched_user_ids
    cache_key = f"top_matches_shown:{user_id}:{score_type}"
    shown_user_ids = []

    t_cache_1 = time.time()
    if cursor:
        # Cursor exists (cursor='next') - fetch shown IDs from cache based on score_type
        cached_ids = await redis_client.get(cache_key)
        if cached_ids and isinstance(cached_ids, list):
            shown_user_ids = cached_ids
            logger.info(f"   ⏱️  redis get cache (cursor='next'): {(time.time() - t_cache_1)*1000:.2f}ms - {len(shown_user_ids)} shown IDs")
        else:
            logger.info(f"   ⚠️  redis cache miss (cursor='next' but no cache found)")
    else:
        # No cursor (first request) - shown_user_ids remains empty, will delete cache after fetching
        logger.info(f"   📋 First request (no cursor) - shown_user_ids is empty")

    # Combine swiped profiles and shown profiles, remove duplicates
    # When cursor is empty: combined_excluded_ids = only swiped_profile_ids
    # When cursor='next': combined_excluded_ids = swiped_profile_ids + shown_user_ids (deduplicated)
    combined_excluded_ids = list(set(swiped_profile_ids + shown_user_ids))
    logger.info(f"   📋 Combined exclusion list: {len(swiped_profile_ids)} swiped + {len(shown_user_ids)} shown = {len(combined_excluded_ids)} total (after deduplication)")

    # Build base query
    query = {
        "user_id": user_id,
        "matched_user_gender": {"$in": normalized_genders}
    }

    # Exclude combined list (swiped + shown profiles)
    if combined_excluded_ids:
        query["matched_user_id"] = {"$nin": combined_excluded_ids}

    # PERFORMANCE OPTIMIZATION: Skip count_documents query (saves 50-70ms)
    # For cursor-based pagination, we don't need total count
    # We determine has_more by checking if we fetched the full limit

    # SMART FETCH LIMIT: Fetch more records when filters are applied to ensure we get at least 10 after filtering
    # - No filters: fetch 10 records
    # - With filters: fetch 50 records (to ensure at least 10 pass filters)
    has_filters = any([
        min_age, max_age, max_distance, looking_for, interests,
        min_height, max_height, workout, drinking, smoking, star_sign, religion
    ])
    fetch_limit = 50

    logger.info(f"   📊 Fetch strategy: {fetch_limit} records (has_filters={has_filters})")

    t4 = time.time()
    matches = await kundli_matches_collection.find(query).sort([
        (score_field, -1),  # Primary sort by score (descending)
        ("_id", -1)  # Secondary sort by _id for consistent cursor pagination
    ]).limit(fetch_limit).to_list(length=fetch_limit)
    logger.info(f"   ⏱️  find matches: {(time.time() - t4)*1000:.2f}ms - {len(matches)} matches fetched")

    # Early return if no matches found (saves processing time)
    if not matches:
        total_time = (time.time() - start_time) * 1000
        logger.info(f"   ✅ TOP-MATCHES completed - Total time: {total_time:.2f}ms - No matches found")
        return {
            "matches": [],
            "has_more": False,
            "next_cursor": None,
            "returned_count": 0,
            "message": f"No kundli matches found for {', '.join(normalized_genders)} users.",
            "filters": build_filters_response(
                normalized_genders, score_type, max_distance, min_age, max_age,
                looking_for, interests, min_height, max_height, workout, drinking, smoking, star_sign, religion
            )
        }

    # Get current user's location for distance calculation
    # Priority: 1. Request parameters, 2. Database location
    if current_latitude is not None and current_longitude is not None:
        current_lat = current_latitude
        current_lon = current_longitude
    else:
        current_location = current_user.get("current_location", {})
        current_lat = current_location.get("latitude") if isinstance(current_location, dict) else None
        current_lon = current_location.get("longitude") if isinstance(current_location, dict) else None

    # Initialize AI compatibility service (only if score_type is cosmic)
    ai_service = AICompatibilityService() if score_type == "cosmic" else None

    # PERFORMANCE OPTIMIZATION: Batch fetch all matched users in ONE query instead of 50 separate queries
    # This reduces 50 database queries to just 1 query (50x faster!)
    t5 = time.time()
    matched_user_ids = [match["matched_user_id"] for match in matches]
    matched_users_cursor = users_collection.find({
        "_id": {"$in": [ObjectId(uid) for uid in matched_user_ids]},
        "is_active": True,
        "how_much_profile_completed": {"$gte": 60}
    })
    matched_users_list = await matched_users_cursor.to_list(length=len(matched_user_ids))

    # Create a dictionary for O(1) lookup by user_id
    matched_users_dict = {str(user["_id"]): user for user in matched_users_list}
    logger.info(f"   ⏱️  batch fetch {len(matched_user_ids)} users: {(time.time() - t5)*1000:.2f}ms")

    # Fetch complete user profile data for each match and calculate distance
    matches_with_distance = []

    t6 = time.time()
    for match in matches:
        try:
            matched_user_id = match["matched_user_id"]
            matched_user = matched_users_dict.get(matched_user_id)

            if matched_user and matched_user.get("is_active"):
                # Apply filters
                should_include = True

                # Calculate age for age filter
                user_age = None
                if matched_user.get("dob"):
                    try:
                        from datetime import datetime
                        dob = matched_user["dob"]
                        if isinstance(dob, str):
                            dob = datetime.fromisoformat(dob.replace('Z', '+00:00'))
                        today = datetime.utcnow()
                        user_age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
                    except:
                        pass

                # IN-MEMORY FILTERS (cannot be done at database level efficiently)
                # These filters are applied after fetching records from DB

                # Age filter (requires calculating age from DOB)
                if min_age is not None and user_age is not None and user_age < min_age:
                    should_include = False
                if max_age is not None and user_age is not None and user_age > max_age:
                    should_include = False

                # Relationship goal filter (array intersection)
                if looking_for and should_include:
                    user_goals = matched_user.get("relationship_goal", [])
                    if not any(goal in user_goals for goal in looking_for):
                        should_include = False

                # Interests filter (array intersection)
                if interests and should_include:
                    user_interests = matched_user.get("interests", [])
                    if not any(interest in user_interests for interest in interests):
                        should_include = False

                # Height filter (range comparison like age)
                # Filter users who have height within min_height and max_height range
                if (min_height is not None or max_height is not None) and should_include:
                    user_height = matched_user.get("height")
                    # Handle both int and string heights (for backward compatibility)
                    if isinstance(user_height, str):
                        try:
                            user_height = int(user_height)
                        except (ValueError, TypeError):
                            user_height = None

                    # Apply min_height filter
                    if min_height is not None and user_height is not None and user_height < min_height:
                        should_include = False

                    # Apply max_height filter
                    if max_height is not None and user_height is not None and user_height > max_height:
                        should_include = False

                    # Exclude users with no height data when height filters are applied
                    if user_height is None:
                        should_include = False

                # Lifestyle filters
                lifestyle = matched_user.get("lifestyle", {})

                if workout and should_include:
                    if lifestyle.get("workout", "") != workout:
                        should_include = False

                if drinking and should_include:
                    if lifestyle.get("drinking", "") != drinking:
                        should_include = False

                if smoking and should_include:
                    if lifestyle.get("smoking", "") != smoking:
                        should_include = False

                if star_sign and should_include:
                    if lifestyle.get("star_sign", "") != star_sign:
                        should_include = False

                # Religion filter
                if religion and should_include:
                    if matched_user.get("religion", "") != religion:
                        should_include = False

                if not should_include:
                    continue

                # Calculate distance between users
                distance_km = None
                matched_location = matched_user.get("current_location", {})
                if isinstance(matched_location, dict):
                    matched_lat = matched_location.get("latitude")
                    matched_lon = matched_location.get("longitude")

                    # Calculate distance if both users have valid coordinates
                    if all([current_lat, current_lon, matched_lat, matched_lon]):
                        try:
                            distance_km = calculate_distance(
                                float(current_lat),
                                float(current_lon),
                                float(matched_lat),
                                float(matched_lon)
                            )
                        except (ValueError, TypeError):
                            distance_km = None

                # Apply max_distance filter
                if max_distance is not None and distance_km is not None and distance_km > max_distance:
                    continue

                # Store match with distance for sorting
                matches_with_distance.append({
                    "match": match,
                    "matched_user": matched_user,
                    "distance_km": distance_km if distance_km is not None else float('inf')  # Put users without location at the end
                })
        except Exception as e:
            logger.error(f"   ❌ Error processing user {matched_user_id}: {e}")
            continue

    logger.info(f"   ⏱️  filter and calculate distances: {(time.time() - t6)*1000:.2f}ms - {len(matches_with_distance)} passed filters")

    # Sort by distance first (nearby users first), then by score (higher score first)
    # Users with valid distance come first, sorted by distance
    # Then users without distance, sorted by score
    t7 = time.time()
    matches_with_distance.sort(key=lambda x: (
        x["distance_km"],  # Primary: distance (lower is better)
        -x["match"].get(score_field, 0)  # Secondary: score (higher is better, so negate)
    ))
    logger.info(f"   ⏱️  sort by distance and score: {(time.time() - t7)*1000:.2f}ms")

    # Return exactly 10 records (or less if not enough matches available)
    # Cache-based pagination ensures no duplicates across pages
    actual_count = min(10, len(matches_with_distance))
    top_matches = matches_with_distance[:actual_count]

    # Determine if there are more records available
    # has_more is true if we fetched the full fetch_limit (10 records)
    # This means there might be more matches in the database
    has_more = len(matches) >= 10

    # Update cache with shown user IDs and generate next cursor
    next_cursor = None
    if top_matches:
        # Collect matched_user_ids from current page (convert ObjectId to string)
        current_page_user_ids = [str(item["matched_user"]["_id"]) for item in top_matches]

        t_cache_update = time.time()

        if cursor:
            # Cursor='next' exists - Add newly fetched user IDs to existing shown_user_ids list
            all_shown_user_ids = shown_user_ids + current_page_user_ids

            # Update cache with combined list (24 hour expiry) - BLOCKING to prevent duplicates
            await redis_client.set(cache_key, all_shown_user_ids, expire=86400)
            logger.info(f"   ✅ redis set cache (blocking, cursor='next'): {(time.time() - t_cache_update)*1000:.2f}ms - {len(all_shown_user_ids)} total shown IDs (added {len(current_page_user_ids)} new)")
        else:
            # No cursor (first request) - Delete previous cache and create new cache with only current page IDs
            await redis_client.delete(cache_key)
            await redis_client.set(cache_key, current_page_user_ids, expire=86400)
            logger.info(f"   ✅ redis cache reset (blocking, first request): {(time.time() - t_cache_update)*1000:.2f}ms - Created new cache with {len(current_page_user_ids)} IDs")

        # Generate simple cursor (just a flag to indicate "next page")
        # The actual pagination state is managed in cache
        if has_more:
            next_cursor = "next"

    # PERFORMANCE OPTIMIZATION: Batch count likes for all matched users in ONE aggregation query
    # This reduces N separate count queries to just 1 aggregation query (N-times faster!)
    t8 = time.time()
    top_match_user_ids = [item["match"]["matched_user_id"] for item in top_matches]

    # Use MongoDB aggregation to count likes for all users at once
    swipes_collection = db.swipes
    likes_aggregation = await swipes_collection.aggregate([
        {
            "$match": {
                "matched_profile_user_id": {"$in": top_match_user_ids},
                "swipe_type": {"$in": ["right", "cosmic_boost"]}
            }
        },
        {
            "$group": {
                "_id": "$matched_profile_user_id",
                "count": {"$sum": 1}
            }
        }
    ]).to_list(length=len(top_match_user_ids))

    # Create a dictionary for O(1) lookup
    likes_count_dict = {item["_id"]: item["count"] for item in likes_aggregation}
    logger.info(f"   ⏱️  batch count likes for {len(top_match_user_ids)} users: {(time.time() - t8)*1000:.2f}ms")

    # Build complete user profiles
    matches_list = []

    t9 = time.time()
    for item in top_matches:
        try:
            match = item["match"]
            matched_user = item["matched_user"]
            distance_km = item["distance_km"] if item["distance_km"] != float('inf') else None
            matched_user_id = match["matched_user_id"]

            # Calculate common fields between current user and matched user
            common_fields = calculate_common_fields(current_user, matched_user)

            # Only generate/fetch AI compatibility data if score_type is 'cosmic'
            compatibility_dimensions = None
            cosmic_breakdown = None
            numerology_harmony = None

            # Get likes count from pre-fetched dictionary (O(1) lookup, no database query!)
            how_many_like_got_matched_user = likes_count_dict.get(matched_user_id, 0)

            # Check if photo is verified (using verified_status field)
            verified_status = matched_user.get("verified_status", "unverified")
            is_photo_verified = verified_status == "verified"  # Only "verified" status means truly verified

            # Build complete user profile
            user_profile = {
                "user_id": matched_user_id,
                "email": matched_user.get("email"),
                "name": matched_user.get("name"),
                "username": matched_user.get("username"),
                "profile_picture": matched_user.get("profile_picture"),
                "gender": normalize_gender(matched_user.get("gender")),
                "dob": matched_user.get("dob"),
                "age": calculate_age(matched_user.get("dob")) if matched_user.get("dob") else None,

                # Birth Details
                "place_of_birth": matched_user.get("place_of_birth"),
                "place_birth_latitude": matched_user.get("place_birth_latitude"),
                "place_birth_longitude": matched_user.get("place_birth_longitude"),
                "birth_time": matched_user.get("birth_time"),

                # Basic Info
                "height": matched_user.get("height"),
                "bio": matched_user.get("bio"),
                "language": matched_user.get("language", []),
                "religion": matched_user.get("religion"),
                "reason_for_joining": matched_user.get("reason_for_joining"),

                # Professional Information
                "work": matched_user.get("work"),
                "education": matched_user.get("education"),

                # Location
                "current_location": matched_user.get("current_location"),

                # Distance (calculated from current user's location)
                "distance_km": distance_km,

                # Preferences
                "preferred_meeting_gender": matched_user.get("preferred_meeting_gender"),
                "preferred_distance_km": matched_user.get("preferred_distance_km"),
                "distance_anywhere": matched_user.get("distance_anywhere", False),
                "relationship_goal": matched_user.get("relationship_goal", []),

                # Interests and Values
                "interests": matched_user.get("interests", []),
                "values_in_person": matched_user.get("values_in_person", []),

                # Lifestyle
                "lifestyle": matched_user.get("lifestyle"),

                # Family
                "family": matched_user.get("family"),

                # Photos
                "photos_url": matched_user.get("photos_url", []),

                # Conversation
                "preferred_opening": matched_user.get("preferred_opening"),

                # Gamification
                "boost_count": matched_user.get("boost_count", 0),
                "streak_count": matched_user.get("streak_count", 0),

                # Subscription
                "plan_details": matched_user.get("plan_details"),

                # Profile Completion
                "how_much_profile_completed": matched_user.get("how_much_profile_completed", 0),

                # Matching scores
                "cosmic_score": match.get("cosmic_score", 0),
                "general_score": match.get("general_score", 0),
                "compatibility": get_compatibility_label(match.get("cosmic_score", 0)),

                # Account status
                "verified_status": verified_status,  # New field: "unverified", "process", "verified"
                "is_verified": matched_user.get("is_verified", False),  # Deprecated: kept for backward compatibility
                "is_premium": matched_user.get("is_premium", False),
                "profile_completed": matched_user.get("profile_completed", False),

                # Common/Matching Fields (for UI highlighting)
                "common_fields": common_fields,

                # New fields for frontend filtering
                "how_many_like_got_matched_user": how_many_like_got_matched_user,
                "is_photo_verified": is_photo_verified
            }

            if score_type == "cosmic":
                # Check if AI dimensions are already stored in the match document
                ai_data_missing = False
                if "ai_dimensions" in match and match["ai_dimensions"]:
                    # Use stored AI dimensions
                    ai_dimensions = match["ai_dimensions"]
                    compatibility_dimensions = ai_service.format_dimensions_for_response(ai_dimensions)
                else:
                    # Generate AI dimensions if not stored (fallback)
                    ai_dimensions = await ai_service.generate_compatibility_dimensions(
                        current_user,
                        matched_user
                    )
                    compatibility_dimensions = ai_service.format_dimensions_for_response(ai_dimensions)
                    ai_data_missing = True

                # Check if cosmic breakdown is already stored
                if "cosmic_breakdown" in match and match["cosmic_breakdown"]:
                    cosmic_breakdown = match["cosmic_breakdown"]
                else:
                    # Generate cosmic breakdown if not stored (fallback)
                    cosmic_breakdown = await ai_service.generate_cosmic_breakdown(
                        current_user,
                        matched_user
                    )
                    ai_data_missing = True

                # Check if numerology harmony is already stored
                if "numerology_harmony" in match and match["numerology_harmony"]:
                    numerology_harmony = match["numerology_harmony"]
                else:
                    # Generate numerology harmony if not stored (fallback)
                    numerology_harmony = await ai_service.generate_numerology_harmony(
                        current_user,
                        matched_user
                    )
                    ai_data_missing = True

                # If any AI data was generated (not from DB), save it back to the database
                if ai_data_missing:
                    await kundli_matches_collection.update_one(
                        {
                            "user_id": user_id,
                            "matched_user_id": matched_user_id
                        },
                        {
                            "$set": {
                                "ai_dimensions": ai_dimensions,
                                "cosmic_breakdown": cosmic_breakdown,
                                "numerology_harmony": numerology_harmony
                            }
                        }
                    )
                    print(f"[TOP-MATCHES] Saved generated AI compatibility data to database for {user_id} -> {matched_user_id}")

                # Only include AI compatibility data if score_type is 'cosmic'
                user_profile["compatibility_dimensions"] = compatibility_dimensions
                user_profile["cosmic_breakdown"] = cosmic_breakdown
                user_profile["numerology_harmony"] = numerology_harmony

            matches_list.append(user_profile)
        except Exception as e:
            logger.error(f"   ❌ Error building profile for user {matched_user_id}: {e}")
            continue

    logger.info(f"   ⏱️  build user profiles: {(time.time() - t9)*1000:.2f}ms - {len(matches_list)} profiles built")

    total_time = (time.time() - start_time) * 1000
    logger.info(f"   ✅ TOP-MATCHES completed - Total time: {total_time:.2f}ms - Returned {len(matches_list)} matches")

    return {
        "matches": matches_list,
        "has_more": has_more,
        "next_cursor": next_cursor,
        "returned_count": len(matches_list),
        "filters": build_filters_response(
            normalized_genders, score_type, max_distance, min_age, max_age,
            looking_for, interests, min_height, max_height, workout, drinking, smoking, star_sign, religion
        ),
        "message": f"{len(matches_list)} matches found based on {score_type} score and distance"
    }


@router.post("/swipe", response_model=Dict[str, Any])
async def swipe_on_profile(
    swipe_request: SwipeRequest = Body(...),
    background_tasks: BackgroundTasks = BackgroundTasks(),
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    OPTIMIZED Swipe API - Record swipe or add comment (Target: <500ms)

    **Logic Flow:**

    **Case 1: Only comment provided (no swipe_type)**
    - Directly inserts new record with comment and matched_user_id
    - Use case: User wants to add a comment without swiping

    **Case 2: swipe_type provided**
    - Step 1: Check if record exists for this user-profile pair
    - Step 2a: If exists AND has swipe_type → Return error "already swiped"
    - Step 2b: If exists WITHOUT swipe_type → Update record with swipe_type
    - Step 2c: If NOT exists → Insert new record with swipe_type
    - Step 3: Check for mutual match (if swipe_type is 'right')

    **Request Body:**
    - matched_profile_user_id: The profile user ID (REQUIRED)
    - swipe_type: 'left', 'right', or 'cosmic_boost' (OPTIONAL)
    - comment: Optional comment (OPTIONAL)

    **Returns:**
    - Swipe confirmation with timing logs
    - Mutual match status (if swipe_type is 'right')
    - Performance warning if > 500ms

    **Performance Optimizations:**
    - Parallel database queries (existing_swipe + user_validation)
    - Single atomic update operations
    - Background notifications (non-blocking)
    - Comprehensive timing logs

    Requires authentication.
    """
    import time
    import logging

    logger = logging.getLogger(__name__)
    start_time = time.time()

    logger.info(f"🎯 SWIPE request for user {current_user.get('_id')}")

    db = get_database()

    # Validate swipe_type if provided
    t1 = time.time()
    if swipe_request.swipe_type is not None and swipe_request.swipe_type not in ["left", "right", "cosmic_boost"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid swipe_type. Must be 'left', 'right', or 'cosmic_boost'"
        )
    logger.info(f"   ⏱️  validate swipe_type: {(time.time() - t1)*1000:.2f}ms")

    user_id = str(current_user["_id"])
    users_collection = db.users

    # Record the swipe or update comment
    t2 = time.time()
    success, message, swipe_data = await SwipeService.record_swipe(
        db,
        user_id,
        swipe_request.matched_profile_user_id,
        swipe_request.swipe_type,
        swipe_request.comment if swipe_request.comment else ""
    )
    logger.info(f"   ⏱️  record_swipe: {(time.time() - t2)*1000:.2f}ms")

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message
        )

    # Create bidirectional conversation in background if comment is provided
    if swipe_request.comment and swipe_request.comment.strip():
        background_tasks.add_task(
            SwipeService.create_conversation_with_comment,
            db,
            user_id,
            swipe_request.matched_profile_user_id,
            swipe_request.comment
        )
        logger.info(f"   ✅ Conversation creation with comment scheduled in background (0ms blocking)")

    # Get current user's name for notifications
    current_user_name = current_user.get("name", "Someone")

    # Check if it's a mutual match (both swiped right)
    # Only check for mutual match if swipe_type is provided and is 'right'
    is_mutual_match = False
    matched_user_data = None

    if swipe_request.swipe_type == "right":
        t3 = time.time()
        is_mutual_match = await SwipeService.check_mutual_match(
            db,
            user_id,
            swipe_request.matched_profile_user_id
        )
        logger.info(f"   ⏱️  check_mutual_match: {(time.time() - t3)*1000:.2f}ms - is_match={is_mutual_match}")

        # If it's a mutual match, fetch the matched user's basic data
        if is_mutual_match:
            t4 = time.time()
            matched_user = await users_collection.find_one(
                {"_id": ObjectId(swipe_request.matched_profile_user_id)},
                {
                    "name": 1,
                    "username": 1,
                    "profile_picture": 1,
                    "gender": 1,
                    "age": 1,
                    "preferred_opening": 1
                }
            )
            logger.info(f"   ⏱️  fetch matched_user: {(time.time() - t4)*1000:.2f}ms")

            if matched_user:
                matched_user_data = {
                    "user_id": str(matched_user["_id"]),
                    "name": matched_user.get("name"),
                    "username": matched_user.get("username"),
                    "profile_picture": matched_user.get("profile_picture"),
                    "gender": matched_user.get("gender"),
                    "preferred_opening": matched_user.get("preferred_opening")
                }

                matched_user_name = matched_user.get("name", "Someone")

                # OPTIMIZATION: Get cosmic score and send notifications in background
                async def send_match_notifications():
                    # Get cosmic score if available
                    kundli_match = await db.kundli_matches.find_one({
                        "user_id": user_id,
                        "matched_user_id": swipe_request.matched_profile_user_id
                    })
                    cosmic_score = kundli_match.get("cosmic_score") if kundli_match else None

                    notification_service = RealtimeNotificationService(db)

                    # Send notification to current user
                    await notification_service.send_new_matches_notification(
                        user_id=user_id,
                        match_user_id=swipe_request.matched_profile_user_id,
                        match_name=matched_user_name,
                        cosmic_score=cosmic_score
                    )

                    # Send notification to matched user
                    await notification_service.send_new_matches_notification(
                        user_id=swipe_request.matched_profile_user_id,
                        match_user_id=user_id,
                        match_name=current_user_name,
                        cosmic_score=cosmic_score
                    )

                if background_tasks:
                    background_tasks.add_task(send_match_notifications)
                logger.info(f"   ✅ new_matches notifications scheduled in background (0ms blocking)")

        # If NOT a mutual match, send "new_admires" notification
        # (Only send like notification if they haven't matched yet)
        else:
            async def send_admires_notification():
                notification_service = RealtimeNotificationService(db)
                await notification_service.send_new_admires_notification(
                    user_id=swipe_request.matched_profile_user_id,
                    admirer_user_id=user_id,
                    admirer_name=current_user_name
                )

            if background_tasks:
                background_tasks.add_task(send_admires_notification)
            logger.info(f"   ✅ new_admires notification scheduled in background (0ms blocking)")

    # Also send "new_admires" for cosmic_boost (even if not checking for match)
    elif swipe_request.swipe_type == "cosmic_boost":
        async def send_admires_notification():
            notification_service = RealtimeNotificationService(db)
            await notification_service.send_new_admires_notification(
                user_id=swipe_request.matched_profile_user_id,
                admirer_user_id=user_id,
                admirer_name=current_user_name
            )

        if background_tasks:
            background_tasks.add_task(send_admires_notification)
        logger.info(f"   ✅ new_admires notification (cosmic_boost) scheduled in background (0ms blocking)")

    # Prepare response
    t5 = time.time()
    response = {
        "success": True,
        "message": message,
        "swipe_data": {
            "user_id": swipe_data["user_id"],
            "matched_profile_user_id": swipe_data["matched_profile_user_id"],
            "swipe_type": swipe_data.get("swipe_type"),  # May be None for comment-only
            "comment": swipe_data.get("comment", ""),
            "created_at": swipe_data.get("created_at").isoformat() if swipe_data.get("created_at") else None
        },
        "is_mutual_match": is_mutual_match
    }

    # Add matched user data if it's a mutual match
    if is_mutual_match and matched_user_data:
        response["matched_user"] = matched_user_data

    logger.info(f"   ⏱️  build response: {(time.time() - t5)*1000:.2f}ms")

    total_time = (time.time() - start_time) * 1000

    # Performance warning if > 500ms
    if total_time > 500:
        logger.warning(f"   ⚠️  SWIPE SLOW - Total time: {total_time:.2f}ms (target: <500ms)")
    else:
        logger.info(f"   ✅ SWIPE completed - Total time: {total_time:.2f}ms (target: <500ms)")

    return response


@router.get("/swipe-statistics", response_model=Dict[str, Any])
async def get_swipe_statistics(
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Get swipe statistics for the current user

    Returns statistics about the user's swipe activity including:
    - Total swipes
    - Right swipes (likes)
    - Left swipes (passes)

    Requires authentication.
    """
    db = get_database()
    user_id = str(current_user["_id"])

    # Get swipe statistics
    stats = await SwipeService.get_swipe_statistics(db, user_id)

    return {
        "user_id": user_id,
        "statistics": stats,
        "message": "Swipe statistics retrieved successfully"
    }


@router.get("/mutual-matches", response_model=MutualMatchesResponse)
async def get_mutual_matches(
    cursor: Optional[str] = Query(None, description="Cursor for pagination (pass 'next' from previous response, or omit to start fresh)"),
    limit: int = Query(10, ge=1, le=50, description="Number of results per page (default: 10, max: 50)"),
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Get all mutual matches for the current user with cache-based pagination

    Returns profiles where both users have liked each other (swiped right or cosmic_boost).
    This is the list of users you can chat with.

    **Mutual Match Criteria:**
    - Current user swiped right/cosmic_boost on them
    - They also swiped right/cosmic_boost on current user

    **Response includes:**
    - User profile details (name, photos, bio, etc.)
    - Compatibility scores (cosmic and general)
    - When the match occurred
    - Online status and verification status

    **Pagination Behavior:**
    - First request (no cursor): Returns fresh results and clears any previous pagination cache
    - Subsequent requests (with cursor='next'): Returns next page excluding already shown profiles
    - Cache expires after 24 hours automatically
    - Results are sorted by most recent match first

    **Use Case:**
    - Display list of users the current user can chat with
    - Only mutual matches can send messages to each other

    Requires authentication.
    """
    import time
    import logging

    logger = logging.getLogger(__name__)
    start_time = time.time()

    logger.info(f"🎯 MUTUAL-MATCHES request for user {current_user.get('_id')}")

    db = get_database()
    user_id = str(current_user["_id"])

    # Cache-based pagination
    cache_key = f"mutual_matches_shown:{user_id}"
    shown_user_ids = []

    t1 = time.time()
    if cursor:
        # Cursor exists - fetch shown IDs from cache
        cached_ids = await redis_client.get(cache_key)
        if cached_ids and isinstance(cached_ids, list):
            shown_user_ids = cached_ids
            logger.info(f"   📋 Loaded {len(shown_user_ids)} shown user IDs from cache")
    else:
        # No cursor (first request) - clear cache and start fresh
        await redis_client.delete(cache_key)
        logger.info(f"   🗑️ Cleared pagination cache (fresh start)")
    logger.info(f"   ⏱️  cache operations: {(time.time() - t1)*1000:.2f}ms")

    # Get mutual matches with exclusion list
    t2 = time.time()
    matches, total_count = await SwipeService.get_mutual_matches(
        db,
        user_id,
        limit=limit,
        exclude_user_ids=shown_user_ids
    )
    logger.info(f"   ⏱️  get_mutual_matches: {(time.time() - t2)*1000:.2f}ms - {len(matches)} matches fetched")

    # CRITICAL FIX: Update cache synchronously (blocking) to prevent showing duplicate profiles
    next_cursor = None
    if matches:
        # Collect user_ids from current page
        current_page_user_ids = [match["user_id"] for match in matches]

        # Add to shown_user_ids list
        all_shown_user_ids = shown_user_ids + current_page_user_ids

        # Store updated list in cache (24 hour expiry) - BLOCKING to ensure cache is updated before response
        # This ensures the next request will have the updated list of shown profiles
        t_cache_update = time.time()
        await redis_client.set(cache_key, all_shown_user_ids, expire=86400)
        logger.info(f"   ✅ redis set cache (blocking): {(time.time() - t_cache_update)*1000:.2f}ms - {len(all_shown_user_ids)} total shown IDs")

        # Generate cursor if there might be more results
        if len(matches) >= limit:
            next_cursor = "next"

    t3 = time.time()
    response = MutualMatchesResponse(
        success=True,
        total_matches=total_count,
        returned_count=len(matches),
        has_more=next_cursor is not None,
        next_cursor=next_cursor,
        matches=matches
    )
    logger.info(f"   ⏱️  build response: {(time.time() - t3)*1000:.2f}ms")

    total_time = (time.time() - start_time) * 1000
    logger.info(f"   ✅ MUTUAL-MATCHES completed - Total time: {total_time:.2f}ms")

    return response


@router.get("/likes-you", response_model=Dict[str, Any])
async def get_likes_you(
    cursor: Optional[str] = Query(None, description="Cursor for pagination (pass 'next' from previous response, or omit to start fresh)"),
    limit: int = Query(10, ge=1, le=50, description="Number of results per page (default: 10, max: 50)"),
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Get users who have liked (swiped right or cosmic_boost) the current user with cache-based pagination

    **Logic:**
    - Find swipes where matched_profile_user_id = current_user_id
    - Filter by swipe_type = 'right' or 'cosmic_boost'
    - Exclude users that current user has already swiped on (left, right, or cosmic_boost)
    - Sort: cosmic_boost users first, then right swiped users

    This endpoint returns paginated list of users who liked you with:
    - user_id: User's unique identifier
    - profile_picture: User's profile picture URL
    - username: User's username
    - name: User's full name
    - gender: User's gender
    - age: User's age (calculated from DOB)
    - is_cosmic_boosted: Whether user used cosmic boost
    - is_photo_verified: Whether the user's photo is verified
    - is_premium: Whether the user has premium subscription
    - distance_km: Distance between you and the user
    - how_many_like_got_matched_user: Count of likes the user has received

    **Frontend Filters:**
    - Top Picks: Filter by how_many_like_got_matched_user (users with more likes)
    - Nearby: Filter by distance_km (sort by distance ascending)
    - Photo Verified: Filter by is_photo_verified === true

    **Pagination Behavior:**
    - First request (no cursor): Returns fresh results and clears any previous pagination cache
    - Subsequent requests (with cursor='next'): Returns next page excluding already shown profiles
    - Cache expires after 24 hours automatically

    **Query Parameters:**
    - cursor: Pagination cursor (pass 'next' from previous response, or omit to start fresh)
    - limit: Number of results per page (default: 10, max: 50)

    **Returns:**
    - Users who have liked you
    - Pagination metadata (has_more, next_cursor)
    - Users sorted by: cosmic_boost first, then right swipes

    Requires authentication.
    """
    import time
    import logging

    logger = logging.getLogger(__name__)
    start_time = time.time()

    logger.info(f"🎯 LIKES-YOU request for user {current_user.get('_id')}")

    db = get_database()
    user_id = str(current_user["_id"])

    # Cache-based pagination
    cache_key = f"likes_you_shown:{user_id}"
    shown_user_ids = []

    t1 = time.time()
    if cursor:
        # Cursor exists - fetch shown IDs from cache
        cached_ids = await redis_client.get(cache_key)
        if cached_ids and isinstance(cached_ids, list):
            shown_user_ids = cached_ids
            logger.info(f"   📋 Loaded {len(shown_user_ids)} shown user IDs from cache")
    else:
        # No cursor (first request) - clear cache and start fresh
        await redis_client.delete(cache_key)
        logger.info(f"   🗑️ Cleared pagination cache (fresh start)")
    logger.info(f"   ⏱️  cache operations: {(time.time() - t1)*1000:.2f}ms")
    print(shown_user_ids)

    # Fetch all mutual matches user IDs from swipes collection
    t_mutual = time.time()
    swipes_collection = db.swipes

    # Find mutual matches: users where both swiped right on each other
    # Step 1: Get all users current user swiped right on
    my_swipes = await swipes_collection.find(
        {
            "user_id": user_id,
            "swipe_type": {"$in": ["right", "cosmic_boost"]}
        },
        {"matched_profile_user_id": 1, "_id": 0}
    ).to_list(length=None)

    my_swiped_user_ids = [swipe["matched_profile_user_id"] for swipe in my_swipes]

    # Step 2: Find which of those users also swiped right on current user (mutual matches)
    mutual_swipes = await swipes_collection.find(
        {
            "user_id": {"$in": my_swiped_user_ids},
            "matched_profile_user_id": user_id,
            "swipe_type": {"$in": ["right", "cosmic_boost"]}
        },
        {"user_id": 1, "_id": 0}
    ).to_list(length=None)

    mutual_match_user_ids = [swipe["user_id"] for swipe in mutual_swipes]
    print(mutual_match_user_ids)
    logger.info(f"   ⏱️  fetch mutual matches: {(time.time() - t_mutual)*1000:.2f}ms - {len(mutual_match_user_ids)} mutual matches found")

    my_swipes_new = await swipes_collection.find(
        {
            "user_id": user_id,
            "swipe_type": "left"
        },
        {"matched_profile_user_id": 1, "_id": 0}
    ).to_list(length=None)

    my_swiped_user_ids_new = [swipe_new["matched_profile_user_id"] for swipe_new in my_swipes_new]

    # Combine mutual matches and shown_user_ids, remove duplicates
    exclude_user_ids = list(set(shown_user_ids + mutual_match_user_ids + my_swiped_user_ids_new))
    logger.info(f"   📋 Combined exclusion list: {len(shown_user_ids)} shown + {len(mutual_match_user_ids)} mutual = {len(exclude_user_ids)} total (after deduplication)")

    # OPTIMIZATION: Use aggregation pipeline to get likes with exclusions in ONE query
    t2 = time.time()
    users_list, total_count = await SwipeService.get_users_who_liked_me(
        db,
        user_id,
        limit=limit,
        exclude_user_ids=exclude_user_ids,
        current_user_location=current_user.get("current_location", {})
    )
    logger.info(f"   ⏱️  get_users_who_liked_me: {(time.time() - t2)*1000:.2f}ms - {len(users_list)} users fetched")

    if not users_list:
        logger.info(f"   ✅ LIKES-YOU completed - Total time: {(time.time() - start_time)*1000:.2f}ms - No likes found")
        return {
            "total_likes": 0,
            "returned_count": 0,
            "has_more": False,
            "next_cursor": None,
            "users": [],
            "message": "No users have liked you yet"
        }

    # CRITICAL FIX: Update cache synchronously (blocking) to prevent showing duplicate profiles
    next_cursor = None
    if users_list:
        # Collect user_ids from current page
        current_page_user_ids = [user["user_id"] for user in users_list]

        # Add to shown_user_ids list
        all_shown_user_ids = shown_user_ids + current_page_user_ids

        # Store updated list in cache (24 hour expiry) - BLOCKING to ensure cache is updated before response
        # This ensures the next request will have the updated list of shown profiles
        t_cache_update = time.time()
        await redis_client.set(cache_key, all_shown_user_ids, expire=86400)
        logger.info(f"   ✅ redis set cache (blocking): {(time.time() - t_cache_update)*1000:.2f}ms - {len(all_shown_user_ids)} total shown IDs")

        # Generate cursor if there might be more results
        if len(users_list) >= limit:
            next_cursor = "next"

    t3 = time.time()
    response = {
        "total_likes": total_count,
        "returned_count": len(users_list),
        "has_more": next_cursor is not None,
        "next_cursor": next_cursor,
        "users": users_list,
        "message": f"{len(users_list)} users who liked you"
    }
    logger.info(f"   ⏱️  build response: {(time.time() - t3)*1000:.2f}ms")

    total_time = (time.time() - start_time) * 1000
    logger.info(f"   ✅ LIKES-YOU completed - Total time: {total_time:.2f}ms")

    return response


@router.get("/you-like", response_model=Dict[str, Any])
async def get_you_like(
    cursor: Optional[str] = Query(None, description="Pagination cursor (null for first page, 'next' for subsequent pages)"),
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    
    import time
    import logging

    logger = logging.getLogger(__name__)
    start_time = time.time()

    db = get_database()
    user_id = str(current_user["_id"])

    logger.info(f"🎯 YOU-LIKE request for user {user_id}")

    # OPTIMIZATION: Cursor-based cached pagination
    limit = 10
    cache_key = f"you_like_shown:{user_id}"
    shown_user_ids = []

    t1 = time.time()
    if cursor is None:
        # First request - clear cache
        await redis_client.delete(cache_key)
        logger.info(f"   🗑️ Cleared pagination cache (fresh start)")
    else:
        # Subsequent request - load shown user IDs from cache
        shown_user_ids = await redis_client.get(cache_key) or []
        logger.info(f"   📋 Loaded {len(shown_user_ids)} shown user IDs from cache")

    logger.info(f"   ⏱️  cache operations: {(time.time() - t1)*1000:.2f}ms")

    # Fetch all mutual matches user IDs from swipes collection
    t_mutual = time.time()
    swipes_collection = db.swipes

    # Find mutual matches: users where both swiped right on each other
    # Step 1: Get all users current user swiped right on
    my_swipes = await swipes_collection.find(
        {
            "user_id": user_id,
            "swipe_type": {"$in": ["right", "cosmic_boost"]}
        },
        {"matched_profile_user_id": 1, "_id": 0}
    ).to_list(length=None)

    my_swiped_user_ids = [swipe["matched_profile_user_id"] for swipe in my_swipes]

    # Step 2: Find which of those users also swiped right on current user (mutual matches)
    mutual_swipes = await swipes_collection.find(
        {
            "user_id": {"$in": my_swiped_user_ids},
            "matched_profile_user_id": user_id,
            "swipe_type": {"$in": ["right", "cosmic_boost"]}
        },
        {"user_id": 1, "_id": 0}
    ).to_list(length=None)

    mutual_match_user_ids = [swipe["user_id"] for swipe in mutual_swipes]

    logger.info(f"   ⏱️  fetch mutual matches: {(time.time() - t_mutual)*1000:.2f}ms - {len(mutual_match_user_ids)} mutual matches found")

    # Combine mutual matches and shown_user_ids, remove duplicates
    exclude_user_ids = list(set(shown_user_ids + mutual_match_user_ids))
    logger.info(f"   📋 Combined exclusion list: {len(shown_user_ids)} shown + {len(mutual_match_user_ids)} mutual = {len(exclude_user_ids)} total (after deduplication)")

    # OPTIMIZATION: Use aggregation pipeline to get you-like with exclusions in ONE query
    t2 = time.time()
    users_list, total_count = await SwipeService.get_users_i_liked(
        db,
        user_id,
        limit=limit,
        exclude_user_ids=exclude_user_ids,
        current_user_location=current_user.get("current_location", {})
    )
    logger.info(f"   ⏱️  get_users_i_liked: {(time.time() - t2)*1000:.2f}ms - {len(users_list)} users fetched")

    if not users_list:
        logger.info(f"   ✅ YOU-LIKE completed - Total time: {(time.time() - start_time)*1000:.2f}ms - No likes found")
        return {
            "total_likes": 0,
            "returned_count": 0,
            "has_more": False,
            "next_cursor": None,
            "users": [],
            "message": "You haven't liked any users yet"
        }

    # CRITICAL FIX: Update cache synchronously (blocking) to prevent showing duplicate profiles
    next_cursor = None
    if users_list:
        # Collect user_ids from current page
        current_page_user_ids = [user["user_id"] for user in users_list]

        # Add to shown_user_ids list
        all_shown_user_ids = shown_user_ids + current_page_user_ids

        # Store updated list in cache (24 hour expiry) - BLOCKING to ensure cache is updated before response
        # This ensures the next request will have the updated list of shown profiles
        t_cache_update = time.time()
        await redis_client.set(cache_key, all_shown_user_ids, expire=86400)
        logger.info(f"   ✅ redis set cache (blocking): {(time.time() - t_cache_update)*1000:.2f}ms - {len(all_shown_user_ids)} total shown IDs")

        # Generate cursor if there might be more results
        if len(users_list) >= limit:
            next_cursor = "next"

    t3 = time.time()
    response = {
        "total_likes": total_count,
        "returned_count": len(users_list),
        "has_more": next_cursor is not None,
        "next_cursor": next_cursor,
        "users": users_list,
        "message": f"{len(users_list)} users you liked"
    }
    logger.info(f"   ⏱️  build response: {(time.time() - t3)*1000:.2f}ms")

    total_time = (time.time() - start_time) * 1000
    logger.info(f"   ✅ YOU-LIKE completed - Total time: {total_time:.2f}ms")

    return response




@router.post("/general-cosmic-compatibility-compare", response_model=CompatibilityCompareResponse)
async def general_cosmic_compatibility_compare(
    request: CompatibilityCompareRequest = Body(...),
    current_user: Dict[str, Any] = Depends(get_current_active_user),
    background_tasks: BackgroundTasks = None
):
    """
    Compare cosmic compatibility between current user and another user

    This endpoint calculates the **8 Dimensions of AI Compatibility** between:
    1. **Two registered users** (provide `current_user_id` and `matched_user_id`)
    2. **A registered user and custom birth data** (provide `current_user_id` and `matched_user_birth_data`)

    **8 Dimensions of Compatibility:**
    - Energy Alignment
    - Magnetic Connection
    - Cosmic Timing
    - Passion & Intimacy
    - Mind Harmony
    - Life Rhythms
    - Heart Sync
    - Wellness & Vitality

    **Input Options:**

    **Option 1: Compare with registered user**
    ```json
    {
      "current_user_id": "507f1f77bcf86cd799439011",
      "matched_user_id": "507f1f77bcf86cd799439012"
    }
    ```

    **Option 2: Compare with custom birth data**
    ```json
    {
      "current_user_id": "507f1f77bcf86cd799439011",
      "matched_user_birth_data": {
        "name": "Jane Doe",
        "gender": "Female",
        "date_of_birth": "1995-08-20",
        "place_of_birth": "Mumbai, India",
        "place_birth_latitude": 19.0760,
        "place_birth_longitude": 72.8777,
        "birth_time": "02:30 PM"
      }
    }
    ```

    **Response includes:**
    - Current user's basic info (profile_url, name, gender, date_of_birth, birth_time, place_of_birth)
    - Matched user's basic info (same fields)
    - 8 dimensions of compatibility (each scored 0-100)
    - Average compatibility score

    **Note:** Both users must have complete birth data (date_of_birth, birth_time, place_of_birth) for compatibility calculation.

    Requires authentication.
    """
    import time
    import logging

    logger = logging.getLogger(__name__)
    start_time = time.time()

    db = get_database()
    compatibility_service = CompatibilityCompareService(db)

    # Validate that current_user_id matches the authenticated user
    t1 = time.time()
    authenticated_user_id = str(current_user["_id"])
    if request.current_user_id != authenticated_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only compare compatibility for your own account"
        )
    logger.info(f"⏱️  validate user: {(time.time() - t1)*1000:.2f}ms")

    # Prepare matched user birth data if provided
    t2 = time.time()
    matched_user_birth_data = None
    if request.matched_user_birth_data:
        matched_user_birth_data = request.matched_user_birth_data.model_dump()
    logger.info(f"⏱️  prepare birth data: {(time.time() - t2)*1000:.2f}ms")

    # Compare compatibility (with background cache storage)
    t3 = time.time()
    success, message, compatibility_data = await compatibility_service.compare_compatibility(
        current_user_id=request.current_user_id,
        matched_user_id=request.matched_user_id,
        matched_user_birth_data=matched_user_birth_data,
        background_tasks=background_tasks
    )
    logger.info(f"⏱️  compare compatibility: {(time.time() - t3)*1000:.2f}ms")

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message
        )

    # Build response
    t4 = time.time()
    response = CompatibilityCompareResponse(
        success=True,
        message=message,
        current_user=UserBasicInfo(**compatibility_data["current_user"]),
        matched_user=UserBasicInfo(**compatibility_data["matched_user"]),
        compatibility_dimensions=CompatibilityDimensions(**compatibility_data["compatibility_dimensions"]),
        average_compatibility=compatibility_data["average_compatibility"]
    )
    logger.info(f"⏱️  build response: {(time.time() - t4)*1000:.2f}ms")

    total_time = (time.time() - start_time) * 1000
    logger.info(f"✅ COMPATIBILITY-COMPARE endpoint completed - Total time: {total_time:.2f}ms")

    return response


@router.post("/save-compare-match", response_model=SaveCompareMatchResponse, status_code=status.HTTP_200_OK)
async def save_compare_general_cosmic_compatibility(
    request: SaveCompareMatchRequest = Body(...),
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Save compare match history for the current user

    This endpoint saves the compatibility comparison result to the database
    for future reference. The request body should contain the complete response
    from the `/general-cosmic-compatibility-compare` endpoint plus an `is_purchase` flag.

    **Request Body:**
    - All fields from `CompatibilityCompareResponse`
    - `is_purchase`: Boolean indicating if this comparison was purchased

    **Example Request:**
    ```json
    {
      "success": true,
      "message": "Compatibility calculated successfully",
      "current_user": {
        "profile_url": "https://example.com/profile1.jpg",
        "name": "John Doe",
        "gender": "Male",
        "date_of_birth": "1990-05-15",
        "birth_time": "10:30 AM",
        "place_of_birth": "New York, USA"
      },
      "matched_user": {
        "profile_url": "https://example.com/profile2.jpg",
        "name": "Jane Doe",
        "gender": "Female",
        "date_of_birth": "1995-08-20",
        "birth_time": "02:30 PM",
        "place_of_birth": "Mumbai, India"
      },
      "compatibility_dimensions": {
        "energy_alignment": 85,
        "magnetic_connection": 78,
        "cosmic_timing": 92,
        "passion_intimacy": 88,
        "mind_harmony": 75,
        "life_rhythms": 82,
        "heart_sync": 90,
        "wellness_vitality": 80
      },
      "average_compatibility": 83.75,
      "is_purchase": true
    }
    ```

    **Response:**
    ```json
    {
      "status_code": 200,
      "message": "Compare match saved successfully",
      "compare_id": "507f1f77bcf86cd799439011",
      "created_at": "2026-01-20T10:30:00Z"
    }
    ```

    Requires authentication.
    """
    db = get_database()
    compare_match_history_collection = db.compare_match_history

    user_id = str(current_user["_id"])

    # Create document to save
    now = datetime.utcnow()
    compare_document = {
        "user_id": user_id,
        "current_user": request.current_user.model_dump(),
        "matched_user": request.matched_user.model_dump(),
        "compatibility_dimensions": request.compatibility_dimensions.model_dump(),
        "average_compatibility": request.average_compatibility,
        "is_purchase": request.is_purchase,
        "created_at": now,
        "updated_at": now
    }

    # Insert into database
    result = await compare_match_history_collection.insert_one(compare_document)

    return SaveCompareMatchResponse(
        status_code=200,
        message="Compare match saved successfully",
        compare_id=str(result.inserted_id),
        created_at=now.isoformat() + "Z"
    )


@router.get("/compare-match-history", response_model=GetCompareMatchHistoryResponse, status_code=status.HTTP_200_OK)
async def get_compare_match_history(
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Get all compare match history for the current user

    This endpoint retrieves all saved compatibility comparisons for the authenticated user,
    sorted by creation date (most recent first).

    **Response:**
    ```json
    {
      "status_code": 200,
      "message": "Compare match history retrieved successfully",
      "total_count": 2,
      "data": [
        {
          "compare_id": "507f1f77bcf86cd799439011",
          "current_user": {
            "profile_url": "https://example.com/profile1.jpg",
            "name": "John Doe",
            "gender": "Male",
            "date_of_birth": "1990-05-15",
            "birth_time": "10:30 AM",
            "place_of_birth": "New York, USA"
          },
          "matched_user": {
            "profile_url": "https://example.com/profile2.jpg",
            "name": "Jane Doe",
            "gender": "Female",
            "date_of_birth": "1995-08-20",
            "birth_time": "02:30 PM",
            "place_of_birth": "Mumbai, India"
          },
          "compatibility_dimensions": {
            "energy_alignment": 85,
            "magnetic_connection": 78,
            "cosmic_timing": 92,
            "passion_intimacy": 88,
            "mind_harmony": 75,
            "life_rhythms": 82,
            "heart_sync": 90,
            "wellness_vitality": 80
          },
          "average_compatibility": 83.75,
          "is_purchase": true,
          "created_at": "2026-01-20T10:30:00Z"
        }
      ]
    }
    ```

    Requires authentication.
    """
    db = get_database()
    compare_match_history_collection = db.compare_match_history

    user_id = str(current_user["_id"])

    # Fetch all compare match history for the user, sorted by created_at descending
    cursor = compare_match_history_collection.find(
        {"user_id": user_id}
    ).sort("created_at", -1)

    history_list = await cursor.to_list(length=None)

    # Build response data
    data = []
    for item in history_list:
        data.append(CompareMatchHistoryItem(
            compare_id=str(item["_id"]),
            current_user=UserBasicInfo(**item["current_user"]),
            matched_user=UserBasicInfo(**item["matched_user"]),
            compatibility_dimensions=CompatibilityDimensions(**item["compatibility_dimensions"]),
            average_compatibility=item["average_compatibility"],
            is_purchase=item["is_purchase"],
            created_at=item["created_at"].isoformat() + "Z" if isinstance(item["created_at"], datetime) else item["created_at"]
        ))

    return GetCompareMatchHistoryResponse(
        status_code=200,
        message="Compare match history retrieved successfully",
        total_count=len(data),
        data=data
    )


@router.get("/daily-cosmic-insights", response_model=Dict[str, Any])
async def get_daily_cosmic_insights(
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Get daily cosmic insights with best match and recommendations

    **Features:**
    - Personalized cosmic tip of the day (generated once per day, cached in database)
    - Best today match: The #1 cosmic match for the day
    - Recommendations: 5 additional top cosmic matches
    - Day-based caching: Results cached per day, auto-refreshed daily

    **Cosmic Tip:**
    - Generated using AI based on user's birth data and interests
    - Cached in database for 24 hours (one generation per day)
    - Subsequent requests on same day return cached insight

    **Best Today Match:**
    - The single best cosmic match for today
    - If already swiped, returns is_swiped: true instead of user data
    - Refreshes daily at midnight

    **Recommendations:**
    - 5 additional top cosmic matches
    - Sorted by distance (nearby first), then by cosmic score
    - Includes complete profile data

    **Response Format:**
    ```json
    {
      "cosmic_tip": {
        "date": "2025-12-22",
        "insight": "Venus in your chart enhances connection today...",
        "is_cached": true
      },
      "best_today_match": {
        "user_id": "...",
        "name": "...",
        "cosmic_score": 92,
        ...
      },
      "is_swiped": false,
      "recommendations": [
        { "user_id": "...", "name": "...", "cosmic_score": 85, ... },
        ...
      ],
      "total_recommendations": 5
    }
    ```

    **If best match is swiped:**
    ```json
    {
      "cosmic_tip": {...},
      "best_today_match": null,
      "is_swiped": true,
      "recommendations": [...],
      "total_recommendations": 5
    }
    ```

    Requires authentication.
    """
    import time
    import logging

    logger = logging.getLogger(__name__)
    start_time = time.time()

    logger.info(f"🌟 DAILY-COSMIC-INSIGHTS request started for user {current_user['_id']}")

    db = get_database()
    users_collection = db.users
    user_id = str(current_user["_id"])

    # Get today's date for cache key
    from datetime import date
    today_str = date.today().isoformat()  # Format: "2025-12-22"

    # Cache key for daily cosmic matches (day-based)
    cache_key = f"daily_cosmic_matches:{user_id}:{today_str}"

    # 1. Get or generate daily cosmic insight
    t1 = time.time()
    insights_service = DailyCosmicInsightsService(db)
    cosmic_tip_data = await insights_service.get_or_generate_daily_insight(user_id)
    logger.info(f"   ⏱️  get_or_generate_daily_insight: {(time.time() - t1)*1000:.2f}ms")

    if not cosmic_tip_data:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate cosmic insight. Please try again later."
        )

    # Format cosmic tip response
    t2 = time.time()
    cosmic_tip = {
        "date": cosmic_tip_data["date"],
        "insight": cosmic_tip_data["insight"],
        "is_cached": cosmic_tip_data["is_cached"]
    }
    logger.info(f"   ⏱️  format cosmic tip: {(time.time() - t2)*1000:.2f}ms")

    # 2. Check if we have cached best_today_match
    t3 = time.time()
    cached_best_match = await redis_client.get(cache_key)
    logger.info(f"   ⏱️  check redis cache for best match: {(time.time() - t3)*1000:.2f}ms")

    # Variables for best match
    best_match_user_id = None
    best_today_match = None
    is_swiped = False

    if cached_best_match and isinstance(cached_best_match, dict):
        # We have cached best match - check if swiped
        t4 = time.time()
        best_match_user_id = cached_best_match.get("best_match_user_id")

        logger.info(f"   📋 Loaded best_today_match from cache for {user_id} on {today_str}")

        if best_match_user_id:
            # Check if user has swiped on this profile
            swipes_collection = db.swipes
            existing_swipe = await swipes_collection.find_one({
                "user_id": user_id,
                "matched_profile_user_id": best_match_user_id
            })

            if existing_swipe:
                is_swiped = True
                best_today_match = None
                logger.info(f"   ✅ Best match {best_match_user_id} has been swiped")
            else:
                # Not swiped - use cached data
                best_today_match = cached_best_match.get("best_match_data")
                logger.info(f"   💫 Best match {best_match_user_id} not yet swiped")

        logger.info(f"   ⏱️  process cached best match: {(time.time() - t4)*1000:.2f}ms")

    # 3. Always fetch fresh recommendations from DB (excluding swiped profiles)
    logger.info(f"   🔄 Fetching fresh recommendations for {user_id}")

    # Get user's preferred genders
    t5 = time.time()
    preferred_genders = current_user.get("preferred_meeting_gender", [])

    # If no preference set, default to all genders
    if not preferred_genders:
        preferred_genders = ["male", "female", "nonBinary"]
    else:
        # Normalize to camelCase format
        preferred_genders = [normalize_gender(g) for g in preferred_genders]
    logger.info(f"   ⏱️  get preferred genders: {(time.time() - t5)*1000:.2f}ms")

    # Get list of already swiped profile IDs (exclude_swiped=True)
    t6 = time.time()
    kundli_matches_collection = db.kundli_matches
    swiped_profile_ids = await SwipeService.get_swiped_profile_ids(db, user_id)
    logger.info(f"   ⏱️  get swiped profile IDs: {(time.time() - t6)*1000:.2f}ms")

    # Build query for cosmic matches
    t7 = time.time()
    query = {
        "user_id": user_id,
        "matched_user_gender": {"$in": preferred_genders}
    }

    # Exclude already swiped profiles
    if swiped_profile_ids:
        query["matched_user_id"] = {"$nin": swiped_profile_ids}

    # Fetch matches sorted by cosmic_score (descending)
    # Fetch 50 to allow for distance-based sorting
    matches_cursor = kundli_matches_collection.find(query).sort("cosmic_score", -1).limit(50)
    matches = await matches_cursor.to_list(length=50)
    logger.info(f"   ⏱️  fetch 50 cosmic matches from DB: {(time.time() - t7)*1000:.2f}ms")

    if not matches:
        return {
            "cosmic_tip": cosmic_tip,
            "best_today_match": None,
            "is_swiped": False,
            "recommendations": [],
            "total_recommendations": 0,
            "message": "No cosmic matches found yet."
        }

    # Get current user's location for distance calculation
    current_location = current_user.get("current_location", {})
    current_lat = None
    current_lon = None

    if isinstance(current_location, dict):
        current_lat = current_location.get("latitude")
        current_lon = current_location.get("longitude")

    # Fetch user profiles and calculate distances
    matches_with_distance = []

    for match in matches:
        try:
            matched_user_id = match["matched_user_id"]
            matched_user = await users_collection.find_one({"_id": ObjectId(matched_user_id)})

            if not matched_user or not matched_user.get("is_active"):
                continue

            # Calculate distance
            distance_km = None
            matched_location = matched_user.get("current_location", {})

            if isinstance(matched_location, dict):
                matched_lat = matched_location.get("latitude")
                matched_lon = matched_location.get("longitude")

                if all([current_lat, current_lon, matched_lat, matched_lon]):
                    try:
                        distance_km = calculate_distance(
                            float(current_lat),
                            float(current_lon),
                            float(matched_lat),
                            float(matched_lon)
                        )
                    except (ValueError, TypeError):
                        distance_km = None

            matches_with_distance.append({
                "match": match,
                "matched_user": matched_user,
                "distance_km": distance_km if distance_km is not None else float('inf')
            })

        except Exception as e:
            print(f"Error fetching user {matched_user_id}: {e}")
            continue

    # Sort by distance first (nearby users first), then by cosmic score (higher is better)
    matches_with_distance.sort(key=lambda x: (
        x["distance_km"],  # Primary: distance (lower is better)
        -x["match"].get("cosmic_score", 0)  # Secondary: score (higher is better)
    ))

    # Determine how many profiles to fetch based on cache status
    if cached_best_match and best_match_user_id:
        # We have cached best match - fetch only 5 for recommendations
        # Exclude the cached best_match_user_id from recommendations
        if best_match_user_id in [item["match"]["matched_user_id"] for item in matches_with_distance]:
            matches_with_distance = [item for item in matches_with_distance if item["match"]["matched_user_id"] != best_match_user_id]

        top_matches_for_recommendations = matches_with_distance[:5]
        need_to_cache_best_match = False
    else:
        # No cache - fetch 6 (1 for best_today_match + 5 for recommendations)
        top_6_matches = matches_with_distance[:6]

        if not top_6_matches:
            return {
                "cosmic_tip": cosmic_tip,
                "best_today_match": None,
                "is_swiped": False,
                "recommendations": [],
                "total_recommendations": 0,
                "message": "No cosmic matches found yet."
            }

        # First one is best_today_match, rest are recommendations
        top_matches_for_recommendations = top_6_matches[1:6]
        need_to_cache_best_match = True

    # Initialize AI compatibility service for cosmic score
    t8 = time.time()
    ai_service = AICompatibilityService()
    logger.info(f"   ⏱️  initialize AI service: {(time.time() - t8)*1000:.2f}ms")

    # Build complete user profiles for recommendations
    t9 = time.time()
    recommendations_list = []

    logger.info(f"   🔄 Building {len(top_matches_for_recommendations)} recommendation profiles...")

    for idx, item in enumerate(top_matches_for_recommendations):
        t_item_start = time.time()
        logger.info(f"      📝 Processing recommendation {idx+1}/{len(top_matches_for_recommendations)}...")
        try:
            match = item["match"]
            matched_user = item["matched_user"]
            distance_km = item["distance_km"] if item["distance_km"] != float('inf') else None
            matched_user_id = match["matched_user_id"]

            # Calculate common fields between current user and matched user
            common_fields = calculate_common_fields(current_user, matched_user)

            # Count how many likes this matched user has received
            how_many_like_got_matched_user = await SwipeService.count_likes_received_by_user(
                db,
                matched_user_id
            )

            # Check if photo is verified (using verified_status field)
            verified_status = matched_user.get("verified_status", "unverified")
            is_photo_verified = verified_status == "verified"  # Only "verified" status means truly verified

            # Build complete user profile (same structure as top-matches)
            user_profile = {
                "user_id": matched_user_id,
                "email": matched_user.get("email"),
                "name": matched_user.get("name"),
                "username": matched_user.get("username"),
                "profile_picture": matched_user.get("profile_picture"),
                "gender": normalize_gender(matched_user.get("gender")),
                "dob": matched_user.get("dob"),
                "age": calculate_age(matched_user.get("dob")) if matched_user.get("dob") else None,

                # Birth Details
                "place_of_birth": matched_user.get("place_of_birth"),
                "place_birth_latitude": matched_user.get("place_birth_latitude"),
                "place_birth_longitude": matched_user.get("place_birth_longitude"),
                "birth_time": matched_user.get("birth_time"),

                # Basic Info
                "height": matched_user.get("height"),
                "bio": matched_user.get("bio"),
                "language": matched_user.get("language", []),
                "religion": matched_user.get("religion"),
                "reason_for_joining": matched_user.get("reason_for_joining"),

                # Professional Information
                "work": matched_user.get("work"),
                "education": matched_user.get("education"),

                # Location
                "current_location": matched_user.get("current_location"),

                # Distance (calculated from current user's location)
                "distance_km": distance_km,

                # Preferences
                "preferred_meeting_gender": matched_user.get("preferred_meeting_gender"),
                "preferred_distance_km": matched_user.get("preferred_distance_km"),
                "distance_anywhere": matched_user.get("distance_anywhere", False),
                "relationship_goal": matched_user.get("relationship_goal", []),

                # Interests and Values
                "interests": matched_user.get("interests", []),
                "values_in_person": matched_user.get("values_in_person", []),

                # Lifestyle
                "lifestyle": matched_user.get("lifestyle"),

                # Family
                "family": matched_user.get("family"),

                # Photos
                "photos_url": matched_user.get("photos_url", []),

                # Conversation
                "preferred_opening": matched_user.get("preferred_opening"),

                # Gamification
                "boost_count": matched_user.get("boost_count", 0),
                "streak_count": matched_user.get("streak_count", 0),

                # Subscription
                "plan_details": matched_user.get("plan_details"),

                # Profile Completion
                "how_much_profile_completed": matched_user.get("how_much_profile_completed", 0),

                # Matching scores
                "cosmic_score": match.get("cosmic_score", 0),
                "general_score": match.get("general_score", 0),
                "compatibility": get_compatibility_label(match.get("cosmic_score", 0)),

                # Account status
                "verified_status": verified_status,  # New field: "unverified", "process", "verified"
                "is_verified": matched_user.get("is_verified", False),  # Deprecated: kept for backward compatibility
                "is_premium": matched_user.get("is_premium", False),
                "profile_completed": matched_user.get("profile_completed", False),

                # Common/Matching Fields (for UI highlighting)
                "common_fields": common_fields,

                # Frontend filtering fields
                "how_many_like_got_matched_user": how_many_like_got_matched_user,
                "is_photo_verified": is_photo_verified
            }

            # Add AI compatibility data (cosmic dimensions, breakdown, numerology)
            t_ai_start = time.time()
            ai_data_missing = False

            # Check if AI dimensions are already stored in the match document
            t_dim = time.time()
            if "ai_dimensions" in match and match["ai_dimensions"]:
                ai_dimensions = match["ai_dimensions"]
                compatibility_dimensions = ai_service.format_dimensions_for_response(ai_dimensions)
                logger.info(f"         ✅ AI dimensions from DB: {(time.time() - t_dim)*1000:.2f}ms")
            else:
                # Generate AI dimensions if not stored (fallback) - THIS IS SLOW (5-7 seconds)
                logger.warning(f"         ⚠️  AI dimensions NOT in DB - generating with Claude API (SLOW!)...")
                ai_dimensions = await ai_service.generate_compatibility_dimensions(
                    current_user,
                    matched_user
                )
                compatibility_dimensions = ai_service.format_dimensions_for_response(ai_dimensions)
                ai_data_missing = True
                logger.warning(f"         ⚠️  AI dimensions generated: {(time.time() - t_dim)*1000:.2f}ms")

            # Check if cosmic breakdown is already stored
            t_cosmic = time.time()
            if "cosmic_breakdown" in match and match["cosmic_breakdown"]:
                cosmic_breakdown = match["cosmic_breakdown"]
                logger.info(f"         ✅ Cosmic breakdown from DB: {(time.time() - t_cosmic)*1000:.2f}ms")
            else:
                # Generate cosmic breakdown if not stored (fallback) - THIS IS SLOW (5-7 seconds)
                logger.warning(f"         ⚠️  Cosmic breakdown NOT in DB - generating with Claude API (SLOW!)...")
                cosmic_breakdown = await ai_service.generate_cosmic_breakdown(
                    current_user,
                    matched_user
                )
                ai_data_missing = True
                logger.warning(f"         ⚠️  Cosmic breakdown generated: {(time.time() - t_cosmic)*1000:.2f}ms")

            # Check if numerology harmony is already stored
            t_num = time.time()
            if "numerology_harmony" in match and match["numerology_harmony"]:
                numerology_harmony = match["numerology_harmony"]
                logger.info(f"         ✅ Numerology harmony from DB: {(time.time() - t_num)*1000:.2f}ms")
            else:
                # Generate numerology harmony if not stored (fallback) - THIS IS SLOW (2-3 seconds)
                logger.warning(f"         ⚠️  Numerology harmony NOT in DB - generating with Claude API (SLOW!)...")
                numerology_harmony = await ai_service.generate_numerology_harmony(
                    current_user,
                    matched_user
                )
                ai_data_missing = True
                logger.warning(f"         ⚠️  Numerology harmony generated: {(time.time() - t_num)*1000:.2f}ms")

            logger.info(f"         ⏱️  total AI data processing: {(time.time() - t_ai_start)*1000:.2f}ms")

            # If any AI data was generated (not from DB), save it back to the database
            if ai_data_missing:
                t_save = time.time()
                await kundli_matches_collection.update_one(
                    {
                        "user_id": user_id,
                        "matched_user_id": matched_user_id
                    },
                    {
                        "$set": {
                            "ai_dimensions": ai_dimensions,
                            "cosmic_breakdown": cosmic_breakdown,
                            "numerology_harmony": numerology_harmony
                        }
                    }
                )
                logger.info(f"         ⏱️  save AI data to DB: {(time.time() - t_save)*1000:.2f}ms")
                logger.warning(f"         💾 Saved generated AI compatibility data to database for {user_id} -> {matched_user_id}")

            # Add AI compatibility data to profile
            user_profile["compatibility_dimensions"] = compatibility_dimensions
            user_profile["cosmic_breakdown"] = cosmic_breakdown
            user_profile["numerology_harmony"] = numerology_harmony

            recommendations_list.append(user_profile)

            logger.info(f"      ⏱️  recommendation {idx+1} completed: {(time.time() - t_item_start)*1000:.2f}ms")

        except Exception as e:
            logger.error(f"      ❌ Error building profile for user {matched_user_id}: {e}")
            continue

    logger.info(f"   ⏱️  build all recommendations: {(time.time() - t9)*1000:.2f}ms")

    # 4. Handle best_today_match based on cache status
    if need_to_cache_best_match:
        # Generate and cache the best_today_match (first time today)
        if top_6_matches:
            # Build profile for the best match (first one)
            best_match_item = top_6_matches[0]
            try:
                match = best_match_item["match"]
                matched_user = best_match_item["matched_user"]
                distance_km = best_match_item["distance_km"] if best_match_item["distance_km"] != float('inf') else None
                matched_user_id = match["matched_user_id"]

                # Calculate common fields
                common_fields = calculate_common_fields(current_user, matched_user)

                # Count likes
                how_many_like_got_matched_user = await SwipeService.count_likes_received_by_user(db, matched_user_id)

                # Check photo verification
                verified_status = matched_user.get("verified_status", "unverified")
                is_photo_verified = verified_status == "verified"  # Only "verified" status means truly verified

                # Build complete profile (same structure as recommendations)
                best_today_match = {
                    "user_id": matched_user_id,
                    "email": matched_user.get("email"),
                    "name": matched_user.get("name"),
                    "username": matched_user.get("username"),
                    "profile_picture": matched_user.get("profile_picture"),
                    "gender": normalize_gender(matched_user.get("gender")),
                    "dob": matched_user.get("dob"),
                    "age": calculate_age(matched_user.get("dob")) if matched_user.get("dob") else None,
                    "place_of_birth": matched_user.get("place_of_birth"),
                    "place_birth_latitude": matched_user.get("place_birth_latitude"),
                    "place_birth_longitude": matched_user.get("place_birth_longitude"),
                    "birth_time": matched_user.get("birth_time"),
                    "height": matched_user.get("height"),
                    "bio": matched_user.get("bio"),
                    "language": matched_user.get("language", []),
                    "religion": matched_user.get("religion"),
                    "reason_for_joining": matched_user.get("reason_for_joining"),
                    "work": matched_user.get("work"),
                    "education": matched_user.get("education"),
                    "current_location": matched_user.get("current_location"),
                    "distance_km": distance_km,
                    "preferred_meeting_gender": matched_user.get("preferred_meeting_gender"),
                    "preferred_distance_km": matched_user.get("preferred_distance_km"),
                    "distance_anywhere": matched_user.get("distance_anywhere", False),
                    "relationship_goal": matched_user.get("relationship_goal", []),
                    "interests": matched_user.get("interests", []),
                    "values_in_person": matched_user.get("values_in_person", []),
                    "lifestyle": matched_user.get("lifestyle"),
                    "family": matched_user.get("family"),
                    "photos_url": matched_user.get("photos_url", []),
                    "preferred_opening": matched_user.get("preferred_opening"),
                    "boost_count": matched_user.get("boost_count", 0),
                    "streak_count": matched_user.get("streak_count", 0),
                    "plan_details": matched_user.get("plan_details"),
                    "how_much_profile_completed": matched_user.get("how_much_profile_completed", 0),
                    "cosmic_score": match.get("cosmic_score", 0),
                    "general_score": match.get("general_score", 0),
                    "compatibility": get_compatibility_label(match.get("cosmic_score", 0)),
                    "verified_status": verified_status,  # New field: "unverified", "process", "verified"
                    "is_verified": matched_user.get("is_verified", False),  # Deprecated: kept for backward compatibility
                    "is_premium": matched_user.get("is_premium", False),
                    "profile_completed": matched_user.get("profile_completed", False),
                    "common_fields": common_fields,
                    "how_many_like_got_matched_user": how_many_like_got_matched_user,
                    "is_photo_verified": is_photo_verified
                }

                # Add AI compatibility data
                ai_data_missing = False
                if "ai_dimensions" in match and match["ai_dimensions"]:
                    ai_dimensions = match["ai_dimensions"]
                    compatibility_dimensions = ai_service.format_dimensions_for_response(ai_dimensions)
                else:
                    ai_dimensions = await ai_service.generate_compatibility_dimensions(current_user, matched_user)
                    compatibility_dimensions = ai_service.format_dimensions_for_response(ai_dimensions)
                    ai_data_missing = True

                if "cosmic_breakdown" in match and match["cosmic_breakdown"]:
                    cosmic_breakdown = match["cosmic_breakdown"]
                else:
                    cosmic_breakdown = await ai_service.generate_cosmic_breakdown(current_user, matched_user)
                    ai_data_missing = True

                if "numerology_harmony" in match and match["numerology_harmony"]:
                    numerology_harmony = match["numerology_harmony"]
                else:
                    numerology_harmony = await ai_service.generate_numerology_harmony(current_user, matched_user)
                    ai_data_missing = True

                if ai_data_missing:
                    await kundli_matches_collection.update_one(
                        {"user_id": user_id, "matched_user_id": matched_user_id},
                        {"$set": {"ai_dimensions": ai_dimensions, "cosmic_breakdown": cosmic_breakdown, "numerology_harmony": numerology_harmony}}
                    )

                best_today_match["compatibility_dimensions"] = compatibility_dimensions
                best_today_match["cosmic_breakdown"] = cosmic_breakdown
                best_today_match["numerology_harmony"] = numerology_harmony

                # Cache the best_today_match
                from datetime import datetime, timedelta
                now = datetime.now()
                end_of_day = datetime.combine(now.date() + timedelta(days=1), datetime.min.time())
                seconds_until_end_of_day = int((end_of_day - now).total_seconds())

                cache_data = {
                    "best_match_user_id": matched_user_id,
                    "best_match_data": best_today_match,
                    "generated_at": now.isoformat()
                }

                await redis_client.set(cache_key, cache_data, expire=seconds_until_end_of_day)
                print(f"💾 Cached best_today_match for {user_id} (expires in {seconds_until_end_of_day}s)")

                is_swiped = False

            except Exception as e:
                print(f"Error building best_today_match profile: {e}")
                best_today_match = None
                is_swiped = False
        else:
            best_today_match = None
            is_swiped = False

    # 5. Return response
    t_final = time.time()
    response = {
        "cosmic_tip": cosmic_tip,
        "best_today_match": best_today_match,
        "is_swiped": is_swiped,
        "recommendations": recommendations_list,
        "total_recommendations": len(recommendations_list),
        "message": f"Your cosmic insight for {cosmic_tip['date']}"
    }
    logger.info(f"   ⏱️  build final response: {(time.time() - t_final)*1000:.2f}ms")

    total_time = (time.time() - start_time) * 1000
    logger.info(f"   ✅ DAILY-COSMIC-INSIGHTS completed - Total time: {total_time:.2f}ms")

    return response


async def get_feed_status(
    db,
    user_id: str,
    matched_user_id: str
) -> str:
    """
    Determine the feed status between two users based on their swipe history.

    Returns:
        - "mutual_match": Both users liked each other (right or cosmic_boost)
        - "you_like": Current user liked the matched user
        - "likes_you": Matched user liked the current user
        - "you_dislike": Current user disliked the matched user OR matched user disliked current user
        - "none": No swipes between users
    """
    import time
    import logging

    logger = logging.getLogger(__name__)

    try:
        swipes_collection = db.swipes

        # OPTIMIZATION: Check all swipes (likes and dislikes) in ONE query using aggregation
        t1 = time.time()
        pipeline = [
            {
                "$match": {
                    "$or": [
                        {
                            "user_id": user_id,
                            "matched_profile_user_id": matched_user_id,
                            "swipe_type": {"$in": ["right", "cosmic_boost", "left"]}
                        },
                        {
                            "user_id": matched_user_id,
                            "matched_profile_user_id": user_id,
                            "swipe_type": {"$in": ["right", "cosmic_boost", "left"]}
                        }
                    ]
                }
            },
            {
                "$group": {
                    "_id": None,
                    "swipes": {
                        "$push": {
                            "user_id": "$user_id",
                            "matched_profile_user_id": "$matched_profile_user_id",
                            "swipe_type": "$swipe_type"
                        }
                    }
                }
            }
        ]

        result = await swipes_collection.aggregate(pipeline).to_list(length=1)

        if not result or not result[0].get("swipes"):
            logger.info(f"      ⏱️  get feed status: {(time.time() - t1)*1000:.2f}ms - status=none")
            return "none"

        swipes = result[0]["swipes"]

        # Check if current user liked matched user
        current_user_liked = any(
            s["user_id"] == user_id and
            s["matched_profile_user_id"] == matched_user_id and
            s["swipe_type"] in ["right", "cosmic_boost"]
            for s in swipes
        )

        # Check if matched user liked current user
        matched_user_liked = any(
            s["user_id"] == matched_user_id and
            s["matched_profile_user_id"] == user_id and
            s["swipe_type"] in ["right", "cosmic_boost"]
            for s in swipes
        )

        # Check if current user disliked matched user
        current_user_disliked = any(
            s["user_id"] == user_id and
            s["matched_profile_user_id"] == matched_user_id and
            s["swipe_type"] == "left"
            for s in swipes
        )

        # Check if matched user disliked current user
        matched_user_disliked = any(
            s["user_id"] == matched_user_id and
            s["matched_profile_user_id"] == user_id and
            s["swipe_type"] == "left"
            for s in swipes
        )

        # Determine status (priority order: dislike > mutual_match > you_like > likes_you > none)
        if current_user_disliked or matched_user_disliked:
            status = "you_dislike"
        elif current_user_liked and matched_user_liked:
            status = "mutual_match"
        elif current_user_liked:
            status = "you_like"
        elif matched_user_liked:
            status = "likes_you"
        else:
            status = "none"

        logger.info(f"      ⏱️  get feed status: {(time.time() - t1)*1000:.2f}ms - status={status}")
        return status

    except Exception as e:
        logger.error(f"Error getting feed status: {e}")
        return "none"


async def store_ai_compatibility_data_background(
    db,
    user_id: str,
    matched_user_id: str,
    current_user: Dict[str, Any],
    matched_user: Dict[str, Any]
):
    """
    Background task to generate and store AI compatibility data
    """
    import logging
    logger = logging.getLogger(__name__)

    try:
        logger.info(f"   🔄 Background task: Generating AI compatibility data for {user_id} -> {matched_user_id}")

        ai_service = AICompatibilityService()
        kundli_matches_collection = db.kundli_matches

        # Generate all AI data
        ai_dimensions = await ai_service.generate_compatibility_dimensions(
            current_user,
            matched_user
        )

        cosmic_breakdown = await ai_service.generate_cosmic_breakdown(
            current_user,
            matched_user
        )

        numerology_harmony = await ai_service.generate_numerology_harmony(
            current_user,
            matched_user
        )

        # Store in database
        await kundli_matches_collection.update_one(
            {
                "user_id": user_id,
                "matched_user_id": matched_user_id
            },
            {
                "$set": {
                    "ai_dimensions": ai_dimensions,
                    "cosmic_breakdown": cosmic_breakdown,
                    "numerology_harmony": numerology_harmony
                }
            }
        )

        logger.info(f"   ✅ Background task: Successfully stored AI compatibility data for {user_id} -> {matched_user_id}")

    except Exception as e:
        logger.error(f"   ❌ Background task error: Failed to store AI compatibility data: {e}")
        import traceback
        traceback.print_exc()


@router.get("/match/{matched_user_id}", response_model=Dict[str, Any])
async def get_specific_kundli_match(
    matched_user_id: str,
    background_tasks: BackgroundTasks,
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Get detailed kundli match information for a specific user

    Returns the exact same cosmic user response structure as top-matches endpoint,
    but only for the specified matched_user_id.

    **Path Parameters:**
    - matched_user_id: The user ID to get match details for

    **Response:**
    Returns complete user profile with:
    - Basic info (name, age, gender, photos, etc.)
    - Birth details and location
    - Cosmic and general scores
    - Compatibility dimensions (AI-generated)
    - Cosmic breakdown
    - Numerology harmony
    - Common fields (shared interests, languages, etc.)
    - Distance from current user

    Requires authentication.
    """
    import time
    import logging
    logger = logging.getLogger(__name__)

    start_time = time.time()

    db = get_database()
    users_collection = db.users
    kundli_matches_collection = db.kundli_matches

    user_id = str(current_user["_id"])

    logger.info(f"🎯 GET-SPECIFIC-MATCH request for user {user_id} -> matched_user {matched_user_id}")

    # Validate matched_user_id
    if not ObjectId.is_valid(matched_user_id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid matched_user_id format"
        )

    # Check if current user has kundli
    if not current_user.get("kundli"):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Kundli not found. Please complete your profile with birth details."
        )

    # Fetch the match from kundli_matches collection
    t1 = time.time()
    match = await kundli_matches_collection.find_one({
        "user_id": user_id,
        "matched_user_id": matched_user_id
    })
    logger.info(f"   ⏱️  fetch match from DB: {(time.time() - t1)*1000:.2f}ms")

    # Fetch matched user details (needed for both existing and new matches)
    t2 = time.time()
    matched_user = await users_collection.find_one({"_id": ObjectId(matched_user_id)})
    logger.info(f"   ⏱️  fetch matched user from DB: {(time.time() - t2)*1000:.2f}ms")

    if not matched_user or not matched_user.get("is_active"):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Matched user not found or inactive"
        )

    # Check if matched user has kundli
    if not matched_user.get("kundli"):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Matched user does not have a kundli yet"
        )

    # If match doesn't exist, generate and store it
    if not match:
        logger.info(f"   🔄 Match not found in DB - Generating new match data...")

        t_generate = time.time()
        try:
            # Import required services
            from kundli_matching import calculate_kundli_match
            from app.services.general_compatibility_service import GeneralCompatibilityService

            # Calculate cosmic score (kundli match)
            current_user_kundli = current_user.get("kundli")
            matched_user_kundli = matched_user.get("kundli")

            match_result = calculate_kundli_match(current_user_kundli, matched_user_kundli)

            if not match_result or "total" not in match_result:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="Failed to calculate kundli match"
                )

            raw_cosmic_score = match_result["total"]  # Score out of 36
            cosmic_score_percentage = round((raw_cosmic_score / 36) * 100, 2)

            # Calculate general compatibility score
            general_compatibility_result = GeneralCompatibilityService.calculate_general_compatibility(
                current_user,
                matched_user
            )
            general_score = general_compatibility_result["total_score"]

            # Create match document
            now = datetime.utcnow()
            match = {
                "user_id": user_id,
                "matched_user_id": matched_user_id,
                "cosmic_score": cosmic_score_percentage,
                "general_score": general_score,
                "matched_user_gender": matched_user.get("gender", "Unknown"),
                "created_at": now,
                "updated_at": now
            }

            # Store in database (insert both directions for bidirectional matching)
            current_user_gender = current_user.get("gender", "Unknown")

            # Calculate reverse scores for bidirectional match
            reverse_match_result = calculate_kundli_match(matched_user_kundli, current_user_kundli)
            reverse_cosmic_score = round((reverse_match_result["total"] / 36) * 100, 2) if reverse_match_result else cosmic_score_percentage

            reverse_general_compatibility_result = GeneralCompatibilityService.calculate_general_compatibility(
                matched_user,
                current_user
            )
            reverse_general_score = reverse_general_compatibility_result["total_score"]

            # Insert both documents
            import asyncio
            await asyncio.gather(
                # Current user -> Matched user
                kundli_matches_collection.insert_one(match.copy()),
                # Matched user -> Current user (reverse)
                kundli_matches_collection.insert_one({
                    "user_id": matched_user_id,
                    "matched_user_id": user_id,
                    "cosmic_score": reverse_cosmic_score,
                    "general_score": reverse_general_score,
                    "matched_user_gender": current_user_gender,
                    "created_at": now,
                    "updated_at": now
                })
            )

            logger.info(f"   ✅ Generated and stored new match data: cosmic={cosmic_score_percentage}%, general={general_score}%")
            logger.info(f"   ⏱️  generate and store match: {(time.time() - t_generate)*1000:.2f}ms")

        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"   ❌ Error generating match: {e}")
            import traceback
            traceback.print_exc()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to generate match data: {str(e)}"
            )

    # Calculate distance between users
    t3 = time.time()
    distance_km = None
    current_location = current_user.get("current_location", {})
    matched_location = matched_user.get("current_location", {})

    if isinstance(current_location, dict) and isinstance(matched_location, dict):
        current_lat = current_location.get("latitude")
        current_lon = current_location.get("longitude")
        matched_lat = matched_location.get("latitude")
        matched_lon = matched_location.get("longitude")

        if all([current_lat, current_lon, matched_lat, matched_lon]):
            try:
                distance_km = calculate_distance(
                    float(current_lat),
                    float(current_lon),
                    float(matched_lat),
                    float(matched_lon)
                )
            except (ValueError, TypeError) as e:
                logger.warning(f"   ⚠️  Error calculating distance: {e}")

    logger.info(f"   ⏱️  calculate distance: {(time.time() - t3)*1000:.2f}ms - distance: {distance_km}km")

    # Calculate common fields
    t4 = time.time()
    common_fields = calculate_common_fields(current_user, matched_user)
    logger.info(f"   ⏱️  calculate common fields: {(time.time() - t4)*1000:.2f}ms")

    # Get likes count for matched user
    t5 = time.time()
    how_many_like_got_matched_user = await SwipeService.count_likes_received_by_user(
        db,
        matched_user_id
    )
    logger.info(f"   ⏱️  count likes: {(time.time() - t5)*1000:.2f}ms - {how_many_like_got_matched_user} likes")

    # Get feed status (you_like, likes_you, mutual_match, or none)
    t5_feed = time.time()
    feed_status = await get_feed_status(db, user_id, matched_user_id)
    logger.info(f"   ⏱️  get feed status: {(time.time() - t5_feed)*1000:.2f}ms - status={feed_status}")

    # Check if photo is verified
    verified_status = matched_user.get("verified_status", "unverified")
    is_photo_verified = verified_status == "verified"  # Only "verified" status means truly verified

    # Build complete user profile (same structure as top-matches)
    t6 = time.time()
    user_profile = {
        "user_id": matched_user_id,
        "email": matched_user.get("email"),
        "name": matched_user.get("name"),
        "username": matched_user.get("username"),
        "profile_picture": matched_user.get("profile_picture"),
        "gender": normalize_gender(matched_user.get("gender")),
        "dob": matched_user.get("dob"),
        "age": calculate_age(matched_user.get("dob")) if matched_user.get("dob") else None,

        # Birth Details
        "place_of_birth": matched_user.get("place_of_birth"),
        "place_birth_latitude": matched_user.get("place_birth_latitude"),
        "place_birth_longitude": matched_user.get("place_birth_longitude"),
        "birth_time": matched_user.get("birth_time"),

        # Basic Info
        "height": matched_user.get("height"),
        "bio": matched_user.get("bio"),
        "language": matched_user.get("language", []),
        "religion": matched_user.get("religion"),
        "reason_for_joining": matched_user.get("reason_for_joining"),

        # Professional Information
        "work": matched_user.get("work"),
        "education": matched_user.get("education"),

        # Location
        "current_location": matched_user.get("current_location"),

        # Distance (calculated from current user's location)
        "distance_km": distance_km,

        # Preferences
        "preferred_meeting_gender": matched_user.get("preferred_meeting_gender"),
        "preferred_distance_km": matched_user.get("preferred_distance_km"),
        "distance_anywhere": matched_user.get("distance_anywhere", False),
        "relationship_goal": matched_user.get("relationship_goal", []),

        # Interests and Values
        "interests": matched_user.get("interests", []),
        "values_in_person": matched_user.get("values_in_person", []),

        # Lifestyle
        "lifestyle": matched_user.get("lifestyle"),

        # Family
        "family": matched_user.get("family"),

        # Photos
        "photos_url": matched_user.get("photos_url", []),

        # Conversation
        "preferred_opening": matched_user.get("preferred_opening"),

        # Gamification
        "boost_count": matched_user.get("boost_count", 0),
        "streak_count": matched_user.get("streak_count", 0),

        # Subscription
        "plan_details": matched_user.get("plan_details"),

        # Profile Completion
        "how_much_profile_completed": matched_user.get("how_much_profile_completed", 0),

        # Matching scores
        "cosmic_score": match.get("cosmic_score", 0),
        "general_score": match.get("general_score", 0),
        "compatibility": get_compatibility_label(match.get("cosmic_score", 0)),

        # Account status
        "verified_status": verified_status,  # New field: "unverified", "process", "verified"
        "is_verified": matched_user.get("is_verified", False),  # Deprecated: kept for backward compatibility
        "is_premium": matched_user.get("is_premium", False),
        "profile_completed": matched_user.get("profile_completed", False),

        # Common/Matching Fields (for UI highlighting)
        "common_fields": common_fields,

        # New fields for frontend filtering
        "how_many_like_got_matched_user": how_many_like_got_matched_user,
        "is_photo_verified": is_photo_verified,

        # Feed status (relationship between current user and matched user)
        "feed_status": feed_status
    }

    # Generate/fetch AI compatibility data (cosmic dimensions, breakdown, numerology)
    t7 = time.time()
    ai_service = AICompatibilityService()

    compatibility_dimensions = None
    cosmic_breakdown = None
    numerology_harmony = None
    ai_data_missing = False

    # Check if AI dimensions are already stored in the match document
    if "ai_dimensions" in match and match["ai_dimensions"]:
        # Use stored AI dimensions
        ai_dimensions = match["ai_dimensions"]
        compatibility_dimensions = ai_service.format_dimensions_for_response(ai_dimensions)
    else:
        # Generate AI dimensions if not stored (fallback)
        ai_dimensions = await ai_service.generate_compatibility_dimensions(
            current_user,
            matched_user
        )
        compatibility_dimensions = ai_service.format_dimensions_for_response(ai_dimensions)
        ai_data_missing = True

    # Check if cosmic breakdown is already stored
    if "cosmic_breakdown" in match and match["cosmic_breakdown"]:
        cosmic_breakdown = match["cosmic_breakdown"]
    else:
        # Generate cosmic breakdown if not stored (fallback)
        cosmic_breakdown = await ai_service.generate_cosmic_breakdown(
            current_user,
            matched_user
        )
        ai_data_missing = True

    # Check if numerology harmony is already stored
    if "numerology_harmony" in match and match["numerology_harmony"]:
        numerology_harmony = match["numerology_harmony"]
    else:
        # Generate numerology harmony if not stored (fallback)
        numerology_harmony = await ai_service.generate_numerology_harmony(
            current_user,
            matched_user
        )
        ai_data_missing = True

    # If any AI data was generated (not from DB), schedule background task to save it
    if ai_data_missing:
        logger.info(f"   📋 Scheduling background task to save AI compatibility data")
        background_tasks.add_task(
            store_ai_compatibility_data_background,
            db,
            user_id,
            matched_user_id,
            current_user,
            matched_user
        )

    logger.info(f"   ⏱️  generate/fetch AI data: {(time.time() - t7)*1000:.2f}ms")

    # Add AI compatibility data to user profile
    user_profile["compatibility_dimensions"] = compatibility_dimensions
    user_profile["cosmic_breakdown"] = cosmic_breakdown
    user_profile["numerology_harmony"] = numerology_harmony

    logger.info(f"   ⏱️  build user profile: {(time.time() - t6)*1000:.2f}ms")

    total_time = (time.time() - start_time) * 1000
    logger.info(f"   ✅ GET-SPECIFIC-MATCH completed - Total time: {total_time:.2f}ms")

    return {
        "match": user_profile,
        "message": f"Match details retrieved successfully for user {matched_user_id}"
    }
