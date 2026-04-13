"""
In-app notifications API endpoints
"""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field
from datetime import datetime
from bson import ObjectId

from app.api.dependencies import get_current_active_user
from app.core.database import get_database
from app.core.redis_client import redis_client


router = APIRouter()


class NotificationResponse(BaseModel):
    """Response model for a single notification"""
    notification_sent_id: str
    notification_type: str
    title: str
    subtitle: str
    body: Optional[str] = None
    is_read: bool
    is_deleted: bool
    created_at: datetime
    sender_user_id: Optional[str] = None
    redirection_type: Optional[str] = None
    redirection_id: Optional[str] = None
    data: Optional[dict] = None


class NotificationsListResponse(BaseModel):
    """Response model for list of notifications with cache-based pagination"""
    notifications: List[NotificationResponse]
    total_count: int
    unread_count: int
    has_more: bool = Field(..., description="Whether there are more results available")
    next_cursor: Optional[str] = Field(None, description="Cursor for next page (pass as 'cursor' parameter)")


class MarkAsReadRequest(BaseModel):
    """Request model for marking notifications as read"""
    notification_ids: List[str] = Field(..., description="List of notification IDs to mark as read")


class DeleteNotificationsRequest(BaseModel):
    """Request model for deleting notifications"""
    notification_ids: List[str] = Field(..., description="List of notification IDs to delete")


class BulkActionResponse(BaseModel):
    """Response model for bulk actions"""
    status_code: int
    message: str
    updated_count: int


