"""
Report Endpoints
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Dict, Any

from app.api.dependencies import get_current_active_user
from app.core.database import get_database
from app.services.report_service import ReportService
from app.schemas.report import (
    ReportUserRequest,
    ReportUserResponse,
    ReportDetailResponse,
    ReportListResponse
)


router = APIRouter()


@router.post("/user", response_model=ReportUserResponse, status_code=status.HTTP_201_CREATED)
async def report_user(
    request: ReportUserRequest,
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Report a user for inappropriate behavior
    
    This endpoint allows users to report other users for:
    - Inappropriate messages
    - Harassment
    - Fake profile
    - Spam
    - Other violations
    
    **Request Body:**
    - `reported_user_id`: User ID being reported (required)
    - `report_message`: Detailed reason for reporting (10-500 characters, required)
    
    **Response:**
    - `report_id`: Unique ID for tracking the report
    - `created_at`: When the report was submitted
    - `message`: Confirmation message
    
    **Validations:**
    - Cannot report yourself
    - Cannot report the same user twice (if previous report is still pending/reviewed)
    - Reported user must exist
    - Report message must be 10-500 characters
    
    **What Happens Next:**
    - Report is stored with status "pending"
    - Admin team will review the report
    - Appropriate action will be taken if violation is confirmed
    
    Requires authentication.
    """
    db = get_database()
    report_service = ReportService(db)
    
    reporter_user_id = str(current_user["_id"])
    
    # Create report
    success, message, report_data = await report_service.create_report(
        reporter_user_id=reporter_user_id,
        reported_user_id=request.reported_user_id,
        report_message=request.report_message
    )
    
    if not success:
        # Determine appropriate status code based on error message
        if "already reported" in message.lower():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=message
            )
        elif "not found" in message.lower():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=message
            )
        elif "cannot report yourself" in message.lower():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=message
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=message
            )
    
    return ReportUserResponse(
        status_code=201,
        success=True,
        message=message,
        report_id=report_data["report_id"],
        created_at=report_data["created_at"]
    )


@router.get("/my-reports", response_model=ReportListResponse)
async def get_my_reports(
    limit: int = Query(default=50, ge=1, le=100, description="Maximum number of reports to return"),
    skip: int = Query(default=0, ge=0, description="Number of reports to skip"),
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Get all reports submitted by the current user
    
    This endpoint returns all reports that the current user has submitted.
    
    **Query Parameters:**
    - `limit`: Maximum number of reports to return (1-100, default: 50)
    - `skip`: Number of reports to skip for pagination (default: 0)
    
    **Response:**
    - `total`: Total number of reports submitted by user
    - `reports`: List of report details
    
    **Report Fields:**
    - `report_id`: Unique report ID
    - `reported_user_id`: User who was reported
    - `report_message`: Report message/reason
    - `status`: Current status (pending, reviewed, resolved, dismissed)
    - `created_at`: When report was submitted
    - `admin_notes`: Admin notes (if reviewed)
    - `action_taken`: Action taken by admin (if any)
    
    Requires authentication.
    """
    db = get_database()
    report_service = ReportService(db)
    
    user_id = str(current_user["_id"])
    
    # Get user's reports
    success, message, reports, total = await report_service.get_user_reports(
        user_id=user_id,
        limit=limit,
        skip=skip
    )
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=message
        )
    
    # Convert to response models
    report_responses = [ReportDetailResponse(**report) for report in reports]
    
    return ReportListResponse(
        status_code=200,
        success=True,
        total=total,
        reports=report_responses
    )


@router.get("/{report_id}", response_model=ReportDetailResponse)
async def get_report_details(
    report_id: str,
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Get details of a specific report
    
    This endpoint returns details of a specific report.
    Users can only view their own reports.
    
    **Path Parameters:**
    - `report_id`: Unique report ID
    
    **Response:**
    - Full report details including status and admin actions
    
    Requires authentication.
    """
    db = get_database()
    report_service = ReportService(db)
    
    user_id = str(current_user["_id"])
    
    # Get report
    success, message, report = await report_service.get_report_by_id(
        report_id=report_id,
        user_id=user_id
    )
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=message
        )
    
    return ReportDetailResponse(**report)

