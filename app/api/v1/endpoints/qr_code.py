from fastapi import APIRouter, HTTPException, status, Depends
from typing import Dict, Any
from app.core.database import get_database
from app.api.dependencies import get_current_active_user
from app.services.qr_code_service import QRCodeService


router = APIRouter()


@router.post("/generate-new-qr-code", status_code=status.HTTP_200_OK)
async def generate_new_user_qr_code(
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Generate a new user profile QR code

    Generates a new QR code for the user's profile with fixed branding:
    - Color: #EB4CFF (Purple/Pink)
    - Logo: Neho Dating logo with rounded corners
    - Scan URL: https://www.nehodating.com/profile/{user_id}

    This will replace the existing user QR code if one exists.

    **Process:**
    1. Generates QR code with Neho branding
    2. Uploads to S3
    3. Updates user's user_qr_code_url field
    4. Saves QR code metadata to database

    **Output:**
    - QR code URL and details

    Requires authentication.
    """
    db = get_database()
    qr_service = QRCodeService(db)

    user_id = str(current_user["_id"])

    # Generate new user profile QR code
    success, message, qr_code_url = await qr_service.generate_user_profile_qr(
        user_id=user_id
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=message
        )

    return {
        "status_code": 200,
        "message": "User profile QR code generated successfully",
        "qr_code_url": qr_code_url,
        "scan_url": f"https://www.nehodating.com/profile/{user_id}"
    }


@router.get("/get-my-qr-code", status_code=status.HTTP_200_OK)
async def get_my_user_qr_code(
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Get current user's profile QR code

    Fetches the user's profile QR code URL from the database in real-time.
    This is the QR code that was auto-generated when they completed their profile,
    or the most recent one generated via generate-new-qr-code endpoint.

    **Output:**
    - QR code URL if exists, or message if not generated yet

    Requires authentication.
    """
    from bson import ObjectId

    db = get_database()
    user_id = str(current_user["_id"])

    # Fetch fresh user data from database
    user = await db.users.find_one({"_id": ObjectId(user_id)})

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )

    user_id = str(current_user["_id"])
    qr_code_url = user.get("user_qr_code_url")

    if not qr_code_url:
        return {
            "status_code": 404,
            "message": "User profile QR code not found. Please generate a new QR code.",
            "qr_code_url": None,
            "scan_url": None
        }

    return {
        "status_code": 200,
        "message": "User profile QR code retrieved successfully",
        "qr_code_url": qr_code_url,
        "scan_url": f"https://www.nehodating.com/profile/{user_id}"
    }