@router.get(
    "/",
    response_model=NotificationsListResponse,
    summary="Get In-App Notifications",
    description="Get paginated list of in-app notifications for the current user"
)
async def get_notifications(
    cursor: Optional[str] = Query(None, description="Cursor for pagination (pass 'next' from previous response, or omit to start fresh)"),
    limit: int = Query(20, ge=1, le=100, description="Number of notifications per page (default: 20, max: 100)"),
    include_read: bool = Query(True, description="Include read notifications"),
    include_deleted: bool = Query(False, description="Include deleted notifications"),
    notification_type: Optional[str] = Query(None, description="Filter by notification type"),
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Get in-app notifications for the current user with cache-based pagination.

    **Pagination Behavior:**
    - First request (no cursor): Returns fresh results and clears any previous pagination cache
    - Subsequent requests (with cursor='next'): Returns next page excluding already shown notifications
    - Cache expires after 24 hours automatically

    **Query Parameters:**
    - `cursor`: Pagination cursor (pass 'next' from previous response, or omit to start fresh)
    - `limit`: Notifications per page (default: 20, max: 100)
    - `include_read`: Include read notifications (default: true)
    - `include_deleted`: Include deleted notifications (default: false)
    - `notification_type`: Filter by specific notification type (optional)

    **Returns:**
    - Paginated list of notifications
    - Total count and unread count
    - Sorted by created_at (newest first)
    """
    db = get_database()
    user_id = str(current_user["_id"])

    # Cache-based pagination
    cache_key = f"notifications_shown:{user_id}:{include_read}:{include_deleted}:{notification_type or 'all'}"
    shown_notification_ids = []

    if cursor:
        # Cursor exists - fetch shown IDs from cache
        cached_ids = await redis_client.get(cache_key)
        if cached_ids and isinstance(cached_ids, list):
            shown_notification_ids = cached_ids
            print(f"📋 Loaded {len(shown_notification_ids)} shown notification IDs from cache")
    else:
        # No cursor (first request) - clear cache and start fresh
        await redis_client.delete(cache_key)
        print(f"🗑️ Cleared notifications pagination cache for user {user_id}")

    # Build query filter
    query_filter = {"user_id": user_id}

    if not include_read:
        query_filter["is_read"] = False

    if not include_deleted:
        query_filter["is_deleted"] = False

    if notification_type:
        query_filter["notification_type"] = notification_type

    # Exclude already shown notifications (for pagination)
    if shown_notification_ids:
        query_filter["notification_sent_id"] = {"$nin": shown_notification_ids}

    # Get total count (for this filter, excluding shown)
    total_count = await db.notifications.count_documents(query_filter)

    # Get unread count
    unread_count = await db.notifications.count_documents({
        "user_id": user_id,
        "is_read": False,
        "is_deleted": False
    })

    # Fetch notifications
    cursor_db = db.notifications.find(query_filter).sort("created_at", -1).limit(limit)
    notifications = await cursor_db.to_list(length=limit)

    # Convert to response model
    notification_list = [
        NotificationResponse(
            notification_sent_id=notif["notification_sent_id"],
            notification_type=notif["notification_type"],
            title=notif["title"],
            subtitle=notif["subtitle"],
            body=notif.get("body"),
            is_read=notif["is_read"],
            is_deleted=notif["is_deleted"],
            created_at=notif["created_at"],
            sender_user_id=notif.get("sender_user_id"),
            redirection_type=notif.get("redirection_type"),
            redirection_id=notif.get("redirection_id"),
            data=notif.get("data")
        )
        for notif in notifications
    ]

    # Update cache with shown notification IDs
    next_cursor = None
    if notification_list:
        # Collect notification_sent_ids from current page
        current_page_notification_ids = [notif.notification_sent_id for notif in notification_list]

        # Add to shown_notification_ids list
        all_shown_notification_ids = shown_notification_ids + current_page_notification_ids

        # Store updated list in cache (24 hour expiry)
        await redis_client.set(cache_key, all_shown_notification_ids, expire=86400)
        print(f"💾 Stored {len(all_shown_notification_ids)} shown notification IDs in cache")

        # Generate cursor if we got full limit (might be more)
        if len(notification_list) >= limit:
            next_cursor = "next"

    return NotificationsListResponse(
        notifications=notification_list,
        total_count=len(notification_list),
        unread_count=unread_count,
        has_more=next_cursor is not None,
        next_cursor=next_cursor
    )


@router.get(
    "/unread-count",
    summary="Get Unread Count",
    description="Get count of unread notifications"
)
async def get_unread_count(
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """Get count of unread notifications for the current user"""
    db = get_database()
    user_id = str(current_user["_id"])

    unread_count = await db.notifications.count_documents({
        "user_id": user_id,
        "is_read": False,
        "is_deleted": False
    })

    return {
        "unread_count": unread_count
    }


@router.put(
    "/mark-as-read",
    response_model=BulkActionResponse,
    summary="Mark Notifications as Read",
    description="Mark one or more notifications as read"
)
async def mark_notifications_as_read(
    request: MarkAsReadRequest,
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Mark notifications as read.

    **Request Body:**
    - `notification_ids`: List of notification IDs to mark as read

    **Example:**
    ```json
    {
        "notification_ids": [
            "507f1f77bcf86cd799439011",
            "507f1f77bcf86cd799439012"
        ]
    }
    ```
    """
    db = get_database()
    user_id = str(current_user["_id"])

    # Update notifications
    result = await db.notifications.update_many(
        {
            "user_id": user_id,
            "notification_sent_id": {"$in": request.notification_ids}
        },
        {
            "$set": {"is_read": True}
        }
    )

    return BulkActionResponse(
        status_code=200,
        message=f"Marked {result.modified_count} notifications as read",
        updated_count=result.modified_count
    )


@router.put(
    "/mark-all-as-read",
    response_model=BulkActionResponse,
    summary="Mark All Notifications as Read",
    description="Mark all unread notifications as read"
)
async def mark_all_as_read(
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """Mark all unread notifications as read for the current user"""
    db = get_database()
    user_id = str(current_user["_id"])

    result = await db.notifications.update_many(
        {
            "user_id": user_id,
            "is_read": False,
            "is_deleted": False
        },
        {
            "$set": {"is_read": True}
        }
    )

    return BulkActionResponse(
        status_code=200,
        message=f"Marked {result.modified_count} notifications as read",
        updated_count=result.modified_count
    )


@router.delete(
    "/delete",
    response_model=BulkActionResponse,
    summary="Delete Notifications",
    description="Soft delete one or more notifications"
)
async def delete_notifications(
    request: DeleteNotificationsRequest,
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """
    Soft delete notifications (marks as deleted, doesn't remove from database).

    **Request Body:**
    - `notification_ids`: List of notification IDs to delete

    **Example:**
    ```json
    {
        "notification_ids": [
            "507f1f77bcf86cd799439011",
            "507f1f77bcf86cd799439012"
        ]
    }
    ```
    """
    db = get_database()
    user_id = str(current_user["_id"])

    result = await db.notifications.update_many(
        {
            "user_id": user_id,
            "notification_sent_id": {"$in": request.notification_ids}
        },
        {
            "$set": {"is_deleted": True}
        }
    )

    return BulkActionResponse(
        status_code=200,
        message=f"Deleted {result.modified_count} notifications",
        updated_count=result.modified_count
    )


@router.delete(
    "/delete-all",
    response_model=BulkActionResponse,
    summary="Delete All Notifications",
    description="Soft delete all notifications for the current user"
)
async def delete_all_notifications(
    current_user: Dict[str, Any] = Depends(get_current_active_user)
):
    """Soft delete all notifications for the current user"""
    db = get_database()
    user_id = str(current_user["_id"])

    result = await db.notifications.update_many(
        {
            "user_id": user_id,
            "is_deleted": False
        },
        {
            "$set": {"is_deleted": True}
        }
    )

    return BulkActionResponse(
        status_code=200,
        message=f"Deleted {result.modified_count} notifications",
        updated_count=result.modified_count
    )

