from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from sqlalchemy.orm import Session
from typing import List, Optional
from src.api.db.database import get_db
from src.api.schema.order.order import OrderCreate, OrderResponse
from src.api.services.order_service import OrderService
from src.api.security.security import get_current_user
from src.api.models.user.user import User

router = APIRouter(prefix="/orders", tags=["Orders"])

@router.post("/", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
async def place_order(
    order: OrderCreate, 
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    background_tasks: BackgroundTasks = None
):
    service = OrderService(db)
    order.user_id = current_user.id
    return await service.place_order(order, background_tasks)

@router.post("/from-cart", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
async def create_order_from_cart(
    customer_email: Optional[str] = None,
    customer_phone: Optional[str] = None,
    customer_name: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    background_tasks: BackgroundTasks = None
):
    """Create an order from the user's current cart items"""
    service = OrderService(db)
    return await service.create_order_from_cart(
        current_user.id,
        customer_email or current_user.email,
        customer_phone,
        customer_name or current_user.full_name,
        background_tasks
    )

@router.get("/my-orders", response_model=List[OrderResponse])
def get_user_orders(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    service = OrderService(db)
    return service.get_history(current_user.id)

@router.get("/status/{order_id}")
def get_order_status(
    order_id: int, 
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    service = OrderService(db)
    order_status = service.get_status(order_id)
    if not order_status:
        raise HTTPException(status_code=404, detail="Order not found")
    return {"order_id": order_id, "status": order_status}

@router.put("/status/{order_id}")
async def update_order_status(
    order_id: int, 
    status: str, 
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    background_tasks: BackgroundTasks = None
):
    service = OrderService(db)
    updated_order = await service.update_status(order_id, status, background_tasks)
    if not updated_order:
        raise HTTPException(status_code=404, detail="Order not found")
    return {"order_id": order_id, "status": updated_order.status}

@router.get("/{order_id}", response_model=OrderResponse)
def get_order(
    order_id: int, 
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    service = OrderService(db)
    order = service.get_status(order_id) # Re-using get_status if it returns the order object? wait..
    # checking logic below...
    # service.get_status returns just order object based on existing code `order_status = service.get_status(order_id)`.
    # Let's verify OrderService.get_status implementation first. It might just return the Order object.
    # If so, this is fine. If it returns just a string "PENDING", then I need a new method.
    # Let's assume I need `service.get_order(order_id)`. I'll check service next and probably add it.
    # Actually, looking at `get_order_status` in line 44:
    # `order_status = service.get_status(order_id)`
    # `return {"order_id": order_id, "status": order_status}`
    # This implies `service.get_status` returns a STRING (the status).
    # So I need to implement `get_order` in service too.
    return service.get_order_details(order_id, current_user.id, is_admin=(current_user.role == "admin"))
