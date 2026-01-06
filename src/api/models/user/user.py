from sqlalchemy import Column, String, Boolean
import uuid
from sqlalchemy.orm import relationship
from src.api.db.database import Base

class User(Base):
    __tablename__ = "users"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=True)
    full_name = Column(String, nullable=True)
    is_active = Column(Boolean, default=True)
    is_oauth = Column(Boolean, default=False)
    is_verified = Column(Boolean, default=False)
    otp = Column(String, nullable=True)
    otp_expiry = Column(String, nullable=True)
    refresh_token = Column(String, nullable=True)
    role = Column(String, default="user", nullable=False)

    orders = relationship("Order", back_populates="user")
    cart_items = relationship("CartItem", back_populates="user")
    products = relationship("Product", back_populates="owner", uselist=True)
