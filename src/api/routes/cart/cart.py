from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from sqlalchemy.orm import Session
from typing import List
from src.api.db.database import get_db
from src.api.schema.cart.cart import CartItemCreate, CartItemUpdate, CartItemResponse
from src.api.services.cart_service import CartService
from src.api.security.security import get_current_user
from src.api.models.user.user import User

router = APIRouter(prefix="/cart", tags=["Cart"])

@router.get("/", response_model=List[CartItemResponse])
def get_cart(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    service = CartService(db)
    return service.get_cart(current_user.id)

@router.post("/add", response_model=CartItemResponse)
async def add_to_cart(
    item: CartItemCreate, 
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    background_tasks: BackgroundTasks = None
):
    service = CartService(db)
    # Ensure item.user_id matches current_user.id or set it
    item.user_id = current_user.id
    return await service.add_to_cart(item, background_tasks)

@router.put("/update/{item_id}", response_model=CartItemResponse)
async def update_cart_item(
    item_id: int, 
    update_data: CartItemUpdate, 
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    background_tasks: BackgroundTasks = None
):
    service = CartService(db)
    updated_item = await service.update_cart_item(
        item_id, 
        update_data.quantity, 
        user_id=current_user.id,
        is_admin=(current_user.role == "admin"),
        background_tasks=background_tasks
    )
    if not updated_item:
        raise HTTPException(status_code=404, detail="Cart item not found")
    return updated_item

@router.delete("/remove/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_from_cart(
    item_id: int, 
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    background_tasks: BackgroundTasks = None
):
    service = CartService(db)
    if not await service.remove_from_cart(
        item_id, 
        user_id=current_user.id,
        is_admin=(current_user.role == "admin"),
        background_tasks=background_tasks
    ):
        raise HTTPException(status_code=404, detail="Cart item not found")
    return None

@router.delete("/clear", status_code=status.HTTP_204_NO_CONTENT)
async def clear_cart(
    db: Session = Depends(get_db), 
    current_user: User = Depends(get_current_user),
    background_tasks: BackgroundTasks = None
):
    service = CartService(db)
    await service.clear_user_cart(current_user.id, background_tasks)
    return None
