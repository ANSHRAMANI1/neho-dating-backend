from fastapi import APIRouter, Depends
from typing import Dict, Any
from app.api.dependencies import get_current_active_user


router = APIRouter()


# Predefined values list based on the screenshot
PREDEFINED_VALUES = [
    "Ambition",
    "Confidence",
    "Playfulness",
    "Empathy",
    "Generosity",
    "Kindness",
    "Openness",
    "Optimism",
    "Sassiness",
    "Leadership",
    "Curiosity",
    "Gratitude",
    "Humility",
    "Loyalty",
    "Sarcasm",
    "Humour"
]


@router.get("/list", response_model=Dict[str, Any])
async def get_values_list(
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Get list of predefined values
    
    Returns a list of all available values that users can select for their profile.
    These values represent qualities that users value in a person and help match
    users with compatible personalities.
    
    Users should choose 3 values that would make a connection stronger.
    
    **Response includes:**
    - values: List of all available value tags
    - total: Total count of available values
    - max_selection: Maximum number of values a user should select (3)
    
    Requires authentication.
    """
    return {
        "values": PREDEFINED_VALUES,
        "total": len(PREDEFINED_VALUES),
        "max_selection": 3
    }

