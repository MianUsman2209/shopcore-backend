import aiosmtplib
from email.message import EmailMessage
import logging
from src.api.utils.config import settings

class EmailService:
    @staticmethod
    async def send_email(subject: str, recipient: str, body: str):
        # For development/testing: print email instead of sending
        print(f"\n=== EMAIL NOTIFICATION ===")
        print(f"To: {recipient}")
        print(f"Subject: {subject}")
        print(f"Body:\n{body}")
        print("===========================\n")

        # Uncomment below for production SMTP sending
        message = EmailMessage()
        message["From"] = settings.SMTP_USER
        message["To"] = recipient
        message["Subject"] = subject
        message.set_content(body)

        try:
            await aiosmtplib.send(
                message,
                hostname=settings.SMTP_HOST,
                port=settings.SMTP_PORT,
                username=settings.SMTP_USER,
                password=settings.SMTP_PASSWORD,
                use_tls=True if settings.SMTP_PORT == 465 else False,
                start_tls=True if settings.SMTP_PORT == 587 else False,
            )
            print(f"DEBUG: Email successfully sent to {recipient}")
        except Exception as exc:
            logging.warning("Email send failed: %s", exc)
            print(f"DEBUG: Email send failed for {recipient}: {exc}")

    @staticmethod
    async def send_password_reset_email(recipient: str, token: str):
        subject = "Password Reset Request"
        body = f"Click the link to reset your password: http://localhost:8000/reset-password?token={token}"
        await EmailService.send_email(subject, recipient, body)

    @staticmethod
    async def send_welcome_email(recipient: str, full_name: str):
        subject = "Welcome to Our Platform!"
        body = f"Hello {full_name or recipient},\n\nWelcome to our platform! We are glad to have you."
        await EmailService.send_email(subject, recipient, body)

    @staticmethod
    async def send_verification_email(recipient: str, full_name: str, verification_link: str):
        subject = "Verify your email address"
        body = (
            f"Hello {full_name or recipient},\n\n"
            f"Please verify your email address by clicking the link below:\n"
            f"{verification_link}\n\n"
            f"If you did not create an account, you can safely ignore this email."
        )
        await EmailService.send_email(subject, recipient, body)

    @staticmethod
    async def send_otp_email(recipient: str, otp: str):
        subject = "Password Reset OTP"
        body = f"Your One-Time Password for password reset is: {otp}\n\nThis OTP will expire in 10 minutes."
        try:
            await EmailService.send_email(subject, recipient, body)
            print(f"DEBUG: OTP email task completed for {recipient}")
        except Exception as e:
            print(f"ERROR: Failed to send OTP email to {recipient}: {e}")
            logging.error(f"Failed to send OTP email to {recipient}: {e}")
