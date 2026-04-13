"""
Report service for handling user reports
"""
from typing import Dict, Any, Optional, List, Tuple
from motor.motor_asyncio import AsyncIOMotorDatabase
from bson import ObjectId
from datetime import datetime

from app.models.report import ReportModel


class ReportService:
    """Service for handling user reports"""
    
    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db
        self.reports_collection = db.reports
        self.users_collection = db.users
    
    async def create_report(
        self,
        reporter_user_id: str,
        reported_user_id: str,
        report_message: str
    ) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """
        Create a new user report
        
        Args:
            reporter_user_id: User ID who is reporting
            reported_user_id: User ID being reported
            report_message: Report message/reason
            
        Returns:
            Tuple of (success, message, report_data)
        """
        try:
            # Validate that reporter and reported users are different
            if reporter_user_id == reported_user_id:
                return False, "You cannot report yourself", None
            
            # Check if reported user exists
            reported_user = await self.users_collection.find_one({"_id": ObjectId(reported_user_id)})
            if not reported_user:
                return False, "Reported user not found", None
            
            # Check if reporter has already reported this user
            existing_report = await self.reports_collection.find_one({
                "reporter_user_id": reporter_user_id,
                "reported_user_id": reported_user_id,
                "status": {"$in": ["pending", "reviewed"]}  # Only check active reports
            })
            
            if existing_report:
                return False, "You have already reported this user. Your previous report is being reviewed.", None
            
            # Create report model
            report = ReportModel(
                reporter_user_id=reporter_user_id,
                reported_user_id=reported_user_id,
                report_message=report_message,
                report_type="user_report",
                status="pending"
            )
            
            # Convert to dict and insert
            report_dict = report.model_dump(by_alias=True, exclude={"id"})
            result = await self.reports_collection.insert_one(report_dict)
            
            # Get the created report
            created_report = await self.reports_collection.find_one({"_id": result.inserted_id})
            
            if created_report:
                # Convert ObjectId to string
                created_report["_id"] = str(created_report["_id"])
                return True, "Report submitted successfully. Our team will review it shortly.", created_report
            
            return False, "Failed to create report", None
            
        except Exception as e:
            print(f"Error creating report: {str(e)}")
            return False, f"Error creating report: {str(e)}", None
    
    async def get_user_reports(
        self,
        user_id: str,
        limit: int = 50,
        skip: int = 0
    ) -> Tuple[bool, str, Optional[List[Dict[str, Any]]], int]:
        """
        Get all reports submitted by a user
        
        Args:
            user_id: User ID
            limit: Maximum number of reports to return
            skip: Number of reports to skip
            
        Returns:
            Tuple of (success, message, reports_list, total_count)
        """
        try:
            # Get total count
            total = await self.reports_collection.count_documents({"reporter_user_id": user_id})
            
            # Get reports
            cursor = self.reports_collection.find(
                {"reporter_user_id": user_id}
            ).sort("created_at", -1).skip(skip).limit(limit)
            
            reports = await cursor.to_list(length=limit)
            
            # Convert ObjectId to string
            for report in reports:
                report["_id"] = str(report["_id"])
            
            return True, "Reports retrieved successfully", reports, total
            
        except Exception as e:
            print(f"Error getting user reports: {str(e)}")
            return False, f"Error getting reports: {str(e)}", None, 0
    
    async def get_report_by_id(
        self,
        report_id: str,
        user_id: str
    ) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """
        Get a specific report by ID (only if user is the reporter)
        
        Args:
            report_id: Report ID
            user_id: User ID (must be the reporter)
            
        Returns:
            Tuple of (success, message, report_data)
        """
        try:
            report = await self.reports_collection.find_one({
                "report_id": report_id,
                "reporter_user_id": user_id
            })
            
            if not report:
                return False, "Report not found or you don't have permission to view it", None
            
            # Convert ObjectId to string
            report["_id"] = str(report["_id"])
            
            return True, "Report retrieved successfully", report
            
        except Exception as e:
            print(f"Error getting report: {str(e)}")
            return False, f"Error getting report: {str(e)}", None

