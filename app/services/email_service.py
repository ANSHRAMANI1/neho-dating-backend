import random
import string
import boto3
from botocore.exceptions import ClientError
from typing import Optional
from app.core.config import settings
from datetime import datetime, timedelta


class EmailService:
    """
    Email service for sending OTP and other emails using AWS SES API
    """

    def __init__(self, mock_mode: bool = False):
        """
        Initialize email service

        Args:
            mock_mode: If True, emails are printed to console instead of sent
        """
        self.mock_mode = mock_mode or not settings.EMAIL_ENABLED
        self.from_email = settings.SMTP_FROM_EMAIL
        self.from_name = settings.SMTP_FROM_NAME

        # Initialize AWS SES client
        if not self.mock_mode:
            self.ses_client = boto3.client(
                'ses',
                aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
                aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
                region_name=settings.AWS_REGION
            )
    
    def generate_otp(self, length: int = 4) -> str:
        """Generate a random OTP code"""
        return ''.join(random.choices(string.digits, k=length))

    def _send_email_ses(self, to_email: str, subject: str, html_content: str, text_content: str = None) -> bool:
        """
        Send email using AWS SES API

        Args:
            to_email: Recipient email address
            subject: Email subject
            html_content: HTML content of the email
            text_content: Plain text content (optional)

        Returns:
            bool: True if email sent successfully
        """
        try:
            # Prepare email body
            body = {}

            if text_content:
                body['Text'] = {'Data': text_content, 'Charset': 'UTF-8'}

            if html_content:
                body['Html'] = {'Data': html_content, 'Charset': 'UTF-8'}

            # Send email using SES API
            response = self.ses_client.send_email(
                Source=f"{self.from_name} <{self.from_email}>",
                Destination={
                    'ToAddresses': [to_email]
                },
                Message={
                    'Subject': {'Data': subject, 'Charset': 'UTF-8'},
                    'Body': body
                }
            )

            print(f"✅ Email sent successfully to {to_email} (MessageId: {response['MessageId']})")
            return True

        except ClientError as e:
            error_message = e.response.get('Error', {}).get('Message', str(e))
            print(f"❌ Error sending email to {to_email}: {error_message}")
            return False
        except Exception as e:
            print(f"❌ Error sending email to {to_email}: {str(e)}")
            return False
    
    async def send_otp_email(self, email: str, otp_code: str, purpose: str = "registration") -> bool:
        """
        Send OTP email to user

        Args:
            email: Recipient email address
            otp_code: OTP code to send
            purpose: Purpose of OTP (registration, password_reset, etc.)

        Returns:
            bool: True if email sent successfully
        """
        if self.mock_mode:
            # Mock implementation - just print to console
            purpose_text = {
                "registration": "registration",
                "password_reset": "password reset"
            }.get(purpose, purpose)

            print(f"\n{'='*50}")
            print(f"📧 MOCK EMAIL SERVICE")
            print(f"{'='*50}")
            print(f"To: {email}")
            print(f"Subject: Your Neho Dating App OTP Code")
            print(f"\nHi there,")
            print(f"\nYour OTP code for {purpose_text} is: {otp_code}")
            print(f"\nThis code will expire in 10 minutes.")
            print(f"\nIf you didn't request this code, please ignore this email.")
            print(f"\nBest regards,")
            print(f"Neho Dating App Team")
            print(f"{'='*50}\n")
            return True

        # Send real email via SMTP
        purpose_text = {
            "registration": "registration",
            "password_reset": "password reset"
        }.get(purpose, purpose)

        subject = f"Your Neho Dating App OTP Code - {purpose_text.title()}"
        html_content = self._get_otp_email_template(otp_code, purpose_text)
        text_content = f"""
Hi there,

Your OTP code for {purpose_text} is: {otp_code}

This code will expire in 10 minutes.

If you didn't request this code, please ignore this email.

Best regards,
Neho Dating App Team
        """

        return self._send_email_ses(email, subject, html_content, text_content)
    
    async def send_welcome_email(self, email: str, full_name: Optional[str] = None) -> bool:
        """Send welcome email to new user"""
        if self.mock_mode:
            print(f"\n{'='*50}")
            print(f"📧 MOCK EMAIL SERVICE - WELCOME")
            print(f"{'='*50}")
            print(f"To: {email}")
            print(f"Subject: Welcome to Neho Dating App!")
            print(f"\nHi {full_name or 'there'},")
            print(f"\nWelcome to Neho Dating App! 🎉")
            print(f"\nYour account has been successfully verified.")
            print(f"You can now start exploring and connecting with amazing people!")
            print(f"\nBest regards,")
            print(f"Neho Dating App Team")
            print(f"{'='*50}\n")
            return True

        # Send real email via SMTP
        subject = "Welcome to Neho Dating App! 🎉"
        html_content = self._get_welcome_email_template(full_name)
        text_content = f"""
Hi {full_name or 'there'},

Welcome to Neho Dating App! 🎉

Your account has been successfully verified.
You can now start exploring and connecting with amazing people!

Best regards,
Neho Dating App Team
        """

        return self._send_email_ses(email, subject, html_content, text_content)

    async def send_password_reset_success_email(self, email: str, full_name: Optional[str] = None) -> bool:
        """Send password reset success confirmation email"""
        if self.mock_mode:
            print(f"\n{'='*50}")
            print(f"📧 MOCK EMAIL SERVICE - PASSWORD RESET SUCCESS")
            print(f"{'='*50}")
            print(f"To: {email}")
            print(f"Subject: Password Reset Successful - Neho Dating App")
            print(f"\nHi {full_name or 'there'},")
            print(f"\nYour password has been successfully reset.")
            print(f"\nIf you didn't make this change, please contact our support team immediately.")
            print(f"\nBest regards,")
            print(f"Neho Dating App Team")
            print(f"{'='*50}\n")
            return True

        # Send real email via SMTP
        subject = "Password Reset Successful - Neho Dating App"
        html_content = self._get_password_reset_success_template(full_name)
        text_content = f"""
Hi {full_name or 'there'},

Your password has been successfully reset.

If you didn't make this change, please contact our support team immediately.

Best regards,
Neho Dating App Team
        """

        return self._send_email_ses(email, subject, html_content, text_content)
    
    def _get_otp_email_template(self, otp_code: str, purpose: str) -> str:
        """Get HTML email template for OTP"""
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
                .otp-code {{ font-size: 32px; font-weight: bold; color: #667eea;
                            text-align: center; padding: 20px; background: white;
                            border-radius: 10px; margin: 20px 0; letter-spacing: 5px; }}
                .footer {{ text-align: center; margin-top: 20px; color: #666; font-size: 12px; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h1>Neho Dating App</h1>
                </div>
                <div class="content">
                    <h2>Your OTP Code</h2>
                    <p>You requested an OTP code for {purpose}.</p>
                    <div class="otp-code">{otp_code}</div>
                    <p>This code will expire in 10 minutes.</p>
                    <p>If you didn't request this code, please ignore this email.</p>
                </div>
                <div class="footer">
                    <p>&copy; 2025 Neho Dating App. All rights reserved.</p>
                </div>
            </div>
        </body>
        </html>
        """

    def _get_welcome_email_template(self, full_name: Optional[str] = None) -> str:
        """Get HTML email template for welcome email"""
        name = full_name or "there"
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
                .footer {{ text-align: center; margin-top: 20px; color: #666; font-size: 12px; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h1>🎉 Welcome to Neho!</h1>
                </div>
                <div class="content">
                    <h2>Hi {name},</h2>
                    <p>Welcome to Neho Dating App! We're excited to have you join our community.</p>
                    <p>Your account has been successfully verified and you're all set to start your journey.</p>
                    <p>You can now:</p>
                    <ul>
                        <li>Complete your profile</li>
                        <li>Explore and connect with amazing people</li>
                        <li>Start meaningful conversations</li>
                    </ul>
                    <p>Best regards,<br>The Neho Team</p>
                </div>
                <div class="footer">
                    <p>&copy; 2025 Neho Dating App. All rights reserved.</p>
                </div>
            </div>
        </body>
        </html>
        """

    def _get_password_reset_success_template(self, full_name: Optional[str] = None) -> str:
        """Get HTML email template for password reset success"""
        name = full_name or "there"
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
                .alert {{ background: #fff3cd; border-left: 4px solid #ffc107; padding: 15px; margin: 20px 0; }}
                .footer {{ text-align: center; margin-top: 20px; color: #666; font-size: 12px; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h1>Password Reset Successful</h1>
                </div>
                <div class="content">
                    <h2>Hi {name},</h2>
                    <p>Your password has been successfully reset.</p>
                    <div class="alert">
                        <strong>⚠️ Security Notice:</strong><br>
                        If you didn't make this change, please contact our support team immediately.
                    </div>
                    <p>You can now log in with your new password.</p>
                    <p>Best regards,<br>The Neho Team</p>
                </div>
                <div class="footer">
                    <p>&copy; 2025 Neho Dating App. All rights reserved.</p>
                </div>
            </div>
        </body>
        </html>
        """

