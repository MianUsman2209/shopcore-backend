from pydantic import BaseModel
from typing import Optional

class ProductBase(BaseModel):
    name: str
    description: Optional[str] = None
    price: float
    stock: int
    category: Optional[str] = None
    image_path: Optional[str] = None

class ProductCreate(ProductBase):
    user_id: Optional[str] = None

class ProductUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    price: Optional[float] = None
    stock: Optional[int] = None
    category: Optional[str] = None
    image_path: Optional[str] = None
    user_id: Optional[str] = None

class ProductResponse(ProductBase):
    id: int
    user_id: str

    model_config = {
        "from_attributes": True
    }
