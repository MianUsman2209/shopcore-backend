from pydantic import BaseModel, EmailStr
from typing import Optional, List
from uuid import UUID
from src.api.schema.cart.cart import CartItemResponse
from src.api.schema.order.order import OrderResponse

class UserCreate(BaseModel):
    email: EmailStr
    password: str
    full_name: str
    user_id: Optional[str] = None

    model_config = {
        "json_schema_extra": {
            "example": {
                "email": "user@example.com",
                "password": "strong_password123",
                "full_name": "John Doe",
                "user_id": "optional-custom-id"
            }
        }
    }

class UserOut(BaseModel):
    id: str  # Changed from UUID to str to match User model
    email: EmailStr
    full_name: Optional[str] = None
    is_active: bool
    role: str = "user"
    cart_items: List[CartItemResponse] = []
    orders: List[OrderResponse] = []

    model_config = {
        "from_attributes": True
    }

class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    email: Optional[str] = None

class PasswordResetRequest(BaseModel):
    email: EmailStr

class PasswordReset(BaseModel):
    email: EmailStr
    otp: str
    new_password: str

class LoginRequest(BaseModel):
    email: EmailStr
    password: str
    otp: Optional[str] = None

class OTPRequest(BaseModel):
    email: EmailStr


class SignupResponse(BaseModel):
    message: str
    user: UserOut


class AuthResponse(BaseModel):
    access_token: str
    token_type: str
    user: UserOut

