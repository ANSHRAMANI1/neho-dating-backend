"""
Face Verification Schemas
"""

from pydantic import BaseModel, Field
from typing import Optional


class FaceVerificationRequest(BaseModel):
    """Request model for face verification"""
    
    current_face_image: str = Field(
        ...,
        description="Either a URL or base64 encoded image of the current face to verify"
    )
    is_url: bool = Field(
        default=False,
        description="True if current_face_image is a URL, False if it's base64 encoded"
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "current_face_image": "https://example.com/current-face.jpg",
                "is_url": True
            }
        }


class VerificationResult(BaseModel):
    """Verification result from Gemini"""

    is_same_person: bool = Field(..., description="Whether the faces are of the same person")
    confidence: str = Field(..., description="Confidence level: high, medium, or low")
    confidence_score: float = Field(..., description="Numerical confidence score (0-100)", ge=0, le=100)
    reason: str = Field(..., description="Explanation of the verification decision")
    matched_photo_url: Optional[str] = Field(None, description="URL of the photo that matched (if any)")


class FaceVerificationResponse(BaseModel):
    """Response model for face verification"""
    
    status_code: int = Field(default=200, description="HTTP status code")
    success: bool = Field(..., description="Whether the verification was successful")
    message: str = Field(..., description="Response message")
    verification_result: Optional[VerificationResult] = Field(
        None,
        description="Verification result details"
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "status_code": 200,
                "success": True,
                "message": "Face verification completed successfully. User verified.",
                "verification_result": {
                    "is_same_person": True,
                    "confidence": "high",
                    "confidence_score": 92.5,
                    "reason": "The facial features, skin tone, and distinctive characteristics match closely between both images.",
                    "matched_photo_url": "https://bucket.s3.amazonaws.com/uploads/user_123/photos/photo1.jpg"
                }
            }
        }

