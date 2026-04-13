from fastapi import APIRouter, Depends
from typing import Dict, Any, List
from app.api.dependencies import get_current_active_user


router = APIRouter()


# Predefined interests list based on the screenshot
PREDEFINED_INTERESTS = [
    "Harry Potter",
    "90s Kid",
    "SoundCloud",
    "Spa",
    "Self Care",
    "Dogs",
    "Wine",
    "Gin Tonic",
    "Backing",
    "Camping",
    "Museums & Galleries",
    "House Parties",
    "Watching Movie",
    "Foodie",
    "Vegetarian",
    "Long Drives",
    "Social Media",
    "Dancing",
    "Hip Hop",
    "Photography",
    "Explore New City",
    "Social Development"
]


@router.get("/list", response_model=Dict[str, Any])
async def get_interests_list(
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Get list of predefined interests
    
    Returns a list of all available interests that users can select for their profile.
    These interests help match users with similar hobbies and preferences.
    
    **Response includes:**
    - interests: List of all available interest tags
    - total: Total count of available interests
    
    Requires authentication.
    """
    return {
        "interests": PREDEFINED_INTERESTS,
        "total": len(PREDEFINED_INTERESTS)
    }




