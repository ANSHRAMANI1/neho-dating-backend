import qrcode
from PIL import Image, ImageDraw
import io
import os
import uuid
import tempfile
import httpx
from typing import Optional, Tuple, Dict, Any
from motor.motor_asyncio import AsyncIOMotorDatabase
from bson import ObjectId
from datetime import datetime

from app.models.qr_code import QRCodeModel
from app.services.file_upload_service import FileUploadService
from app.core.config import settings


class QRCodeService:
    """Service for QR code generation and management"""

    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db
        self.qr_codes_collection = db.qr_codes
        self.file_upload_service = FileUploadService()
    
    def create_rounded_rectangle_mask(self, size: tuple, radius: int) -> Image.Image:
        """
        Create a rounded rectangle mask

        Args:
            size: Tuple of (width, height)
            radius: Corner radius

        Returns:
            PIL Image mask
        """
        mask = Image.new('L', size, 0)
        draw = ImageDraw.Draw(mask)

        # Draw rounded rectangle
        draw.rounded_rectangle([(0, 0), size], radius=radius, fill=255)

        return mask

    async def download_logo(self, logo_url: str) -> Optional[str]:
        """
        Download logo from URL to temporary file
        
        Args:
            logo_url: URL of the logo image
            
        Returns:
            Path to temporary file or None if failed
        """
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.get(logo_url)
                response.raise_for_status()
                
                # Create temporary file
                suffix = os.path.splitext(logo_url)[1] or '.png'
                temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
                temp_file.write(response.content)
                temp_file.close()
                
                return temp_file.name
        except Exception as e:
            print(f"Error downloading logo: {str(e)}")
            return None
    
    def generate_qr_with_logo(
        self,
        data: str,
        logo_path: str,
        fill_color: str = "#EB4CFF",
        back_color: str = "#FFFFFF"
    ) -> Optional[Image.Image]:
        """
        Generate QR code with logo in center (using exact logic from qr_code.py)

        Args:
            data: URL or text to encode
            logo_path: Path to logo file
            fill_color: QR code foreground color (hex)
            back_color: QR code background color (hex)

        Returns:
            PIL Image object or None if failed
        """
        try:
            # Create QR code instance
            qr = qrcode.QRCode(
                version=1,  # Controls the size of the QR code
                error_correction=qrcode.constants.ERROR_CORRECT_H,  # High error correction for logo overlay
                box_size=10,
                border=4,
            )

            # Add data to QR code
            qr.add_data(data)
            qr.make(fit=True)

            # Create QR code image with custom color
            qr_img = qr.make_image(fill_color=fill_color, back_color="white")
            qr_img = qr_img.convert("RGBA")  # Convert to RGBA for transparency support

            # Open logo
            logo = Image.open(logo_path)

            # Convert to RGBA if not already
            if logo.mode != 'RGBA':
                logo = logo.convert('RGBA')

            # Calculate logo size (about 1/5 of QR code size)
            qr_width, qr_height = qr_img.size
            logo_size = min(qr_width, qr_height) // 5

            # Border configuration
            border_width = 12  # Width of the white border
            corner_radius = 20  # Corner radius for rounded edges
            total_size = logo_size + (border_width * 2)

            # Create white rounded rectangle background
            background = Image.new('RGBA', (total_size, total_size), (255, 255, 255, 0))
            draw = ImageDraw.Draw(background)

            # Draw white filled rounded rectangle
            draw.rounded_rectangle(
                [(0, 0), (total_size - 1, total_size - 1)],
                radius=corner_radius,
                fill=(255, 255, 255, 255)
            )

            # Resize logo to fit within the border
            logo_resized = logo.resize((logo_size, logo_size), Image.Resampling.LANCZOS)

            # Create rounded mask for logo
            logo_radius = corner_radius - 5  # Slightly smaller radius for logo
            logo_mask = self.create_rounded_rectangle_mask((logo_size, logo_size), logo_radius)

            # Apply rounded mask to logo
            logo_rounded = Image.new('RGBA', (logo_size, logo_size), (0, 0, 0, 0))
            logo_rounded.paste(logo_resized, (0, 0))
            logo_rounded.putalpha(logo_mask)

            # Calculate position to center the logo on the white background
            logo_pos = (border_width, border_width)

            # Paste logo on white background (preserving logo transparency)
            background.paste(logo_rounded, logo_pos, logo_rounded)

            # Calculate position to center on QR code
            bg_pos = ((qr_width - total_size) // 2, (qr_height - total_size) // 2)

            # Paste logo with border onto QR code
            qr_img.paste(background, bg_pos, background)

            # Convert back to RGB for saving
            final_img = Image.new('RGB', qr_img.size, (255, 255, 255))
            final_img.paste(qr_img, (0, 0), qr_img)

            return final_img

        except Exception as e:
            print(f"Error generating QR code with logo: {str(e)}")
            return None
    
    def generate_simple_qr(
        self,
        data: str,
        fill_color: str = "#EB4CFF",
        back_color: str = "#FFFFFF"
    ) -> Optional[Image.Image]:
        """
        Generate simple QR code without logo
        
        Args:
            data: URL or text to encode
            fill_color: QR code foreground color (hex)
            back_color: QR code background color (hex)
            
        Returns:
            PIL Image object or None if failed
        """
        try:
            qr = qrcode.QRCode(
                version=1,
                error_correction=qrcode.constants.ERROR_CORRECT_L,
                box_size=10,
                border=4,
            )
            
            qr.add_data(data)
            qr.make(fit=True)
            
            qr_img = qr.make_image(fill_color=fill_color, back_color=back_color)
            
            return qr_img
            
        except Exception as e:
            print(f"Error generating simple QR code: {str(e)}")
            return None
    
    async def upload_qr_to_s3(self, qr_image: Image.Image, user_id: str) -> Optional[str]:
        """
        Upload QR code image to S3

        Args:
            qr_image: PIL Image object
            user_id: User ID for organizing files

        Returns:
            Public URL of uploaded file or None if failed
        """
        try:
            # Convert image to bytes
            img_byte_arr = io.BytesIO()
            qr_image.save(img_byte_arr, format='PNG', quality=95, optimize=True)
            img_byte_arr.seek(0)

            # Generate unique filename
            unique_filename = f"{uuid.uuid4()}.png"

            # Construct S3 object key
            bucket_name = settings.S3_BUCKET_NAME
            region = settings.AWS_REGION
            object_key = f"{settings.S3_UPLOAD_FOLDER}/user_{user_id}/qr_codes/{unique_filename}"

            # Upload to S3 using boto3 directly
            self.file_upload_service.s3_client.put_object(
                Bucket=bucket_name,
                Key=object_key,
                Body=img_byte_arr.getvalue(),
                ContentType="image/png",
                Metadata={
                    'upload-timestamp': datetime.utcnow().isoformat(),
                    'user-id': user_id,
                    'file-type': 'qr-code'
                }
            )

            # Construct public URL
            public_url = f"https://{bucket_name}.s3.{region}.amazonaws.com/{object_key}"

            return public_url

        except Exception as e:
            print(f"Error uploading QR code to S3: {str(e)}")
            return None
    
    async def generate_and_save_qr(
        self,
        user_id: str,
        color_hex: str,
        scan_url: str,
        logo_url: Optional[str] = None
    ) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """
        Generate QR code, upload to S3, and save to database
        
        Args:
            user_id: User ID
            color_hex: Hex color code for QR
            scan_url: URL to encode in QR
            logo_url: Optional logo URL
            
        Returns:
            Tuple of (success, message, qr_code_data)
        """
        temp_logo_path = None
        
        try:
            # Check if QR code already exists for this user with same parameters
            existing_qr = await self.qr_codes_collection.find_one({
                "user_id": user_id,
                "color_hex": color_hex,
                "scan_url": scan_url,
                "logo_url": logo_url
            })
            
            if existing_qr:
                # Return existing QR code
                existing_qr["_id"] = str(existing_qr["_id"])
                return True, "QR code already exists", existing_qr
            
            # Generate QR code
            qr_image = None
            has_logo = False
            
            if logo_url:
                # Download logo
                temp_logo_path = await self.download_logo(logo_url)
                
                if temp_logo_path:
                    # Generate QR with logo
                    qr_image = self.generate_qr_with_logo(
                        data=scan_url,
                        logo_path=temp_logo_path,
                        fill_color=color_hex,
                        back_color="#FFFFFF"
                    )
                    has_logo = True
            
            # If no logo or logo failed, generate simple QR
            if qr_image is None:
                qr_image = self.generate_simple_qr(
                    data=scan_url,
                    fill_color=color_hex,
                    back_color="#FFFFFF"
                )
                has_logo = False
            
            if qr_image is None:
                return False, "Failed to generate QR code", None

            # Upload to S3
            qr_code_url = await self.upload_qr_to_s3(qr_image, user_id)

            if not qr_code_url:
                return False, "Failed to upload QR code to S3", None

            # Save to database
            qr_code_model = QRCodeModel(
                user_id=user_id,
                color_hex=color_hex,
                scan_url=scan_url,
                logo_url=logo_url,
                qr_code_url=qr_code_url,
                has_logo=has_logo
            )

            qr_code_dict = qr_code_model.model_dump(by_alias=True, exclude={"id"})
            result = await self.qr_codes_collection.insert_one(qr_code_dict)

            qr_code_dict["_id"] = str(result.inserted_id)

            return True, "QR code generated successfully", qr_code_dict

        except Exception as e:
            print(f"Error in generate_and_save_qr: {str(e)}")
            return False, f"Error: {str(e)}", None

        finally:
            # Clean up temporary logo file
            if temp_logo_path and os.path.exists(temp_logo_path):
                try:
                    os.unlink(temp_logo_path)
                except Exception as e:
                    print(f"Error deleting temp file: {str(e)}")

    async def get_user_qr_codes(self, user_id: str) -> list[Dict[str, Any]]:
        """
        Get all QR codes for a user

        Args:
            user_id: User ID

        Returns:
            List of QR code documents
        """
        try:
            cursor = self.qr_codes_collection.find({"user_id": user_id}).sort("created_at", -1)
            qr_codes = await cursor.to_list(length=None)

            # Convert ObjectId to string
            for qr in qr_codes:
                qr["_id"] = str(qr["_id"])

            return qr_codes

        except Exception as e:
            print(f"Error getting user QR codes: {str(e)}")
            return []

    async def get_qr_code_by_id(self, qr_code_id: str, user_id: str) -> Optional[Dict[str, Any]]:
        """
        Get QR code by ID

        Args:
            qr_code_id: QR code ID
            user_id: User ID (for authorization)

        Returns:
            QR code document or None
        """
        try:
            qr_code = await self.qr_codes_collection.find_one({
                "_id": ObjectId(qr_code_id),
                "user_id": user_id
            })

            if qr_code:
                qr_code["_id"] = str(qr_code["_id"])

            return qr_code

        except Exception as e:
            print(f"Error getting QR code by ID: {str(e)}")
            return None

    async def delete_qr_code(self, qr_code_id: str, user_id: str) -> Tuple[bool, str]:
        """
        Delete QR code

        Args:
            qr_code_id: QR code ID
            user_id: User ID (for authorization)

        Returns:
            Tuple of (success, message)
        """
        try:
            # Get QR code first to get S3 URL
            qr_code = await self.get_qr_code_by_id(qr_code_id, user_id)

            if not qr_code:
                return False, "QR code not found"

            # Delete from S3
            try:
                qr_url = qr_code.get("qr_code_url", "")
                if qr_url:
                    # Use FileUploadService to delete
                    success, message = await self.file_upload_service.delete_file(qr_url)
                    if not success:
                        print(f"Warning: Failed to delete QR code from S3: {message}")
            except Exception as e:
                print(f"Error deleting from S3: {str(e)}")

            # Delete from database
            result = await self.qr_codes_collection.delete_one({
                "_id": ObjectId(qr_code_id),
                "user_id": user_id
            })

            if result.deleted_count > 0:
                return True, "QR code deleted successfully"
            else:
                return False, "QR code not found"

        except Exception as e:
            print(f"Error deleting QR code: {str(e)}")
            return False, f"Error: {str(e)}"

    async def generate_user_profile_qr(
        self,
        user_id: str,
        username: str = None  # Keep for backward compatibility but not used
    ) -> Tuple[bool, str, Optional[str]]:
        """
        Generate user profile QR code with fixed branding

        Args:
            user_id: User ID
            username: (Deprecated) Not used anymore, kept for backward compatibility

        Returns:
            Tuple of (success, message, qr_code_url)
        """
        # Fixed QR code parameters
        color_hex = "#EB4CFF"
        logo_url = "https://nehodating-uploads-prod.s3.ca-central-1.amazonaws.com/uploads/user_69462427125f3fb315198be5/logo/20251225_063904_ff4e907a.jpeg"
        scan_url = f"https://www.nehodating.com/profile/{user_id}"

        temp_logo_path = None

        try:
            # Generate QR code
            qr_image = None
            has_logo = False

            # Download logo
            temp_logo_path = await self.download_logo(logo_url)

            if temp_logo_path:
                # Generate QR with logo
                qr_image = self.generate_qr_with_logo(
                    data=scan_url,
                    logo_path=temp_logo_path,
                    fill_color=color_hex,
                    back_color="#FFFFFF"
                )
                has_logo = True

            # If logo failed, generate simple QR
            if qr_image is None:
                qr_image = self.generate_simple_qr(
                    data=scan_url,
                    fill_color=color_hex,
                    back_color="#FFFFFF"
                )
                has_logo = False

            if qr_image is None:
                return False, "Failed to generate QR code", None

            # Upload to S3
            qr_code_url = await self.upload_qr_to_s3(qr_image, user_id)

            if not qr_code_url:
                return False, "Failed to upload QR code to S3", None

            # Save to database
            qr_code_model = QRCodeModel(
                user_id=user_id,
                color_hex=color_hex,
                scan_url=scan_url,
                logo_url=logo_url,
                qr_code_url=qr_code_url,
                has_logo=has_logo
            )

            qr_dict = qr_code_model.model_dump(by_alias=True, exclude={"id"})
            result = await self.qr_codes_collection.insert_one(qr_dict)

            # Update user document with QR code URL
            await self.db.users.update_one(
                {"_id": ObjectId(user_id)},
                {"$set": {"user_qr_code_url": qr_code_url}}
            )

            print(f"✅ User profile QR code generated and saved for user {user_id}")
            return True, "User profile QR code generated successfully", qr_code_url

        except Exception as e:
            print(f"Error generating user profile QR code: {str(e)}")
            return False, f"Error: {str(e)}", None

        finally:
            # Clean up temporary logo file
            if temp_logo_path and os.path.exists(temp_logo_path):
                try:
                    os.remove(temp_logo_path)
                except Exception as e:
                    print(f"Error removing temp logo file: {str(e)}")


