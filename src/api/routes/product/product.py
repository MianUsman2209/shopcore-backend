from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form
from sqlalchemy.orm import Session
from typing import List, Optional
from src.api.db.database import get_db
from src.api.schema.product.product import ProductCreate, ProductUpdate, ProductResponse
from src.api.services.product_service import ProductService
from src.api.services.notification_service import NotificationService
from src.api.security.security import get_current_user
from src.api.models.user.user import User
import os
import uuid
from pathlib import Path

router = APIRouter(prefix="/products", tags=["Products"])

# Ensure uploads directory exists
UPLOAD_DIR = Path("uploads/products")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

@router.get("/", response_model=List[ProductResponse])
def read_products(
    skip: int = 0,
    limit: int = 100,
    category: Optional[str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user)
):
    service = ProductService(db)
    user_id = current_user.id if current_user else None
    is_admin = current_user.role == "admin" if current_user else False
    return service.list_products(skip, limit, category, min_price, max_price, search, user_id, is_admin=is_admin)

@router.get("/{product_id}", response_model=ProductResponse)
def read_product(product_id: int, db: Session = Depends(get_db)):
    service = ProductService(db)
    product = service.get_product(product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return product

@router.post("/", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
async def create_product(
    name: str = Form(...),
    description: str = Form(...),
    price: float = Form(...),
    stock: int = Form(...),
    category: str = Form(...),
    image: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Create a new product with optional image upload.
    All product fields are required except description and image.
    """
    # Only admin users can create products
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admin users can create products"
        )

    service = ProductService(db)
    
    # Handle image upload if provided
    image_path = None
    if image:
        # Validate file type
        allowed_types = ["image/jpeg", "image/jpg", "image/png"]
        if image.content_type not in allowed_types:
            raise HTTPException(status_code=400, detail="Invalid file type. Only JPEG and PNG are allowed.")
        
        # Validate file size (5MB max)
        file_content = await image.read()
        if len(file_content) > 5 * 1024 * 1024:  # 5MB
            raise HTTPException(status_code=400, detail="File size exceeds 5MB limit")
        
        # Generate unique filename
        file_ext = Path(image.filename).suffix
        unique_filename = f"{uuid.uuid4()}{file_ext}"
        file_path = UPLOAD_DIR / unique_filename
        
        # Save file
        with open(file_path, "wb") as f:
            f.write(file_content)
        
        # Set relative path for serving
        image_path = f"products/{unique_filename}"
    
    # Create product data
    product_data = ProductCreate(
        name=name,
        description=description,
        price=price,
        stock=stock,
        category=category,
        image_path=image_path
    )
    
    
    new_product = service.create_product(product_data, user_id=current_user.id)
    
    # Send real-time notification
    notification_service = NotificationService(db)
    await notification_service.notify_user(
        user_id=str(current_user.id),
        title="Product Created",
        message=f"Product '{new_product.name}' created successfully!",
        notification_type="success"
    )
    
    return new_product

@router.put("/{product_id}", response_model=ProductResponse)
async def update_product(
    product_id: int,
    name: Optional[str] = Form(None),
    description: Optional[str] = Form(None),
    price: Optional[float] = Form(None),
    stock: Optional[int] = Form(None),
    category: Optional[str] = Form(None),
    image: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    service = ProductService(db)
    existing_product = service.get_product(product_id)
    if not existing_product:
        raise HTTPException(status_code=404, detail="Product not found")
        
    if existing_product.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Not authorized to update this product")

    image_path = None
    if image:
        # Validate file type
        allowed_types = ["image/jpeg", "image/jpg", "image/png"]
        if image.content_type not in allowed_types:
            raise HTTPException(status_code=400, detail="Invalid file type. Only JPEG and PNG are allowed.")
        
        # Validate file size (5MB max)
        file_content = await image.read()
        if len(file_content) > 5 * 1024 * 1024:  # 5MB
            raise HTTPException(status_code=400, detail="File size exceeds 5MB limit")
        
        # Delete old image if exists
        if existing_product.image_path:
            old_path = Path("uploads") / existing_product.image_path
            if old_path.exists():
                try:
                    old_path.unlink()
                except Exception:
                    pass

        # Generate unique filename
        file_ext = Path(image.filename).suffix
        unique_filename = f"{uuid.uuid4()}{file_ext}"
        file_path = UPLOAD_DIR / unique_filename
        
        with open(file_path, "wb") as f:
            f.write(file_content)
        
        image_path = f"products/{unique_filename}"

    # Prepare update data
    update_data = {}
    if name is not None: update_data["name"] = name
    if description is not None: update_data["description"] = description
    if price is not None: update_data["price"] = price
    if stock is not None: update_data["stock"] = stock
    if category is not None: update_data["category"] = category
    if image_path is not None: update_data["image_path"] = image_path

    if not update_data:
        return existing_product

    product_update = ProductUpdate(**update_data)
    updated_product = service.update_product(product_id, product_update)
    
    # Send real-time notification
    notification_service = NotificationService(db)
    await notification_service.notify_user(
        user_id=str(current_user.id),
        title="Product Updated",
        message=f"Product '{updated_product.name}' updated successfully!",
        notification_type="success"
    )
    
    return updated_product

@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_product(
    product_id: int, 
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    service = ProductService(db)
    product = service.get_product(product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
        
    if product.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Not authorized to delete this product")

    # Delete associated image
    if product.image_path:
        file_path = Path("uploads") / product.image_path
        if file_path.exists():
            try:
                file_path.unlink()
            except Exception:
                pass

    if not service.delete_product(product_id):
        raise HTTPException(status_code=404, detail="Product not found")
        
    # Send real-time notification
    notification_service = NotificationService(db)
    await notification_service.notify_user(
        user_id=str(current_user.id),
        title="Product Deleted",
        message=f"Product '{product.name}' deleted successfully.",
        notification_type="info"
    )
    
    return None

@router.delete("/{product_id}/image", response_model=ProductResponse)
def delete_product_image(
    product_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    service = ProductService(db)
    product = service.get_product(product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
        
    if product.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Not authorized to manage this product's image")
    
    if product.image_path:
        file_path = Path("uploads") / product.image_path
        if file_path.exists():
            try:
                file_path.unlink()
            except Exception:
                pass
        
        # Update product to remove image path
        service.update_product(product_id, ProductUpdate(image_path=None))
        return service.get_product(product_id)
    
    return product
