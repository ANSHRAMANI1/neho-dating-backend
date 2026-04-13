"""
Face Verification Service
Uses Google Gemini Vision API to verify if two face images are of the same person
"""

import base64
import re
import httpx
import json
import asyncio
from typing import Tuple, Optional, List
from PIL import Image
import io
from google import genai
from google.genai import types
from app.core.config import settings


class FaceVerificationService:
    """Service for face verification using Google Gemini Vision API"""

    def __init__(self):
        """Initialize Gemini API configuration"""
        self.client = genai.Client(api_key=settings.GEMINI_API_KEY)
        self.model_name = "gemini-3-pro-preview"

    async def _download_image_from_url(self, image_url: str) -> Optional[Image.Image]:
        """
        Download image from URL and return PIL Image

        Args:
            image_url: URL of the image

        Returns:
            PIL Image object or None if failed
        """
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.get(image_url)
                response.raise_for_status()

                # Convert to PIL Image
                image = Image.open(io.BytesIO(response.content))
                return image

        except Exception as e:
            print(f"Error downloading image from {image_url}: {e}")
            return None

    def _base64_to_image(self, base64_string: str) -> Optional[Image.Image]:
        """
        Convert base64 string to PIL Image

        Args:
            base64_string: Base64 encoded image string

        Returns:
            PIL Image object or None if failed
        """
        try:
            # Decode base64 to bytes
            image_bytes = base64.b64decode(base64_string)
            # Convert to PIL Image
            image = Image.open(io.BytesIO(image_bytes))
            return image
        except Exception as e:
            print(f"Error converting base64 to image: {e}")
            return None

    def _image_to_base64(self, image: Image.Image) -> str:
        """
        Convert PIL Image to base64 string

        Args:
            image: PIL Image object

        Returns:
            Base64 encoded string
        """
        buffered = io.BytesIO()
        image.save(buffered, format="JPEG")
        return base64.b64encode(buffered.getvalue()).decode('utf-8')

    async def verify_faces(
        self,
        profile_picture_url: str,
        current_face_image: str,
        is_current_image_url: bool = False
    ) -> Tuple[bool, str, Optional[dict]]:
        """
        Verify if two face images are of the same person using Gemini Vision API
        FOCUSES ONLY ON FACE COMPARISON - ignores body parts and background

        Args:
            profile_picture_url: URL of the profile picture
            current_face_image: Either URL or base64 encoded image of current face
            is_current_image_url: True if current_face_image is a URL, False if base64

        Returns:
            Tuple[bool, str, Optional[dict]]: (success, message, verification_result)
            verification_result contains:
                - is_same_person: bool
                - confidence: str (high/medium/low)
                - reason: str
        """
        try:
            # Download profile picture from URL
            print(f"Downloading profile picture from: {profile_picture_url[:60]}...")
            profile_image = await self._download_image_from_url(profile_picture_url)

            if not profile_image:
                return False, "Failed to download profile picture", None

            # Get current face image
            if is_current_image_url:
                print(f"Downloading current face image from URL...")
                current_image = await self._download_image_from_url(current_face_image)
                if not current_image:
                    return False, "Failed to download current face image", None
            else:
                # Convert base64 to PIL Image
                print(f"Converting base64 to image...")
                current_image = self._base64_to_image(current_face_image)
                if not current_image:
                    return False, "Failed to decode current face image", None

            # Convert images to base64 for new API
            image1_data = self._image_to_base64(profile_image)
            image2_data = self._image_to_base64(current_image)

            # Create prompt for Gemini - FACE FOCUSED
            prompt = """You are a face verification expert. Compare ONLY THE FACES in these two images and determine if they are of the same person.

IMPORTANT: Focus EXCLUSIVELY on facial features. Ignore clothing, body parts, background, or any other elements.

Analyze the following facial aspects:
1. Facial features (eyes, nose, mouth, face shape, eyebrows)
2. Skin tone and complexion
3. Age appearance
4. Gender
5. Distinctive facial features (moles, scars, facial structure)

Respond in JSON format with:
{
  "is_same_person": true/false,
  "confidence": "high/medium/low",
  "reason": "Brief explanation of your decision based on facial features only"
}

Be strict in your verification. Only return true if you are confident the FACES are of the same person."""

            # Create parts for the new API
            parts = [
                types.Part.from_text(text=prompt),
                types.Part.from_bytes(data=base64.b64decode(image1_data), mime_type="image/jpeg"),
                types.Part.from_bytes(data=base64.b64decode(image2_data), mime_type="image/jpeg")
            ]

            contents = [types.Content(role="user", parts=parts)]

            # Call Gemini API with both images
            print("Calling Gemini Vision API for face verification...")
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=contents
            )

            # Extract response text
            response_text = response.text.strip()

            # Find JSON block using regex
            json_match = re.search(r'```json\s*(\{.*?\})\s*```', response_text, re.DOTALL)

            if json_match:
                response_text = json_match.group(1)
                verification_result = json.loads(response_text)
                print(verification_result)
                return True, "Face verification completed", verification_result
            else:
                # Try parsing without code blocks
                try:
                    verification_result = json.loads(response_text)
                    print(verification_result)
                    return True, "Face verification completed", verification_result
                except:
                    return False, "Failed to parse verification result", None

        except json.JSONDecodeError as e:
            print(f"Error parsing Gemini response: {e}")
            print(f"Response text: {response_text if 'response_text' in locals() else 'N/A'}")
            return False, "Failed to parse verification result", None

        except Exception as e:
            print(f"Error during face verification: {e}")
            import traceback
            traceback.print_exc()
            return False, f"Face verification failed: {str(e)}", None

    async def verify_faces_with_image(
        self,
        profile_picture_url: str,
        current_face_image: Image.Image
    ) -> Tuple[bool, str, Optional[dict]]:
        """
        Verify if a PIL Image matches the user's profile picture using Gemini Vision API
        FOCUSES ONLY ON FACE COMPARISON - ignores body parts and background

        Args:
            profile_picture_url: URL of the profile picture
            current_face_image: PIL Image object of the current face

        Returns:
            Tuple[bool, str, Optional[dict]]: (success, message, verification_result)
            verification_result contains:
                - is_same_person: bool
                - confidence: str (high/medium/low)
                - reason: str
        """
        try:
            # Download profile picture from URL
            print(f"Downloading profile picture from: {profile_picture_url[:60]}...")
            profile_image = await self._download_image_from_url(profile_picture_url)

            if not profile_image:
                return False, "Failed to download profile picture", None

            # Convert images to base64 for new API
            image1_data = self._image_to_base64(profile_image)
            image2_data = self._image_to_base64(current_face_image)

            # Create prompt for Gemini - FACE FOCUSED
            prompt = """You are a face verification expert. Compare ONLY THE FACES in these two images and determine if they are of the same person.

IMPORTANT: Focus EXCLUSIVELY on facial features. Ignore clothing, body parts, background, or any other elements.

Analyze the following facial aspects:
1. Facial features (eyes, nose, mouth, face shape, eyebrows)
2. Skin tone and complexion
3. Age appearance
4. Gender
5. Distinctive facial features (moles, scars, facial structure)

Respond in JSON format with:
{
  "is_same_person": true/false,
  "confidence": "high/medium/low",
  "reason": "Brief explanation of your decision based on facial features only"
}

Be strict in your verification. Only return true if you are confident the FACES are of the same person."""

            # Create parts for the new API
            parts = [
                types.Part.from_text(text=prompt),
                types.Part.from_bytes(data=base64.b64decode(image1_data), mime_type="image/jpeg"),
                types.Part.from_bytes(data=base64.b64decode(image2_data), mime_type="image/jpeg")
            ]

            contents = [types.Content(role="user", parts=parts)]

            # Call Gemini API with both images
            print("Calling Gemini Vision API for face verification...")
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=contents
            )

            # Extract response text
            response_text = response.text.strip()
            print(f"Gemini response: {response_text}")

            # Find JSON block using regex
            json_match = re.search(r'```json\s*(\{.*?\})\s*```', response_text, re.DOTALL)

            if json_match:
                response_text = json_match.group(1)
                verification_result = json.loads(response_text)
                return True, "Face verification completed", verification_result
            else:
                # Try parsing without code blocks
                try:
                    verification_result = json.loads(response_text)
                    return True, "Face verification completed", verification_result
                except:
                    return False, "Failed to parse verification result", None

        except json.JSONDecodeError as e:
            print(f"Error parsing Gemini response: {e}")
            print(f"Response text: {response_text if 'response_text' in locals() else 'N/A'}")
            return False, "Failed to parse verification result", None

        except Exception as e:
            print(f"Error during face verification: {e}")
            import traceback
            traceback.print_exc()
            return False, f"Face verification failed: {str(e)}", None

    async def _verify_single_photo(
        self,
        photo_url: str,
        current_face_image: Image.Image,
        idx: int,
        total: int
    ) -> Optional[dict]:
        """
        Verify face against a single photo (helper for parallel processing)

        Args:
            photo_url: URL of the photo to compare
            current_face_image: PIL Image of the current face
            idx: Index of this photo (for logging)
            total: Total number of photos (for logging)

        Returns:
            dict with verification result or None if failed
        """
        try:
            # Skip empty or None URLs
            if not photo_url or not photo_url.strip():
                print(f"Photo {idx + 1}/{total}: Empty URL, skipping...")
                return None

            print(f"\n--- Comparing with photo {idx + 1}/{total}: {photo_url[:60]}...")

            # Download photo from URL
            user_photo = await self._download_image_from_url(photo_url)

            if not user_photo:
                print(f"Failed to download photo {idx + 1}, skipping...")
                return None

            # Convert images to base64 for new API
            image1_data = self._image_to_base64(user_photo)
            image2_data = self._image_to_base64(current_face_image)

            # Create prompt for Gemini - FACE FOCUSED with confidence score
            prompt = """You are a face verification expert. Compare ONLY THE FACES in these two images and determine if they are of the same person.

IMPORTANT: Focus EXCLUSIVELY on facial features. Ignore clothing, body parts, background, or any other elements.

Analyze the following facial aspects:
1. Facial features (eyes, nose, mouth, face shape, eyebrows)
2. Skin tone and complexion
3. Age appearance
4. Gender
5. Distinctive facial features (moles, scars, facial structure)

Respond in JSON format with:
{
  "is_same_person": true/false,
  "confidence": "high/medium/low",
  "confidence_score": 0-100 (numerical confidence percentage),
  "reason": "Brief explanation of your decision based on facial features only"
}

Be strict in your verification. Only return true if you are confident the FACES are of the same person.
The confidence_score should be:
- 90-100: Definitely the same person (high confidence)
- 70-89: Likely the same person (medium confidence)
- 50-69: Possibly the same person (low confidence)
- 0-49: Different people"""

            # Create parts for the new API
            parts = [
                types.Part.from_text(text=prompt),
                types.Part.from_bytes(data=base64.b64decode(image1_data), mime_type="image/jpeg"),
                types.Part.from_bytes(data=base64.b64decode(image2_data), mime_type="image/jpeg")
            ]

            contents = [types.Content(role="user", parts=parts)]

            # Call Gemini API with both images
            print(f"Calling Gemini Vision API for comparison {idx + 1}...")
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=contents
            )

            # Extract response text
            response_text = response.text.strip()
            print(f"Gemini response for photo {idx + 1}: {response_text}")

            # Find JSON block using regex
            json_match = re.search(r'```json\s*(\{.*?\})\s*```', response_text, re.DOTALL)

            if json_match:
                response_text = json_match.group(1)

            try:
                result = json.loads(response_text)

                # Get confidence score
                score = float(result.get("confidence_score", 0))
                print(f"Photo {idx + 1} confidence score: {score}%")

                # Add photo URL to result
                result["photo_url"] = photo_url
                result["photo_index"] = idx

                return result

            except json.JSONDecodeError as e:
                print(f"Error parsing response for photo {idx + 1}: {e}")
                return None

        except Exception as e:
            print(f"Error verifying photo {idx + 1}: {e}")
            import traceback
            traceback.print_exc()
            return None

    async def verify_face_with_all_photos(
        self,
        user_photos: List[str],
        current_face_image: Image.Image
    ) -> Tuple[bool, str, Optional[dict]]:
        """
        Verify if a PIL Image matches ANY of the user's uploaded photos using Gemini Vision API
        USES PARALLEL PROCESSING for faster verification
        FOCUSES ONLY ON FACE COMPARISON - ignores body parts and background
        SKIPS empty or None photo URLs automatically

        Args:
            user_photos: List of photo URLs from user's profile (can contain None/empty strings)
            current_face_image: PIL Image object of the current face to verify

        Returns:
            Tuple[bool, str, Optional[dict]]: (success, message, verification_result)
            verification_result contains:
                - is_same_person: bool
                - confidence: str (high/medium/low)
                - confidence_score: float (0-100)
                - reason: str
                - matched_photo_url: str (URL of the photo that matched)
        """
        try:
            if not user_photos:
                return False, "User has no uploaded photos to compare with", None

            # Filter out empty/None URLs
            valid_photos = [url for url in user_photos if url and url.strip()]

            if not valid_photos:
                return False, "User has no valid photo URLs to compare with", None

            print(f"Comparing current face with {len(valid_photos)} valid user photos (out of {len(user_photos)} total)...")
            print("Using PARALLEL PROCESSING for faster verification...")

            # Create tasks for parallel processing
            tasks = [
                self._verify_single_photo(photo_url, current_face_image, idx, len(valid_photos))
                for idx, photo_url in enumerate(valid_photos)
            ]

            # Run all verifications in parallel
            results = await asyncio.gather(*tasks, return_exceptions=True)

            # Process results and find best match
            best_match = None
            best_score = 0.0
            matched_photo_url = None

            for result in results:
                # Skip None results or exceptions
                if result is None or isinstance(result, Exception):
                    continue

                # Get confidence score
                score = float(result.get("confidence_score", 0))

                # Track best match
                if score > best_score:
                    best_score = score
                    best_match = result
                    matched_photo_url = result.get("photo_url")
                    print(f"New best match! Score: {score}% (Photo index: {result.get('photo_index')})")

            # Determine final result
            if best_match is None:
                return False, "Failed to compare with any photos", None

            # Add matched photo URL to result
            best_match["matched_photo_url"] = matched_photo_url

            print(f"\n=== Final Result ===")
            print(f"Best match score: {best_score}%")
            print(f"Matched photo: {matched_photo_url[:60] if matched_photo_url else 'None'}...")
            print(f"Is same person: {best_match.get('is_same_person')}")

            return True, "Face verification completed", best_match

        except Exception as e:
            print(f"Error during face verification with all photos: {e}")
            import traceback
            traceback.print_exc()
            return False, f"Face verification failed: {str(e)}", None
