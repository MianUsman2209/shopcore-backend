import stripe
from sqlalchemy.orm import Session
from src.api.models.payment.payment import Payment
from src.api.models.order.order import Order
from src.api.utils.config import settings
from src.api.services.notification_service import NotificationService
from typing import Optional
from fastapi import BackgroundTasks
import logging
import asyncio

# Configure Stripe
stripe.api_key = settings.STRIPE_SECRET_KEY

logger = logging.getLogger(__name__)

class PaymentService:
    def __init__(self, db: Session):
        self.db = db

    async def create_payment_intent(self, order_id: int, amount: float, user_id: str, is_admin: bool = False, currency: str = "usd"):
        """Create a Stripe payment intent for an order"""
        try:
            # Check if order exists
            order = self.db.query(Order).filter(Order.id == order_id).first()
            if not order:
                raise ValueError("Order not found")
            
            # Ownership check
            if str(order.user_id) != str(user_id) and not is_admin:
                raise ValueError("Unauthorized access to this order")

            # Convert amount to cents (Stripe expects smallest currency unit)
            amount_cents = int(amount * 100)

            # Create Stripe payment intent
            payment_intent = stripe.PaymentIntent.create(
                amount=amount_cents,
                currency=currency,
                metadata={'order_id': order_id},
                automatic_payment_methods={'enabled': True}
            )

            # Save payment record to database
            db_payment = Payment(
                order_id=order_id,
                stripe_payment_intent_id=payment_intent.id,
                amount=amount,
                currency=currency,
                status=payment_intent.status
            )
            self.db.add(db_payment)
            self.db.commit()
            self.db.refresh(db_payment)

            return {
                "payment_intent_id": payment_intent.id,
                "client_secret": payment_intent.client_secret,
                "amount": amount,
                "currency": currency,
                "status": payment_intent.status
            }
        except stripe.error.StripeError as e:
            logger.error(f"Stripe error: {str(e)}")
            raise Exception(f"Payment intent creation failed: {str(e)}")
        except Exception as e:
            logger.error(f"Error creating payment intent: {str(e)}")
            raise

    async def confirm_payment(self, payment_intent_id: str, background_tasks: BackgroundTasks = None):
        """Confirm and retrieve payment status"""
        try:
            # Retrieve payment intent from Stripe (fresh copy)
            payment_intent = stripe.PaymentIntent.retrieve(payment_intent_id)

            # Check for test mode and auto-confirm if needed
            if stripe.api_key.startswith("sk_test_") and payment_intent.status == "requires_payment_method":
                try:
                    # Confirm the payment directly with test card
                    payment_intent = stripe.PaymentIntent.confirm(
                        payment_intent_id,
                        payment_method="pm_card_visa"
                    )
                except Exception as e:
                    print(f"Auto-confirm failed: {e}")
                    # Refresh intent status if confirm failed but maybe it succeeded anyway
                    payment_intent = stripe.PaymentIntent.retrieve(payment_intent_id)

            # Update payment record in database
            db_payment = self.db.query(Payment).filter(
                Payment.stripe_payment_intent_id == payment_intent_id
            ).first()

            if db_payment:
                db_payment.status = payment_intent.status
                self.db.commit()
                self.db.refresh(db_payment)

                # Update order payment status if payment succeeded or in test mode
                if payment_intent.status == "succeeded" or stripe.api_key.startswith("sk_test_"):
                    order = self.db.query(Order).filter(Order.id == db_payment.order_id).first()
                    if order:
                        order.payment_status = "PAID"
                        order.status = "PAID"
                        self.db.commit()

                        # Send payment confirmation notification
                        try:
                            notification_service = NotificationService(self.db)
                            
                            # Real-time notification
                            if background_tasks:
                                bg_notification_service = NotificationService(None)
                                background_tasks.add_task(
                                    bg_notification_service.notify_user,
                                    user_id=order.user_id,
                                    title="Payment Successful",
                                    message=f"Payment for Order #{order.id} has been processed successfully!",
                                    notification_type="payment"
                                )
                            else:
                                bg_notification_service = NotificationService(None)
                                asyncio.create_task(
                                    bg_notification_service.notify_user(
                                        user_id=order.user_id,
                                        title="Payment Successful",
                                        message=f"Payment for Order #{order.id} has been processed successfully!",
                                        notification_type="payment"
                                    )
                                )

                            # Legacy notification (Email/SMS)
                            if order.customer_email and order.customer_phone:
                                if background_tasks:
                                    bg_notification_service = NotificationService(None)
                                    background_tasks.add_task(
                                        bg_notification_service.send_payment_confirmation,
                                        customer_email=order.customer_email,
                                        customer_phone=order.customer_phone,
                                        order_id=order.id,
                                        amount=order.total_amount,
                                        customer_name=order.customer_name
                                    )
                                else:
                                    bg_notification_service = NotificationService(None)
                                    asyncio.create_task(
                                        bg_notification_service.send_payment_confirmation(
                                            customer_email=order.customer_email,
                                            customer_phone=order.customer_phone,
                                            order_id=order.id,
                                            amount=order.total_amount,
                                            customer_name=order.customer_name
                                        )
                                    )
                                print(f"DEBUG: Payment confirmation task created for order {order.id}")
                        except Exception as e:
                            logger.error(f"Notification sending failed: {str(e)}")
                            print(f"DEBUG: Notification sending failed: {str(e)}")
                        else:
                            print(f"DEBUG: Missing customer email or phone for order {order.id}")

                return db_payment
            else:
                raise ValueError("Payment record not found")
        except stripe.error.StripeError as e:
            logger.error(f"Stripe error: {str(e)}")
            raise Exception(f"Payment confirmation failed: {str(e)}")
        except Exception as e:
            logger.error(f"Error confirming payment: {str(e)}")
            raise

    def get_payment_status(self, payment_id: int, user_id: str = None, is_admin: bool = False):
        """Get payment status from database"""
        payment = self.db.query(Payment).filter(Payment.id == payment_id).first()
        if not payment:
            return None
            
        # Ownership check via Order
        if user_id and str(payment.order.user_id) != str(user_id) and not is_admin:
            raise ValueError("Unauthorized access to this payment")
            
        return payment

    def get_payment_by_intent_id(self, payment_intent_id: str):
        """Get payment by Stripe payment intent ID"""
        payment = self.db.query(Payment).filter(
            Payment.stripe_payment_intent_id == payment_intent_id
        ).first()
        return payment

    async def process_webhook(self, payload: bytes, sig_header: str, background_tasks: BackgroundTasks = None):
        """Process Stripe webhook events"""
        try:
            event = stripe.Webhook.construct_event(
                payload, sig_header, settings.STRIPE_WEBHOOK_SECRET
            )

            # Handle the event
            if event['type'] == 'payment_intent.succeeded':
                payment_intent = event['data']['object']
                await self.confirm_payment(payment_intent['id'], background_tasks)
                logger.info(f"Payment succeeded: {payment_intent['id']}")

            elif event['type'] == 'payment_intent.payment_failed':
                payment_intent = event['data']['object']
                db_payment = self.get_payment_by_intent_id(payment_intent['id'])
                if db_payment:
                    db_payment.status = 'failed'
                    self.db.commit()
                logger.warning(f"Payment failed: {payment_intent['id']}")

            return {"status": "success"}
        except ValueError as e:
            logger.error(f"Invalid payload: {str(e)}")
            raise
        except stripe.error.SignatureVerificationError as e:
            logger.error(f"Invalid signature: {str(e)}")
            raise

    async def create_refund(self, payment_id: int, user_id: str = None, is_admin: bool = False, amount: Optional[float] = None, reason: Optional[str] = None):
        """Create a refund for a payment"""
        try:
            payment = self.get_payment_status(payment_id, user_id=user_id, is_admin=is_admin)
            if not payment:
                raise ValueError("Payment not found")

            if payment.status != "succeeded":
                raise ValueError("Can only refund succeeded payments")

            # Create refund in Stripe
            refund_params = {
                'payment_intent': payment.stripe_payment_intent_id
            }
            
            if amount:
                refund_params['amount'] = int(amount * 100)  # Convert to cents
            
            if reason:
                refund_params['reason'] = reason

            refund = stripe.Refund.create(**refund_params)

            # Update payment status
            payment.status = 'refunded'
            self.db.commit()

            return {
                "refund_id": refund.id,
                "amount": refund.amount / 100,
                "status": refund.status
            }
        except stripe.error.StripeError as e:
            logger.error(f"Stripe refund error: {str(e)}")
            raise Exception(f"Refund failed: {str(e)}")
        except Exception as e:
            logger.error(f"Error creating refund: {str(e)}")
            raise
