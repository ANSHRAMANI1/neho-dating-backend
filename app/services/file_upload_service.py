import boto3
import uuid
from datetime import datetime
from typing import Optional, Tuple
from fastapi import UploadFile
from botocore.exceptions import ClientError
from app.core.config import settings


class FileUploadService:
    """Service for handling file uploads to AWS S3"""
    
    def __init__(self):
        """Initialize S3 client"""
        self.s3_client = boto3.client(
            's3',
            aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
            region_name=settings.AWS_REGION
        )
        self.bucket_name = settings.S3_BUCKET_NAME
        self.upload_folder = settings.S3_UPLOAD_FOLDER
        self.region = settings.AWS_REGION
        self.max_file_size = settings.MAX_FILE_SIZE_MB * 1024 * 1024  # Convert MB to bytes
    
    def _generate_unique_filename(self, original_filename: str) -> str:
        """
        Generate a unique filename to prevent collisions
        
        Args:
            original_filename: Original filename from upload
            
        Returns:
            str: Unique filename with timestamp and UUID
        """
        # Get file extension
        file_parts = original_filename.rsplit('.', 1)
        extension = file_parts[1] if len(file_parts) > 1 else ''
        
        # Generate unique filename with timestamp and UUID
        timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
        unique_id = str(uuid.uuid4())[:8]
        
        if extension:
            return f"{timestamp}_{unique_id}.{extension}"
        return f"{timestamp}_{unique_id}"
    
    def _get_content_type(self, filename: str) -> str:
        """
        Determine content type based on file extension
        
        Args:
            filename: Name of the file
            
        Returns:
            str: MIME type for the file
        """
        extension = filename.lower().rsplit('.', 1)[-1] if '.' in filename else ''
        
        # Common content types
        content_types = {
            # Images
            'jpg': 'image/jpeg',
            'jpeg': 'image/jpeg',
            'png': 'image/png',
            'gif': 'image/gif',
            'webp': 'image/webp',
            'svg': 'image/svg+xml',
            'bmp': 'image/bmp',
            'ico': 'image/x-icon',
            
            # Videos
            'mp4': 'video/mp4',
            'avi': 'video/x-msvideo',
            'mov': 'video/quicktime',
            'wmv': 'video/x-ms-wmv',
            'flv': 'video/x-flv',
            'webm': 'video/webm',
            'mkv': 'video/x-matroska',
            
            # Audio
            'mp3': 'audio/mpeg',
            'wav': 'audio/wav',
            'ogg': 'audio/ogg',
            'aac': 'audio/aac',
            'm4a': 'audio/mp4',
            
            # Documents
            'pdf': 'application/pdf',
            'doc': 'application/msword',
            'docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
            'xls': 'application/vnd.ms-excel',
            'xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            'ppt': 'application/vnd.ms-powerpoint',
            'pptx': 'application/vnd.openxmlformats-officedocument.presentationml.presentation',
            'txt': 'text/plain',
            'csv': 'text/csv',
            
            # Archives
            'zip': 'application/zip',
            'rar': 'application/x-rar-compressed',
            '7z': 'application/x-7z-compressed',
            'tar': 'application/x-tar',
            'gz': 'application/gzip',
            
            # Other
            'json': 'application/json',
            'xml': 'application/xml',
            'html': 'text/html',
            'css': 'text/css',
            'js': 'application/javascript',
        }
        
        return content_types.get(extension, 'application/octet-stream')
    
    async def upload_file(
        self,
        file: UploadFile,
        folder: Optional[str] = None,
        user_id: Optional[str] = None
    ) -> Tuple[bool, str, Optional[str]]:
        """
        Upload a file to S3 and return the public URL
        
        Args:
            file: FastAPI UploadFile object
            folder: Optional subfolder within the upload folder
            user_id: Optional user ID to organize files by user
            
        Returns:
            Tuple[bool, str, Optional[str]]: (success, message, public_url)
        """
        try:
            # Read file content
            file_content = await file.read()
            file_size = len(file_content)
            
            # Check file size
            if file_size > self.max_file_size:
                max_size_mb = self.max_file_size / (1024 * 1024)
                return False, f"File size exceeds maximum allowed size of {max_size_mb}MB", None
            
            if file_size == 0:
                return False, "File is empty", None
            
            # Generate unique filename
            unique_filename = self._generate_unique_filename(file.filename or "file")
            
            # Construct S3 object key
            key_parts = [self.upload_folder]
            if user_id:
                key_parts.append(f"user_{user_id}")
            if folder:
                key_parts.append(folder)
            key_parts.append(unique_filename)
            
            object_key = '/'.join(key_parts)
            
            # Determine content type
            content_type = self._get_content_type(file.filename or "")
            
            # Upload to S3
            self.s3_client.put_object(
                Bucket=self.bucket_name,
                Key=object_key,
                Body=file_content,
                ContentType=content_type,
                # Add metadata
                Metadata={
                    'original-filename': file.filename or "unknown",
                    'upload-timestamp': datetime.utcnow().isoformat(),
                    'user-id': user_id or "anonymous"
                }
            )
            
            # Construct public URL
            public_url = f"https://{self.bucket_name}.s3.{self.region}.amazonaws.com/{object_key}"
            
            return True, "File uploaded successfully", public_url
            
        except ClientError as e:
            error_code = e.response.get('Error', {}).get('Code', 'Unknown')
            error_message = e.response.get('Error', {}).get('Message', str(e))
            return False, f"AWS S3 Error ({error_code}): {error_message}", None
            
        except Exception as e:
            return False, f"Upload failed: {str(e)}", None
        
        finally:
            # Reset file pointer for potential reuse
            await file.seek(0)
    
    async def delete_file(self, file_url: str) -> Tuple[bool, str]:
        """
        Delete a file from S3 using its public URL
        
        Args:
            file_url: Public URL of the file to delete
            
        Returns:
            Tuple[bool, str]: (success, message)
        """
        try:
            # Extract object key from URL
            # URL format: https://bucket-name.s3.region.amazonaws.com/object-key
            if self.bucket_name not in file_url:
                return False, "Invalid file URL"
            
            # Extract the object key
            url_parts = file_url.split(f"{self.bucket_name}.s3.{self.region}.amazonaws.com/")
            if len(url_parts) != 2:
                return False, "Could not parse file URL"
            
            object_key = url_parts[1]
            
            # Delete from S3
            self.s3_client.delete_object(
                Bucket=self.bucket_name,
                Key=object_key
            )
            
            return True, "File deleted successfully"
            
        except ClientError as e:
            error_code = e.response.get('Error', {}).get('Code', 'Unknown')
            error_message = e.response.get('Error', {}).get('Message', str(e))
            return False, f"AWS S3 Error ({error_code}): {error_message}"
            
        except Exception as e:
            return False, f"Delete failed: {str(e)}"
    
    def get_file_info(self, file_url: str) -> Tuple[bool, str, Optional[dict]]:
        """
        Get metadata information about a file from S3
        
        Args:
            file_url: Public URL of the file
            
        Returns:
            Tuple[bool, str, Optional[dict]]: (success, message, file_info)
        """
        try:
            # Extract object key from URL
            if self.bucket_name not in file_url:
                return False, "Invalid file URL", None
            
            url_parts = file_url.split(f"{self.bucket_name}.s3.{self.region}.amazonaws.com/")
            if len(url_parts) != 2:
                return False, "Could not parse file URL", None
            
            object_key = url_parts[1]
            
            # Get object metadata
            response = self.s3_client.head_object(
                Bucket=self.bucket_name,
                Key=object_key
            )
            
            file_info = {
                'size': response.get('ContentLength'),
                'content_type': response.get('ContentType'),
                'last_modified': response.get('LastModified').isoformat() if response.get('LastModified') else None,
                'metadata': response.get('Metadata', {})
            }
            
            return True, "File info retrieved successfully", file_info
            
        except ClientError as e:
            if e.response.get('Error', {}).get('Code') == '404':
                return False, "File not found", None
            error_message = e.response.get('Error', {}).get('Message', str(e))
            return False, f"AWS S3 Error: {error_message}", None
            
        except Exception as e:
            return False, f"Failed to get file info: {str(e)}", None

