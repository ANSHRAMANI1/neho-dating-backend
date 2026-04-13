"""
Report schemas for API requests and responses
"""
from pydantic import BaseModel, Field, field_validator
from typing import Optional
from datetime import datetime


class ReportUserRequest(BaseModel):
    """Request schema for reporting a user"""
    
    reported_user_id: str = Field(..., description="User ID being reported", min_length=1)
    report_message: str = Field(..., description="Report message/reason", min_length=10, max_length=500)
    
    @field_validator('reported_user_id')
    @classmethod
    def validate_reported_user_id(cls, v):
        """Validate reported user ID is not empty"""
        if not v or not v.strip():
            raise ValueError('reported_user_id cannot be empty')
        return v.strip()
    
    @field_validator('report_message')
    @classmethod
    def validate_report_message(cls, v):
        """Validate report message"""
        if not v or not v.strip():
            raise ValueError('report_message cannot be empty')
        
        if len(v.strip()) < 10:
            raise ValueError('report_message must be at least 10 characters long')
        
        if len(v.strip()) > 500:
            raise ValueError('report_message cannot exceed 500 characters')
        
        return v.strip()
    
    class Config:
        json_schema_extra = {
            "example": {
                "reported_user_id": "507f1f77bcf86cd799439013",
                "report_message": "This user is sending inappropriate messages and harassing me."
            }
        }


class ReportUserResponse(BaseModel):
    """Response schema for report submission"""
    
    status_code: int = Field(default=201, description="HTTP status code")
    success: bool = Field(default=True, description="Whether the operation was successful")
    message: str = Field(..., description="Response message")
    report_id: str = Field(..., description="Unique report ID")
    created_at: datetime = Field(..., description="When the report was created")
    
    class Config:
        json_schema_extra = {
            "example": {
                "status_code": 201,
                "success": True,
                "message": "Report submitted successfully. Our team will review it shortly.",
                "report_id": "507f1f77bcf86cd799439011",
                "created_at": "2025-01-11T10:30:00Z"
            }
        }


class ReportDetailResponse(BaseModel):
    """Response schema for report details"""
    
    report_id: str
    reporter_user_id: str
    reported_user_id: str
    report_message: str
    report_type: str
    status: str
    created_at: datetime
    updated_at: datetime
    reviewed_at: Optional[datetime] = None
    reviewed_by: Optional[str] = None
    admin_notes: Optional[str] = None
    action_taken: Optional[str] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "report_id": "507f1f77bcf86cd799439011",
                "reporter_user_id": "507f1f77bcf86cd799439012",
                "reported_user_id": "507f1f77bcf86cd799439013",
                "report_message": "This user is sending inappropriate messages",
                "report_type": "user_report",
                "status": "pending",
                "created_at": "2025-01-11T10:30:00Z",
                "updated_at": "2025-01-11T10:30:00Z",
                "reviewed_at": None,
                "reviewed_by": None,
                "admin_notes": None,
                "action_taken": None
            }
        }


class ReportListResponse(BaseModel):
    """Response schema for listing reports"""
    
    status_code: int = Field(default=200)
    success: bool = Field(default=True)
    total: int = Field(..., description="Total number of reports")
    reports: list[ReportDetailResponse] = Field(..., description="List of reports")
    
    class Config:
        json_schema_extra = {
            "example": {
                "status_code": 200,
                "success": True,
                "total": 2,
                "reports": [
                    {
                        "report_id": "507f1f77bcf86cd799439011",
                        "reporter_user_id": "507f1f77bcf86cd799439012",
                        "reported_user_id": "507f1f77bcf86cd799439013",
                        "report_message": "This user is sending inappropriate messages",
                        "report_type": "user_report",
                        "status": "pending",
                        "created_at": "2025-01-11T10:30:00Z",
                        "updated_at": "2025-01-11T10:30:00Z"
                    }
                ]
            }
        }

