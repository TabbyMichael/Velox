from typing import Optional, Dict, Any
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from app.core.config import settings


class EmailService:
    """Email service for sending notifications"""
    
    @staticmethod
    def send_order_confirmation(
        customer_email: str,
        order_number: str,
        order_details: Dict[str, Any]
    ) -> bool:
        """Send order confirmation email"""
        try:
            if not settings.SMTP_HOST:
                print(f"Email service not configured. Would send to {customer_email}")
                print(f"Order confirmation for {order_number}")
                return True
            
            subject = f"Order Confirmation - {order_number}"
            body = EmailService._generate_order_confirmation_body(order_number, order_details)
            
            return EmailService._send_email(customer_email, subject, body)
        except Exception as e:
            print(f"Failed to send order confirmation: {e}")
            return False
    
    @staticmethod
    def send_password_reset(
        customer_email: str,
        reset_token: str
    ) -> bool:
        """Send password reset email"""
        try:
            if not settings.SMTP_HOST:
                print(f"Email service not configured. Would send password reset to {customer_email}")
                return True
            
            subject = "Password Reset Request"
            body = EmailService._generate_password_reset_body(reset_token)
            
            return EmailService._send_email(customer_email, subject, body)
        except Exception as e:
            print(f"Failed to send password reset: {e}")
            return False
    
    @staticmethod
    def send_age_verification_notice(
        customer_email: str,
        verification_status: str
    ) -> bool:
        """Send age verification status email"""
        try:
            if not settings.SMTP_HOST:
                print(f"Email service not configured. Would send age verification notice to {customer_email}")
                return True
            
            subject = "Age Verification Status"
            body = EmailService._generate_age_verification_body(verification_status)
            
            return EmailService._send_email(customer_email, subject, body)
        except Exception as e:
            print(f"Failed to send age verification notice: {e}")
            return False
    
    @staticmethod
    def _send_email(to_email: str, subject: str, body: str) -> bool:
        """Send email using SMTP"""
        try:
            msg = MIMEMultipart()
            msg['From'] = settings.SMTP_USER
            msg['To'] = to_email
            msg['Subject'] = subject
            
            msg.attach(MIMEText(body, 'html'))
            
            server = smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT)
            server.starttls()
            server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.send_message(msg)
            server.quit()
            
            return True
        except Exception as e:
            print(f"SMTP error: {e}")
            return False
    
    @staticmethod
    def _generate_order_confirmation_body(order_number: str, order_details: Dict[str, Any]) -> str:
        """Generate HTML email body for order confirmation"""
        return f"""
        <html>
            <body>
                <h2>Order Confirmation - {order_number}</h2>
                <p>Thank you for your order!</p>
                <p>Total: ${order_details.get('total_amount', '0.00')}</p>
                <p>We'll send you updates when your order status changes.</p>
                <br>
                <p>Best regards,<br>Smoke Shop Team</p>
            </body>
        </html>
        """
    
    @staticmethod
    def _generate_password_reset_body(reset_token: str) -> str:
        """Generate HTML email body for password reset"""
        reset_url = f"http://localhost:3000/reset-password?token={reset_token}"
        
        return f"""
        <html>
            <body>
                <h2>Password Reset Request</h2>
                <p>Click the link below to reset your password:</p>
                <a href="{reset_url}">Reset Password</a>
                <p>This link will expire in 1 hour.</p>
                <br>
                <p>If you didn't request this, please ignore this email.</p>
            </body>
        </html>
        """
    
    @staticmethod
    def _generate_age_verification_body(verification_status: str) -> str:
        """Generate HTML email body for age verification"""
        if verification_status == "approved":
            return """
            <html>
                <body>
                    <h2>Age Verification Approved</h2>
                    <p>Your age has been successfully verified!</p>
                    <p>You now have full access to our products.</p>
                    <br>
                    <p>Best regards,<br>Smoke Shop Team</p>
                </body>
            </html>
            """
        else:
            return """
            <html>
                <body>
                    <h2>Age Verification Required</h2>
                    <p>We need to verify your age before you can access certain products.</p>
                    <p>Please visit your account to complete the verification process.</p>
                    <br>
                    <p>Best regards,<br>Smoke Shop Team</p>
                </body>
            </html>
            """
