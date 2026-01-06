from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime

class OrderItemBase(BaseModel):
    product_id: int
    quantity: int
    price: float

class OrderItemCreate(OrderItemBase):
    pass

class OrderItemResponse(OrderItemBase):
    id: int
    
    model_config = {
        "from_attributes": True
    }

class OrderBase(BaseModel):
    user_id: Optional[str] = None
    total_amount: float
    status: str = "PENDING"

class OrderCreate(BaseModel):
    user_id: Optional[str] = None
    items: List[OrderItemCreate]
    total_amount: float
    status: str = "PENDING"
    customer_email: Optional[str] = None
    customer_phone: Optional[str] = None
    customer_name: Optional[str] = None

class OrderResponse(BaseModel):
    id: int
    user_id: str
    total_amount: float
    status: str
    payment_status: str
    payment_intent_id: Optional[str] = None
    customer_email: Optional[str] = None
    customer_phone: Optional[str] = None
    customer_name: Optional[str] = None
    created_at: datetime
    items: List[OrderItemResponse]

    class Config:
        from_attributes = True
