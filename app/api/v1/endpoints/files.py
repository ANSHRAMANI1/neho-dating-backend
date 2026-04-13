from fastapi import APIRouter, UploadFile, File, HTTPException, status, Depends, Query
from typing import Optional, Dict, Any
from app.api.dependencies import get_current_active_user
from app.services.file_upload_service import FileUploadService
from app.schemas.file_upload import FileUploadResponse, FileDeleteResponse, FileInfoResponse


router = APIRouter()


@router.post("/upload-file", response_model=FileUploadResponse, status_code=status.HTTP_200_OK)
async def upload_file(
    file: UploadFile = File(..., description="File to upload (supports all file types)"),
    folder: Optional[str] = Query(None, description="Optional subfolder to organize files"),
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Upload a file to AWS S3 and get a public URL
    
    **Supports all file types including:**
    - Images: jpg, jpeg, png, gif, webp, svg, bmp, ico
    - Videos: mp4, avi, mov, wmv, flv, webm, mkv
    - Audio: mp3, wav, ogg, aac, m4a
    - Documents: pdf, doc, docx, xls, xlsx, ppt, pptx, txt, csv
    - Archives: zip, rar, 7z, tar, gz
    - And many more...
    
    **Features:**
    - Automatic unique filename generation to prevent collisions
    - File size validation (max 10MB by default)
    - Proper content-type detection
    - Files organized by user ID
    - Public URL returned for immediate use
    - Metadata stored with each file
    
    **Parameters:**
    - **file**: The file to upload (required)
    - **folder**: Optional subfolder name to organize files (e.g., "profile_photos", "documents")
    
    **Returns:**
    - **success**: Whether the upload was successful
    - **message**: Success or error message
    - **public_url**: Public URL to access the uploaded file
    - **file_name**: Original filename
    - **file_size**: File size in bytes
    - **content_type**: MIME type of the file
    
    **Example Usage:**
    ```bash
    curl -X POST "http://localhost:8000/api/v1/files/upload-file" \\
      -H "Authorization: Bearer YOUR_TOKEN" \\
      -F "file=@/path/to/your/file.jpg" \\
      -F "folder=profile_photos"
    ```
    
    Requires authentication.
    """
    # Validate file
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No file provided"
        )
    
    # Initialize upload service
    upload_service = FileUploadService()
    
    # Get user ID
    user_id = str(current_user["_id"])
    
    # Upload file
    success, message, public_url = await upload_service.upload_file(
        file=file,
        folder=folder,
        user_id=user_id
    )
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message
        )
    
    # Get file info
    file_content = await file.read()
    file_size = len(file_content)
    await file.seek(0)
    
    return FileUploadResponse(
        success=True,
        message=message,
        public_url=public_url,
        file_name=file.filename,
        file_size=file_size,
        content_type=file.content_type
    )


@router.delete("/delete-file", response_model=FileDeleteResponse, status_code=status.HTTP_200_OK)
async def delete_file(
    file_url: str = Query(..., description="Public URL of the file to delete"),
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Delete a file from AWS S3 using its public URL
    
    **Parameters:**
    - **file_url**: The public URL of the file to delete
    
    **Returns:**
    - **success**: Whether the deletion was successful
    - **message**: Success or error message
    
    **Example Usage:**
    ```bash
    curl -X DELETE "http://localhost:8000/api/v1/files/delete-file?file_url=https://..." \\
      -H "Authorization: Bearer YOUR_TOKEN"
    ```
    
    Requires authentication.
    """
    # Initialize upload service
    upload_service = FileUploadService()
    
    # Delete file
    success, message = await upload_service.delete_file(file_url)
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message
        )
    
    return FileDeleteResponse(
        success=True,
        message=message
    )


@router.get("/file-info", response_model=FileInfoResponse, status_code=status.HTTP_200_OK)
async def get_file_info(
    file_url: str = Query(..., description="Public URL of the file"),
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Get metadata information about a file from AWS S3
    
    **Parameters:**
    - **file_url**: The public URL of the file
    
    **Returns:**
    - **success**: Whether the request was successful
    - **message**: Success or error message
    - **file_info**: File metadata including size, content type, last modified date, and custom metadata
    
    **Example Usage:**
    ```bash
    curl -X GET "http://localhost:8000/api/v1/files/file-info?file_url=https://..." \\
      -H "Authorization: Bearer YOUR_TOKEN"
    ```
    
    Requires authentication.
    """
    # Initialize upload service
    upload_service = FileUploadService()
    
    # Get file info
    success, message, file_info = upload_service.get_file_info(file_url)
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message
        )
    
    return FileInfoResponse(
        success=True,
        message=message,
        file_info=file_info
    )

