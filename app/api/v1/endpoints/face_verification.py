"""
Face Verification Endpoints
"""

from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form, BackgroundTasks
from fastapi.responses import StreamingResponse
from typing import Dict, Any, Optional, AsyncGenerator
from bson import ObjectId
from PIL import Image
from datetime import datetime
import io
import asyncio
import json

from app.api.dependencies import get_current_active_user
from app.core.database import get_database
from app.services.face_verification_service import FaceVerificationService
from app.services.face_verification_background import process_face_verification_background
from app.services.file_upload_service import FileUploadService
from app.schemas.face_verification import (
    FaceVerificationRequest,
    FaceVerificationResponse,
    VerificationResult
)


router = APIRouter()


async def stream_face_verification(
    db,
    user_id: str,
    user_photos: list,
    image_bytes: bytes,
    user_email: str,
    user_name: Optional[str] = None
) -> AsyncGenerator[str, None]:
    """
    Stream face verification progress events

    Yields Server-Sent Events (SSE) with progress updates
    """
    try:
        # Event 1: Upload image to verification
        yield f"event: progress\ndata: {json.dumps({'step': 1, 'progress': 0, 'message': 'Upload image to verification', 'status': 'uploading'})}\n\n"
        await asyncio.sleep(0.5)

        # Update status to "processing"
        await db.users.update_one(
            {"_id": ObjectId(user_id)},
            {
                "$set": {
                    "face_verification_status": "processing",
                    "face_verification_started_at": datetime.utcnow()
                }
            }
        )

        # Event 2: Start verification
        yield f"event: progress\ndata: {json.dumps({'step': 2, 'progress': 20, 'message': 'Start verification', 'status': 'processing'})}\n\n"
        await asyncio.sleep(0.5)

        # Convert bytes to PIL Image
        try:
            current_image = Image.open(io.BytesIO(image_bytes))
            current_image.verify()
            current_image = Image.open(io.BytesIO(image_bytes))  # Reopen after verify
        except Exception as e:
            yield f"event: error\ndata: {json.dumps({'error': 'Invalid image file', 'details': str(e)})}\n\n"
            return

        # Event 3: 20% complete verification
        yield f"event: progress\ndata: {json.dumps({'step': 3, 'progress': 40, 'message': '40% complete verification', 'status': 'processing'})}\n\n"

        # Initialize face verification service
        verification_service = FaceVerificationService()

        # Event 4: 40% complete verification
        yield f"event: progress\ndata: {json.dumps({'step': 4, 'progress': 60, 'message': '60% complete verification', 'status': 'processing'})}\n\n"

        # Verify face with ALL user photos
        success, message, verification_result = await verification_service.verify_face_with_all_photos(
            user_photos=user_photos,
            current_face_image=current_image
        )

        # Event 5: 60% complete verification
        yield f"event: progress\ndata: {json.dumps({'step': 5, 'progress': 80, 'message': '80% complete verification', 'status': 'processing'})}\n\n"
        await asyncio.sleep(0.3)

        if not success:
            # Update status to failed
            await db.users.update_one(
                {"_id": ObjectId(user_id)},
                {"$set": {"face_verification_status": "failed"}}
            )
            yield f"event: error\ndata: {json.dumps({'error': 'Verification failed', 'message': message})}\n\n"
            return

        # Process verification result
        confidence_score = verification_result.get("confidence_score", 0)
        is_same_person = verification_result.get("is_same_person", False)

        # Event 6: 80% complete verification
        yield f"event: progress\ndata: {json.dumps({'step': 6, 'progress': 90, 'message': 'Processing results', 'status': 'finalizing'})}\n\n"
        await asyncio.sleep(0.3)

        # Update user's verification status based on confidence score
        if is_same_person and confidence_score > 80:
            # Set to "process" for admin review
            now = datetime.utcnow()
            await db.users.update_one(
                {"_id": ObjectId(user_id)},
                {
                    "$set": {
                        "verified_status": "process",
                        "is_verified": False,
                        "face_verification_status": "completed",
                        "face_verification_completed_at": now,
                        "face_verification_score": confidence_score,
                        "face_verification_result": verification_result
                    }
                }
            )

            # Store verification data in verification collection
            verification_collection = db.verification

            # Upload the verification image to S3
            uploaded_image_url = None
            try:
                # Initialize file upload service
                file_upload_service = FileUploadService()

                # Upload image to S3 using boto3 directly
                import uuid
                unique_filename = f"verification_{uuid.uuid4()}.jpg"
                object_key = f"{file_upload_service.upload_folder}/user_{user_id}/face_verification/{unique_filename}"

                file_upload_service.s3_client.put_object(
                    Bucket=file_upload_service.bucket_name,
                    Key=object_key,
                    Body=image_bytes,
                    ContentType="image/jpeg",
                    Metadata={
                        'upload-timestamp': now.isoformat(),
                        'user-id': user_id,
                        'file-type': 'face-verification'
                    }
                )

                # Construct public URL
                uploaded_image_url = f"https://{file_upload_service.bucket_name}.s3.{file_upload_service.region}.amazonaws.com/{object_key}"
                print(f"✅ Verification image uploaded to S3: {uploaded_image_url}")

            except Exception as upload_error:
                print(f"⚠️ Failed to upload verification image to S3: {str(upload_error)}")
                # Continue without image URL if upload fails

            # Create verification document
            verification_document = {
                "user_id": user_id,
                "user_email": user_email,
                "user_name": user_name,
                "uploaded_image": uploaded_image_url,  # Public URL of uploaded image
                "confidence_score": confidence_score,
                "is_same_person": is_same_person,
                "confidence_level": verification_result.get("confidence", ""),
                "reason": verification_result.get("reason", ""),
                "matched_photo_url": verification_result.get("matched_photo_url", ""),
                "compared_photos": user_photos,  # List of all photos compared against
                "verification_result": verification_result,  # Complete verification result
                "verified_status": "process",  # Status set to process for admin review
                "created_at": now,
                "updated_at": now
            }

            # Insert verification record
            await verification_collection.insert_one(verification_document)
            print(f"✅ Verification data saved to verification collection for user {user_id}")

            # Event 7: Verification complete (success)
            yield f"event: complete\ndata: {json.dumps({'step': 7, 'progress': 100, 'message': 'Verification complete', 'status': 'success', 'result': {'is_same_person': is_same_person, 'confidence_score': confidence_score, 'verified_status': 'process', 'reason': verification_result.get('reason', ''), 'matched_photo_url': verification_result.get('matched_photo_url')}})}\n\n"
        else:
            # Verification failed or low confidence
            await db.users.update_one(
                {"_id": ObjectId(user_id)},
                {
                    "$set": {
                        "face_verification_status": "failed",
                        "face_verification_score": confidence_score,
                        "face_verification_result": verification_result
                    }
                }
            )

            # Event 7: Verification complete (failed)
            yield f"event: complete\ndata: {json.dumps({'step': 7, 'progress': 100, 'message': 'Verification complete', 'status': 'failed', 'result': {'is_same_person': is_same_person, 'confidence_score': confidence_score, 'reason': verification_result.get('reason', 'Face does not match profile photos or confidence too low')}})}\n\n"

    except Exception as e:
        print(f"[FACE VERIFICATION STREAM] Error: {str(e)}")
        import traceback
        traceback.print_exc()
        yield f"event: error\ndata: {json.dumps({'error': 'Internal server error', 'details': str(e)})}\n\n"


