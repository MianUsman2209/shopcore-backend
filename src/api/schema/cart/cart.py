from pydantic import BaseModel
from typing import Optional

class CartItemBase(BaseModel):
    user_id: Optional[str] = None
    product_id: int
    quantity: int

class CartItemCreate(CartItemBase):
    pass

class CartItemUpdate(BaseModel):
    quantity: int

class ProductInfo(BaseModel):
    id: int
    name: str
    price: float
    image_path: Optional[str] = None
    
    model_config = {
        "from_attributes": True
    }

class CartItemResponse(CartItemBase):
    id: int
    product: Optional[ProductInfo] = None  # Product details will be populated

    model_config = {
        "from_attributes": True
    }
