from twilio.rest import Client
from src.api.utils.config import settings
from src.api.services.email_service import EmailService
from src.api.models.notification.notification import Notification
from src.api.utils.websocket_manager import manager
from src.api.db.database import SessionLocal
from sqlalchemy.orm import Session
import logging

logger = logging.getLogger(__name__)

class NotificationService:
    def __init__(self, db: Session = None):
        self.db = db
        # Initialize Twilio client
        self.twilio_client = Client(
            settings.TWILIO_ACCOUNT_SID,
            settings.TWILIO_AUTH_TOKEN
        )
        self.from_phone = settings.TWILIO_PHONE_NUMBER

    async def notify_user(self, user_id: str, title: str, message: str, notification_type: str = "info"):
        """Save notification to DB and push via WebSocket if online"""
        
        # Use existing session or create a new one if needed
        db = self.db
        own_session = False
        
        if db is None:
            db = SessionLocal()
            own_session = True
        
        try:
            db_notification = Notification(
                user_id=user_id,
                title=title,
                message=message,
                notification_type=notification_type
            )
            db.add(db_notification)
            db.commit()
            db.refresh(db_notification)

            # Prepare real-time payload
            payload = {
                "id": db_notification.id,
                "title": title,
                "message": message,
                "type": notification_type,
                "created_at": str(db_notification.created_at)
            }
            
            # Push via WebSocket
            await manager.send_personal_message(payload, user_id)
            return db_notification
        except Exception as ex:
            db.rollback()
            raise ex
        finally:
            if own_session:
                db.close()

    def send_sms(self, to_phone: str, message: str):
        """Send SMS via Twilio"""
        if not to_phone:
            logger.warning("No phone number provided for SMS")
            raise ValueError("No phone number provided")

        message_response = self.twilio_client.messages.create(
            body=message,
            from_=self.from_phone,
            to=to_phone
        )
        logger.info(f"SMS sent successfully to {to_phone}: {message_response.sid}")
        return message_response.sid

    async def send_order_confirmation(
        self, 
        customer_email: str, 
        customer_phone: str, 
        order_id: int, 
        total_amount: float,
        customer_name: str = None
    ):
        """Send order confirmation via Email and SMS"""
        # Send Email
        subject = "Order Confirmation"
        email_body = f"""
Hello {customer_name or 'Customer'},

Thank you for your order!

Order Details:
- Order ID: #{order_id}
- Total Amount: ${total_amount:.2f}
- Status: Pending Payment

We will notify you once your payment is confirmed.

Best regards,
E-Commerce Platform Team
        """
        await EmailService.send_email(subject, customer_email, email_body)

        # Send SMS
        sms_message = f"Order #{order_id} confirmed! Total: ${total_amount:.2f}. We'll notify you once payment is processed. Thank you!"
        self.send_sms(customer_phone, sms_message)

    async def send_payment_confirmation(
        self, 
        customer_email: str, 
        customer_phone: str, 
        order_id: int, 
        amount: float,
        customer_name: str = None
    ):
        """Send payment confirmation via Email and SMS"""
        # Send Email
        subject = "Payment Confirmed"
        email_body = f"""
Hello {customer_name or 'Customer'},

Your payment has been successfully processed!

Payment Details:
- Order ID: #{order_id}
- Amount Paid: ${amount:.2f}
- Status: Paid

Your order is now being prepared for shipment.

Best regards,
E-Commerce Platform Team
        """
        await EmailService.send_email(subject, customer_email, email_body)

        # Send SMS
        sms_message = f"Payment confirmed for Order #{order_id}! Amount: ${amount:.2f}. Your order is being prepared for shipment."
        self.send_sms(customer_phone, sms_message)

    async def send_shipping_update(
        self, 
        customer_email: str, 
        customer_phone: str, 
        order_id: int,
        tracking_number: str = None,
        customer_name: str = None
    ):
        """Send shipping notification via Email and SMS"""
        # Send Email
        subject = "Your Order Has Shipped!"
        tracking_info = f"\nTracking Number: {tracking_number}" if tracking_number else ""
        email_body = f"""
Hello {customer_name or 'Customer'},

Great news! Your order has been shipped.

Shipping Details:
- Order ID: #{order_id}
- Status: Shipped{tracking_info}

Your package is on its way!

Best regards,
E-Commerce Platform Team
        """
        await EmailService.send_email(subject, customer_email, email_body)

        # Send SMS
        tracking_text = f" Tracking: {tracking_number}" if tracking_number else ""
        sms_message = f"Order #{order_id} has shipped!{tracking_text} Your package is on its way."
        self.send_sms(customer_phone, sms_message)

    async def send_delivery_confirmation(
        self, 
        customer_email: str, 
        customer_phone: str, 
        order_id: int,
        customer_name: str = None
    ):
        """Send delivery confirmation via Email and SMS"""
        # Send Email
        subject = "Order Delivered!"
        email_body = f"""
Hello {customer_name or 'Customer'},

Your order has been delivered!

Order Details:
- Order ID: #{order_id}
- Status: Delivered

We hope you enjoy your purchase! If you have any questions or concerns, please don't hesitate to contact us.

Thank you for shopping with us!

Best regards,
E-Commerce Platform Team
        """
        await EmailService.send_email(subject, customer_email, email_body)

        # Send SMS
        sms_message = f"Order #{order_id} has been delivered! Thank you for shopping with us. Enjoy your purchase!"
        self.send_sms(customer_phone, sms_message)

    async def send_order_cancelled(
        self, 
        customer_email: str, 
        customer_phone: str, 
        order_id: int,
        reason: str = None,
        customer_name: str = None
    ):
        """Send order cancellation notification via Email and SMS"""
        # Send Email
        subject = "Order Cancelled"
        reason_text = f"\nReason: {reason}" if reason else ""
        email_body = f"""
Hello {customer_name or 'Customer'},

Your order has been cancelled.

Order Details:
- Order ID: #{order_id}
- Status: Cancelled{reason_text}

If you have any questions, please contact our support team.

Best regards,
E-Commerce Platform Team
        """
        await EmailService.send_email(subject, customer_email, email_body)

        # Send SMS
        sms_message = f"Order #{order_id} has been cancelled. If you have questions, please contact support."
        self.send_sms(customer_phone, sms_message)

    async def notify_cart_action(self, user_id: str, action: str, product_name: str = None):
        """Send a notification for cart actions"""
        title = "Cart Updated"
        if action == "add":
            message = f"Added '{product_name}' to your cart."
            title = "Item Added to Cart"
        elif action == "update":
            message = f"Updated quantity for '{product_name}' in your cart."
        elif action == "remove":
            message = f"Removed item from your cart."
            title = "Item Removed"
        elif action == "clear":
            message = "Your shopping cart has been cleared."
            title = "Cart Cleared"
        else:
            message = "Your cart has been updated."

        await self.notify_user(
            user_id=user_id,
            title=title,
            message=message,
            notification_type="cart"
        )
