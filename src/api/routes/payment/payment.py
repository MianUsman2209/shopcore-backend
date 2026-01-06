from fastapi import APIRouter, Depends, HTTPException, status, Request, Header, BackgroundTasks
from sqlalchemy.orm import Session
from typing import Optional
from src.api.db.database import get_db
from src.api.schema.payment.payment import (
    PaymentIntentCreate, 
    PaymentIntentResponse, 
    PaymentConfirm, 
    PaymentResponse,
    RefundCreate
)
from src.api.services.payment_service import PaymentService
from src.api.security.security import get_current_user
from src.api.models.user.user import User
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/payments", tags=["Payments"])

@router.get("/config")
def get_payment_config():
    print("DEBUG: get_payment_config called")
    """
    Get Stripe configuration (publishable key).
    This endpoint is public and does not require authentication
    since publishable keys are safe to expose.
    """
    from src.api.utils.config import settings
    publishable_key = settings.STRIPE_PUBLISHABLE_KEY
    if not publishable_key or publishable_key.strip() == "":
        from fastapi import HTTPException, status
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Stripe publishable key is not configured"
        )
    return {"publishableKey": publishable_key}

@router.post("/create-intent", response_model=PaymentIntentResponse, status_code=status.HTTP_201_CREATED)
async def create_payment_intent(
    payment_data: PaymentIntentCreate, 
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Create a Stripe payment intent for an order"""
    try:
        service = PaymentService(db)
        return await service.create_payment_intent(
            order_id=payment_data.order_id,
            amount=payment_data.amount,
            user_id=current_user.id,
            is_admin=(current_user.role == "admin"),
            currency=payment_data.currency
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Error creating payment intent: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Payment intent creation failed: {str(e)}")

@router.post("/confirm", response_model=PaymentResponse)
async def confirm_payment(
    payment_confirm: PaymentConfirm,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    background_tasks: BackgroundTasks = None
):
    """Confirm a payment and update order status"""
    service = PaymentService(db)
    payment = await service.confirm_payment(payment_confirm.payment_intent_id, background_tasks)
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")
    return payment

@router.get("/payment/{payment_id}", response_model=PaymentResponse)
def get_payment(
    payment_id: int, 
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Get payment details by ID"""
    try:
        service = PaymentService(db)
        payment = service.get_payment_status(
            payment_id, 
            user_id=current_user.id,
            is_admin=(current_user.role == "admin")
        )
        if not payment:
            raise HTTPException(status_code=404, detail="Payment not found")
        return payment
    except ValueError as e:
        raise HTTPException(status_code=403, detail=str(e))

import stripe

@router.post("/webhook")
async def stripe_webhook(
    request: Request,
    stripe_signature: Optional[str] = Header(None, alias="stripe-signature"),
    db: Session = Depends(get_db),
    background_tasks: BackgroundTasks = None
):
    """Handle Stripe webhook events"""
    try:
        payload = await request.body()
        service = PaymentService(db)
        
        if not stripe_signature:
            raise HTTPException(status_code=400, detail="Missing stripe-signature header")
        
        result = await service.process_webhook(payload, stripe_signature, background_tasks)
        return result
    except ValueError as e:
        logger.error(f"Webhook error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))
    except stripe.error.SignatureVerificationError as e:
        logger.error(f"Invalid signature: {str(e)}")
        raise HTTPException(status_code=400, detail=f"Invalid signature: {str(e)}")
    except Exception as e:
        logger.error(f"Webhook processing error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/refund")
async def create_refund(
    refund_data: RefundCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Create a refund for a payment"""
    try:
        service = PaymentService(db)
        result = await service.create_refund(
            payment_id=refund_data.payment_id,
            user_id=current_user.id,
            is_admin=(current_user.role == "admin"),
            amount=refund_data.amount,
            reason=refund_data.reason
        )
        return result
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Error creating refund: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Refund failed: {str(e)}")
