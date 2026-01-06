from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from src.api.db.database import get_db
from src.api.security.security import RoleChecker
from src.api.models.user.user import User
from src.api.schema.user.user import UserOut
from src.api.models.product.product import Product
from src.api.models.order.order import Order

router = APIRouter(prefix="/admin", tags=["Admin"])

# Admin Only Dependency
admin_only = Depends(RoleChecker(["admin"]))

@router.get("/users", response_model=List[UserOut], dependencies=[admin_only])
def list_users(db: Session = Depends(get_db)):
    """List all users in the system (Admin only)"""
    return db.query(User).all()

@router.put("/users/{user_id}/role", response_model=UserOut, dependencies=[admin_only])
def update_user_role(user_id: str, role: str, db: Session = Depends(get_db)):
    """Update a user's role (Admin only)"""
    if role not in ["admin", "user"]:
        raise HTTPException(status_code=400, detail="Invalid role. Must be 'admin' or 'user'")
    
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    user.role = role
    db.commit()
    db.refresh(user)
    return user

@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[admin_only])
def delete_user(user_id: str, db: Session = Depends(get_db)):
    """Delete a user (Admin only)"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    db.delete(user)
    db.commit()
    return None

@router.get("/stats", dependencies=[admin_only])
def get_platform_stats(db: Session = Depends(get_db)):
    """Get high-level platform statistics (Admin only)"""
    user_count = db.query(User).count()
    product_count = db.query(Product).count()
    order_count = db.query(Order).count()
    total_revenue = db.query(Order).with_entities(Order.total_amount).all()
    revenue = sum([r[0] for r in total_revenue]) if total_revenue else 0
    
    return {
        "users": user_count,
        "products": product_count,
        "orders": order_count,
        "revenue": revenue
    }
