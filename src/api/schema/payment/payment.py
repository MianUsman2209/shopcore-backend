from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime

class PaymentIntentCreate(BaseModel):
    order_id: int
    amount: float = Field(..., gt=0, description="Amount in dollars")
    currency: str = Field(default="usd", description="Currency code")

class PaymentIntentResponse(BaseModel):
    payment_intent_id: str
    client_secret: str
    amount: float
    currency: str
    status: str

class PaymentConfirm(BaseModel):
    payment_intent_id: str

class PaymentResponse(BaseModel):
    id: int
    order_id: int
    stripe_payment_intent_id: str
    amount: float
    currency: str
    status: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class RefundCreate(BaseModel):
    payment_id: int
    amount: Optional[float] = None  # If None, full refund
    reason: Optional[str] = None
