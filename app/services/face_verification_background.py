"""
Background task service for face verification
Handles asynchronous face verification processing with email notifications
"""
from typing import Dict, Any, Optional
from motor.motor_asyncio import AsyncIOMotorDatabase
from bson import ObjectId
from datetime import datetime
from PIL import Image
import io

from app.services.face_verification_service import FaceVerificationService
from app.services.email_service import EmailService


async def process_face_verification_background(
    db: AsyncIOMotorDatabase,
    user_id: str,
    image_bytes: bytes,
    user_email: str,
    user_name: Optional[str] = None
):
    """
    Background task to process face verification asynchronously
    
    This task:
    1. Fetches user's photos from database
    2. Processes the uploaded face image
    3. Compares with all user photos using Gemini Vision API (in parallel)
    4. Updates user's verification status in database
    5. Sends email notification with the result
    
    Args:
        db: Database instance
        user_id: User's ID
        image_bytes: Uploaded face image bytes
        user_email: User's email for notification
        user_name: User's name for personalized email
    """
    try:
        print(f"[FACE VERIFICATION BACKGROUND] Starting verification for user {user_id}")
        start_time = datetime.utcnow()
        
        users_collection = db.users
        
        # Update status to "processing"
        await users_collection.update_one(
            {"_id": ObjectId(user_id)},
            {
                "$set": {
                    "face_verification_status": "processing",
                    "face_verification_started_at": datetime.utcnow()
                }
            }
        )
        
        # Get user's photos
        user = await users_collection.find_one({"_id": ObjectId(user_id)})
        if not user:
            print(f"[FACE VERIFICATION BACKGROUND] User {user_id} not found")
            await _send_verification_failed_email(user_email, user_name, "User not found")
            return
        
        user_photos = user.get("photos_url", [])
        if not user_photos or len(user_photos) == 0:
            print(f"[FACE VERIFICATION BACKGROUND] User {user_id} has no photos")
            await _send_verification_failed_email(user_email, user_name, "No photos found in your profile")
            await users_collection.update_one(
                {"_id": ObjectId(user_id)},
                {"$set": {"face_verification_status": "failed"}}
            )
            return
        
        # Convert bytes to PIL Image
        try:
            current_image = Image.open(io.BytesIO(image_bytes))
            current_image.verify()
            current_image = Image.open(io.BytesIO(image_bytes))  # Reopen after verify
        except Exception as e:
            print(f"[FACE VERIFICATION BACKGROUND] Invalid image for user {user_id}: {e}")
            await _send_verification_failed_email(user_email, user_name, "Invalid image file")
            await users_collection.update_one(
                {"_id": ObjectId(user_id)},
                {"$set": {"face_verification_status": "failed"}}
            )
            return
        
        # Initialize face verification service
        verification_service = FaceVerificationService()
        
        # Verify face with ALL user photos (PARALLEL PROCESSING)
        print(f"[FACE VERIFICATION BACKGROUND] Comparing with {len(user_photos)} photos for user {user_id}...")
        success, message, verification_result = await verification_service.verify_face_with_all_photos(
            user_photos=user_photos,
            current_face_image=current_image
        )
        
        if not success:
            print(f"[FACE VERIFICATION BACKGROUND] Verification failed for user {user_id}: {message}")
            await _send_verification_failed_email(user_email, user_name, message)
            await users_collection.update_one(
                {"_id": ObjectId(user_id)},
                {"$set": {"face_verification_status": "failed"}}
            )
            return
        
        # Process verification result
        confidence_score = verification_result.get("confidence_score", 0)
        is_same_person = verification_result.get("is_same_person", False)
        
        print(f"[FACE VERIFICATION BACKGROUND] Result for user {user_id} - Same person: {is_same_person}, Score: {confidence_score}%")
        
        # Update user's verification status based on confidence score
        if is_same_person and confidence_score > 80:
            # Set to "process" for admin review
            await users_collection.update_one(
                {"_id": ObjectId(user_id)},
                {
                    "$set": {
                        "verified_status": "process",
                        "is_verified": False,
                        "face_verification_status": "completed",
                        "face_verification_completed_at": datetime.utcnow(),
                        "face_verification_score": confidence_score,
                        "face_verification_result": verification_result
                    }
                }
            )
            
            # Send success email
            await _send_verification_success_email(user_email, user_name, confidence_score)
            
            print(f"[FACE VERIFICATION BACKGROUND] ✅ User {user_id} verification in process. Score: {confidence_score}%")
        else:
            # Verification failed
            await users_collection.update_one(
                {"_id": ObjectId(user_id)},
                {
                    "$set": {
                        "face_verification_status": "failed",
                        "face_verification_completed_at": datetime.utcnow(),
                        "face_verification_score": confidence_score,
                        "face_verification_result": verification_result
                    }
                }
            )
            
            # Send failure email
            reason = "Confidence score too low" if is_same_person else "Face does not match profile photos"
            await _send_verification_failed_email(user_email, user_name, reason)
            
            print(f"[FACE VERIFICATION BACKGROUND] ❌ User {user_id} verification failed. Score: {confidence_score}%")
        
        end_time = datetime.utcnow()
        duration = (end_time - start_time).total_seconds()
        print(f"[FACE VERIFICATION BACKGROUND] ✅ Completed verification for user {user_id} in {duration:.2f}s")
        
    except Exception as e:
        print(f"[FACE VERIFICATION BACKGROUND] ❌ Error processing verification for user {user_id}: {str(e)}")
        import traceback
        traceback.print_exc()
        
        # Update status to failed
        try:
            await db.users.update_one(
                {"_id": ObjectId(user_id)},
                {"$set": {"face_verification_status": "failed"}}
            )
            await _send_verification_failed_email(user_email, user_name, "Internal server error")
        except:
            pass


