from sqlalchemy import Column, Integer, String, Float, Text, Index, ForeignKey
from sqlalchemy.orm import relationship
from src.api.db.database import Base

class Product(Base):
    __tablename__ = "products"
    __table_args__ = (Index('ix_products_category_name', 'category', 'name'), )

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True, nullable=False)
    description = Column(Text, nullable=True)
    price = Column(Float, nullable=False)
    stock = Column(Integer, default=0)
    category = Column(String, index=True)
    image_path = Column(String, nullable=True)
    user_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)

    owner = relationship("User", back_populates="products", uselist=False)
    cart_items = relationship("CartItem", back_populates="product", cascade="all, delete-orphan")
    order_items = relationship("OrderItem", back_populates="product", cascade="all, delete-orphan")