@router.post("/verify")
async def verify_face(
    face_image: UploadFile = File(..., description="Current face image to verify"),
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Verify face with STREAMING RESPONSE (Server-Sent Events)

    This endpoint processes face verification and streams progress updates in real-time.

    **How it works:**
    1. Upload image to verification (0%)
    2. Start verification (20%)
    3. 40% complete verification
    4. 60% complete verification
    5. 80% complete verification
    6. Processing results (90%)
    7. Verification complete (100%)

    **Request:**
    - Upload a face image file (JPEG, PNG, etc.)
    - Use `multipart/form-data` content type

    **Response:**
    - Streaming response with Server-Sent Events (SSE)
    - Content-Type: text/event-stream
    - Each event contains progress information

    **Event Types:**
    - `progress`: Progress update with step, progress percentage, and message
    - `complete`: Verification completed (success or failed)
    - `error`: Error occurred during verification

    **Event Data Format:**
    ```json
    {
      "step": 1-7,
      "progress": 0-100,
      "message": "Status message",
      "status": "uploading|processing|finalizing|success|failed"
    }
    ```

    **Verification Threshold:**
    - User's verified_status is set to "process" ONLY if confidence_score > 80%
    - Admin will review and change status to "verified" or back to "unverified"

    **Use Cases:**
    - Profile verification with real-time progress
    - Identity confirmation
    - Anti-fraud measures
    - Account security

    Requires authentication.
    """
    db = get_database()
    users_collection = db.users

    # Validate file type
    if not face_image.content_type.startswith('image/'):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file must be an image"
        )

    # Get user info
    user_id = str(current_user["_id"])
    user = await users_collection.find_one({"_id": ObjectId(user_id)})

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )

    # Get user email and name
    user_email = user.get("email")
    user_name = user.get("name") or user.get("full_name")

    # Check if user has photos
    user_photos = user.get("photos_url", [])
    if not user_photos or len(user_photos) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You don't have any uploaded photos. Please upload photos first before verifying your face."
        )

    # Read and validate uploaded image
    try:
        image_bytes = await face_image.read()
        # Validate it's a valid image
        test_image = Image.open(io.BytesIO(image_bytes))
        test_image.verify()  # Verify it's a valid image
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid image file: {str(e)}"
        )

    # Check if there's already a verification in progress
    current_status = user.get("face_verification_status")
    if current_status == "processing":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Face verification is already in progress. Please wait for the current verification to complete."
        )

    print(f"[FACE VERIFICATION] Starting streaming verification for user {user_id} with {len(user_photos)} photos...")

    # Return streaming response
    return StreamingResponse(
        stream_face_verification(db, user_id, user_photos, image_bytes, user_email, user_name),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"  # Disable buffering in nginx
        }
    )


@router.get("/status", response_model=Dict[str, Any])
async def get_verification_status(
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Get the current user's face verification status

    Returns:
    - `verified_status`: Verification status ("unverified", "process", "verified")
    - `face_verification_status`: Background processing status ("idle", "processing", "completed", "failed")
    - `is_verified`: (Deprecated) Whether the user's face has been verified
    - `has_profile_picture`: Whether the user has a profile picture
    - `profile_picture_url`: URL of the profile picture (if exists)
    - `face_verification_score`: Confidence score from last verification (if available)
    - `face_verification_completed_at`: When verification was completed (if available)

    **Face Verification Status Values:**
    - `idle`: No verification in progress
    - `processing`: Verification is currently being processed in background
    - `completed`: Verification completed successfully
    - `failed`: Verification failed

    **Verified Status Values:**
    - `unverified`: Not verified yet
    - `process`: Verification submitted, pending admin review
    - `verified`: Verified by admin

    Requires authentication.
    """
    db = get_database()
    users_collection = db.users

    user_id = str(current_user["_id"])
    user = await users_collection.find_one(
        {"_id": ObjectId(user_id)},
        {
            "is_verified": 1,
            "verified_status": 1,
            "profile_picture": 1,
            "face_verification_status": 1,
            "face_verification_score": 1,
            "face_verification_completed_at": 1,
            "face_verification_started_at": 1
        }
    )

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )

    return {
        "status_code": 200,
        "verified_status": user.get("verified_status", "unverified"),
        "face_verification_status": user.get("face_verification_status", "idle"),
        "is_verified": user.get("is_verified", False),  # Deprecated field
        "has_profile_picture": bool(user.get("profile_picture")),
        "profile_picture_url": user.get("profile_picture") if user.get("profile_picture") else None,
        "face_verification_score": user.get("face_verification_score"),
        "face_verification_completed_at": user.get("face_verification_completed_at"),
        "face_verification_started_at": user.get("face_verification_started_at")
    }

