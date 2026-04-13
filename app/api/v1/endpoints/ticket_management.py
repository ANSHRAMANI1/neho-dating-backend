"""
Ticket Management Endpoints
"""

from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from typing import Dict, Any

from app.core.database import get_database
from app.services.ticket_service import TicketService
from app.schemas.ticket import (
    CreateTicketRequest,
    TicketResponse,
    GetTicketResponse,
    TicketDetails
)


router = APIRouter()


@router.post("/create", response_model=TicketResponse, status_code=status.HTTP_201_CREATED)
async def create_ticket(
    request: CreateTicketRequest,
    background_tasks: BackgroundTasks
):
    """
    Create a new support ticket
    
    This endpoint allows users to submit support tickets. A unique ticket ID is generated
    and a confirmation email is sent to the provided email address.
    
    **How it works:**
    1. Accepts email and ticket message
    2. Generates unique ticket ID (format: TKT-YYYYMMDD-XXXXXX)
    3. Stores ticket in database
    4. Sends confirmation email in background
    5. Returns ticket ID immediately
    
    **Request:**
    - `email`: User's email address (required)
    - `message`: Ticket message/description (required, 10-2000 characters)
    
    **Response:**
    - `ticket_id`: Unique ticket ID for reference
    - `email`: Email address where confirmation was sent
    - `message`: Success message
    
    **Email Notification:**
    - Sent in background (doesn't block response)
    - Contains ticket ID and message
    - Includes expected response time (24-48 hours)
    
    **Example:**
    ```json
    {
      "email": "user@example.com",
      "message": "I'm having trouble uploading my profile picture."
    }
    ```
    
    **Response:**
    ```json
    {
      "status_code": 201,
      "success": true,
      "message": "Support ticket created successfully. Confirmation email sent.",
      "ticket_id": "TKT-20250116-ABC123",
      "email": "user@example.com"
    }
    ```
    
    No authentication required - anyone can submit a ticket.
    """
    db = get_database()
    ticket_service = TicketService(db)
    
    # Create ticket
    success, message, ticket_id = await ticket_service.create_ticket(
        email=request.email,
        message=request.message
    )
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=message
        )
    
    # Send confirmation email in background
    background_tasks.add_task(
        ticket_service.send_ticket_confirmation_email,
        request.email,
        ticket_id,
        request.message
    )
    
    return TicketResponse(
        status_code=201,
        success=True,
        message="Support ticket created successfully. Confirmation email sent.",
        ticket_id=ticket_id,
        email=request.email
    )


@router.get("/{ticket_id}", response_model=GetTicketResponse)
async def get_ticket(ticket_id: str):
    """
    Get ticket details by ticket ID
    
    Retrieve the details of a specific support ticket using its ticket ID.
    
    **Parameters:**
    - `ticket_id`: Unique ticket ID (e.g., TKT-20250116-ABC123)
    
    **Response:**
    - Complete ticket details including status, message, timestamps, and admin response
    
    **Example:**
    ```
    GET /api/v1/ticket-management/TKT-20250116-ABC123
    ```
    
    No authentication required - anyone with the ticket ID can view it.
    """
    db = get_database()
    ticket_service = TicketService(db)
    
    # Get ticket
    ticket = await ticket_service.get_ticket_by_id(ticket_id)
    
    if not ticket:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ticket not found: {ticket_id}"
        )
    
    # Convert to response model
    ticket_details = TicketDetails(
        ticket_id=ticket["ticket_id"],
        email=ticket["email"],
        message=ticket["message"],
        status=ticket["status"],
        created_at=ticket["created_at"],
        updated_at=ticket.get("updated_at"),
        resolved_at=ticket.get("resolved_at"),
        admin_response=ticket.get("admin_response")
    )
    
    return GetTicketResponse(
        status_code=200,
        success=True,
        ticket=ticket_details
    )

