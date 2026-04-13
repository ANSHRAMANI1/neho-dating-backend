"""
Ticket Service for managing support tickets
"""
from motor.motor_asyncio import AsyncIOMotorDatabase
from datetime import datetime
from typing import Optional, Tuple
import random
import string

from app.models.ticket import TicketModel
from app.services.email_service import EmailService


class TicketService:
    """Service for managing support tickets"""
    
    def __init__(self, db: AsyncIOMotorDatabase):
        """
        Initialize ticket service
        
        Args:
            db: MongoDB database instance
        """
        self.db = db
        self.tickets_collection = db.tickets
        self.email_service = EmailService()
    
    def generate_ticket_id(self) -> str:
        """
        Generate a unique ticket ID
        
        Format: TKT-YYYYMMDD-XXXXXX
        Example: TKT-20250116-ABC123
        
        Returns:
            str: Unique ticket ID
        """
        date_str = datetime.utcnow().strftime("%Y%m%d")
        random_str = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
        return f"TKT-{date_str}-{random_str}"
    
    async def create_ticket(self, email: str, message: str) -> Tuple[bool, str, Optional[str]]:
        """
        Create a new support ticket
        
        Args:
            email: User's email address
            message: Ticket message/description
            
        Returns:
            Tuple[bool, str, Optional[str]]: (success, message, ticket_id)
        """
        try:
            # Generate unique ticket ID
            ticket_id = self.generate_ticket_id()
            
            # Ensure ticket ID is unique (very unlikely collision, but check anyway)
            existing_ticket = await self.tickets_collection.find_one({"ticket_id": ticket_id})
            while existing_ticket:
                ticket_id = self.generate_ticket_id()
                existing_ticket = await self.tickets_collection.find_one({"ticket_id": ticket_id})
            
            # Create ticket model
            ticket = TicketModel(
                ticket_id=ticket_id,
                email=email,
                message=message,
                status="open",
                priority="normal"
            )
            
            # Save to database
            ticket_dict = ticket.model_dump(by_alias=True, exclude={"id"})
            result = await self.tickets_collection.insert_one(ticket_dict)
            
            if result.inserted_id:
                print(f"✅ Ticket created successfully: {ticket_id} for {email}")
                return True, "Ticket created successfully", ticket_id
            else:
                print(f"❌ Failed to create ticket for {email}")
                return False, "Failed to create ticket", None
                
        except Exception as e:
            print(f"❌ Error creating ticket: {str(e)}")
            import traceback
            traceback.print_exc()
            return False, f"Error creating ticket: {str(e)}", None
    
    async def get_ticket_by_id(self, ticket_id: str) -> Optional[dict]:
        """
        Get ticket by ticket ID
        
        Args:
            ticket_id: Ticket ID
            
        Returns:
            Optional[dict]: Ticket data or None if not found
        """
        try:
            ticket = await self.tickets_collection.find_one({"ticket_id": ticket_id})
            return ticket
        except Exception as e:
            print(f"❌ Error getting ticket {ticket_id}: {str(e)}")
            return None
    
    async def get_tickets_by_email(self, email: str) -> list:
        """
        Get all tickets for a specific email
        
        Args:
            email: User's email address
            
        Returns:
            list: List of tickets
        """
        try:
            tickets = await self.tickets_collection.find({"email": email}).sort("created_at", -1).to_list(length=100)
            return tickets
        except Exception as e:
            print(f"❌ Error getting tickets for {email}: {str(e)}")
            return []
    
    async def send_ticket_confirmation_email(self, email: str, ticket_id: str, message: str) -> bool:
        """
        Send ticket confirmation email to user
        
        Args:
            email: User's email address
            ticket_id: Ticket ID
            message: Ticket message
            
        Returns:
            bool: True if email sent successfully
        """
        try:
            subject = f"Support Ticket Created - {ticket_id}"
            
            html_content = self._get_ticket_confirmation_template(ticket_id, message)
            text_content = f"""
Hi there,

Your support ticket has been created successfully!

Ticket ID: {ticket_id}
Status: Open

Your Message:
{message}

We've received your request and our support team will review it shortly. You'll receive a response via email within 24-48 hours.

You can reference this ticket ID ({ticket_id}) in any future correspondence.

Best regards,
Neho Dating App Support Team
            """
            
            return await self.email_service._send_email_ses(email, subject, html_content, text_content)
            
        except Exception as e:
            print(f"❌ Error sending ticket confirmation email: {str(e)}")
            return False

    def _get_ticket_confirmation_template(self, ticket_id: str, message: str) -> str:
        """Get HTML email template for ticket confirmation"""
        # Truncate message if too long for email
        display_message = message if len(message) <= 500 else message[:500] + "..."

        return f"""
        <!DOCTYPE html>
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
                .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
                .header {{ background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                          color: white; padding: 30px; text-align: center; border-radius: 10px 10px 0 0; }}
                .content {{ background: #f9f9f9; padding: 30px; border-radius: 0 0 10px 10px; }}
                .ticket-id {{ font-size: 24px; font-weight: bold; color: #667eea;
                            text-align: center; padding: 15px; background: white;
                            border-radius: 10px; margin: 20px 0; }}
                .message-box {{ background: white; padding: 20px; border-radius: 10px;
                               border-left: 4px solid #667eea; margin: 20px 0; }}
                .status-badge {{ display: inline-block; padding: 5px 15px; background: #28a745;
                                color: white; border-radius: 20px; font-size: 14px; }}
                .footer {{ text-align: center; margin-top: 20px; color: #666; font-size: 12px; }}
                ul {{ padding-left: 20px; }}
                li {{ margin: 10px 0; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h1>🎫 Support Ticket Created</h1>
                </div>
                <div class="content">
                    <h2>Hi there,</h2>
                    <p>Your support ticket has been created successfully!</p>

                    <div class="ticket-id">
                        Ticket ID: {ticket_id}
                    </div>

                    <p><strong>Status:</strong> <span class="status-badge">Open</span></p>

                    <div class="message-box">
                        <strong>Your Message:</strong>
                        <p>{display_message}</p>
                    </div>

                    <h3>What happens next?</h3>
                    <ul>
                        <li>Our support team will review your ticket</li>
                        <li>You'll receive a response via email within 24-48 hours</li>
                        <li>Keep this ticket ID for future reference: <strong>{ticket_id}</strong></li>
                    </ul>

                    <p>If you have any additional information to add, please reply to this email with your ticket ID.</p>

                    <p>Thank you for contacting Neho Dating App support!</p>

                    <p>Best regards,<br>Neho Support Team</p>
                </div>
                <div class="footer">
                    <p>&copy; 2025 Neho Dating App. All rights reserved.</p>
                </div>
            </div>
        </body>
        </html>
        """