async def _send_verification_success_email(email: str, name: Optional[str], confidence_score: float):
    """Send email notification for successful verification"""
    email_service = EmailService()

    subject = "Face Verification In Progress - Neho Dating App"

    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <style>
            body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
            .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
            .header {{ background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 30px; text-align: center; border-radius: 10px 10px 0 0; }}
            .content {{ background: #f9f9f9; padding: 30px; border-radius: 0 0 10px 10px; }}
            .score {{ font-size: 24px; font-weight: bold; color: #667eea; text-align: center; margin: 20px 0; }}
            .button {{ display: inline-block; padding: 12px 30px; background: #667eea; color: white; text-decoration: none; border-radius: 5px; margin: 20px 0; }}
            .footer {{ text-align: center; margin-top: 30px; color: #666; font-size: 12px; }}
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>✅ Face Verification Submitted!</h1>
            </div>
            <div class="content">
                <p>Hi {name or 'there'},</p>

                <p>Great news! Your face verification has been successfully processed.</p>

                <div class="score">
                    Confidence Score: {confidence_score:.1f}%
                </div>

                <p><strong>What's Next?</strong></p>
                <ul>
                    <li>Your verification is now <strong>in process</strong></li>
                    <li>Our admin team will review your submission</li>
                    <li>You'll receive another email once approved</li>
                    <li>This usually takes 24-48 hours</li>
                </ul>

                <p>Thank you for helping us keep Neho Dating App safe and authentic!</p>

                <p>Best regards,<br>Neho Dating App Team</p>
            </div>
            <div class="footer">
                <p>© 2025 Neho Dating App. All rights reserved.</p>
            </div>
        </div>
    </body>
    </html>
    """

    text_content = f"""
Hi {name or 'there'},

Great news! Your face verification has been successfully processed.

Confidence Score: {confidence_score:.1f}%

What's Next?
- Your verification is now in process
- Our admin team will review your submission
- You'll receive another email once approved
- This usually takes 24-48 hours

Thank you for helping us keep Neho Dating App safe and authentic!

Best regards,
Neho Dating App Team
    """

    await email_service._send_email_ses(email, subject, html_content, text_content)


async def _send_verification_failed_email(email: str, name: Optional[str], reason: str):
    """Send email notification for failed verification"""
    email_service = EmailService()

    subject = "Face Verification Failed - Neho Dating App"

    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <style>
            body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
            .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
            .header {{ background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%); color: white; padding: 30px; text-align: center; border-radius: 10px 10px 0 0; }}
            .content {{ background: #f9f9f9; padding: 30px; border-radius: 0 0 10px 10px; }}
            .reason {{ background: #fff3cd; border-left: 4px solid #ffc107; padding: 15px; margin: 20px 0; }}
            .button {{ display: inline-block; padding: 12px 30px; background: #f5576c; color: white; text-decoration: none; border-radius: 5px; margin: 20px 0; }}
            .footer {{ text-align: center; margin-top: 30px; color: #666; font-size: 12px; }}
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>❌ Face Verification Failed</h1>
            </div>
            <div class="content">
                <p>Hi {name or 'there'},</p>

                <p>We were unable to verify your face photo.</p>

                <div class="reason">
                    <strong>Reason:</strong> {reason}
                </div>

                <p><strong>What You Can Do:</strong></p>
                <ul>
                    <li>Make sure your face is clearly visible in the photo</li>
                    <li>Use good lighting</li>
                    <li>Ensure the photo matches your profile pictures</li>
                    <li>Try again with a different photo</li>
                </ul>

                <p>You can submit a new verification photo anytime from your profile settings.</p>

                <p>If you believe this is an error, please contact our support team.</p>

                <p>Best regards,<br>Neho Dating App Team</p>
            </div>
            <div class="footer">
                <p>© 2025 Neho Dating App. All rights reserved.</p>
            </div>
        </div>
    </body>
    </html>
    """

    text_content = f"""
Hi {name or 'there'},

We were unable to verify your face photo.

Reason: {reason}

What You Can Do:
- Make sure your face is clearly visible in the photo
- Use good lighting
- Ensure the photo matches your profile pictures
- Try again with a different photo

You can submit a new verification photo anytime from your profile settings.

If you believe this is an error, please contact our support team.

Best regards,
Neho Dating App Team
    """

    await email_service._send_email_ses(email, subject, html_content, text_content)


