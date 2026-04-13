from pydantic import BaseModel, Field
from typing import Optional


class FileUploadResponse(BaseModel):
    """Response model for file upload"""
    success: bool = Field(..., description="Whether the upload was successful")
    message: str = Field(..., description="Success or error message")
    public_url: Optional[str] = Field(None, description="Public URL of the uploaded file")
    file_name: Optional[str] = Field(None, description="Original filename")
    file_size: Optional[int] = Field(None, description="File size in bytes")
    content_type: Optional[str] = Field(None, description="MIME type of the file")
    
    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "message": "File uploaded successfully",
                "public_url": "https://nehodating-uploads-prod.s3.ca-central-1.amazonaws.com/uploads/user_123/20240322_143025_a1b2c3d4.jpg",
                "file_name": "profile_photo.jpg",
                "file_size": 245678,
                "content_type": "image/jpeg"
            }
        }


class FileDeleteResponse(BaseModel):
    """Response model for file deletion"""
    success: bool = Field(..., description="Whether the deletion was successful")
    message: str = Field(..., description="Success or error message")
    
    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "message": "File deleted successfully"
            }
        }


class FileInfoResponse(BaseModel):
    """Response model for file information"""
    success: bool = Field(..., description="Whether the request was successful")
    message: str = Field(..., description="Success or error message")
    file_info: Optional[dict] = Field(None, description="File metadata information")
    
    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "message": "File info retrieved successfully",
                "file_info": {
                    "size": 245678,
                    "content_type": "image/jpeg",
                    "last_modified": "2024-03-22T14:30:25.123456",
                    "metadata": {
                        "original-filename": "profile_photo.jpg",
                        "upload-timestamp": "2024-03-22T14:30:25.123456",
                        "user-id": "123"
                    }
                }
            }
        }

