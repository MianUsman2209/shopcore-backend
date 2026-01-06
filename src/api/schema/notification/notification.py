from pydantic import BaseModel
from typing import Optional

class SMSNotification(BaseModel):
    to_phone: str
    message: str

class EmailNotification(BaseModel):
    to_email: str
    subject: str
    body: str

class OrderNotification(BaseModel):
    customer_email: str
    customer_phone: str
    order_id: int
    customer_name: Optional[str] = None

class PaymentNotification(OrderNotification):
    amount: float

class ShippingNotification(OrderNotification):
    tracking_number: Optional[str] = None

class NotificationResponse(BaseModel):
    status: str
    message: str
    sms_sid: Optional[str] = None

from datetime import datetime

class NotificationBase(BaseModel):
    title: str
    message: str
    notification_type: str = "info"

class NotificationCreate(NotificationBase):
    user_id: str

class NotificationInDB(NotificationBase):
    id: str
    is_read: bool
    created_at: datetime

    class Config:
        from_attributes = True
