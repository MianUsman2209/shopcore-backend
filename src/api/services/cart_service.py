from sqlalchemy.orm import Session
from sqlalchemy import cast, String
from src.api.models.cart.cart import CartItem
from src.api.models.product.product import Product
from src.api.schema.cart.cart import CartItemCreate, CartItemUpdate
from src.api.services.notification_service import NotificationService
from fastapi import HTTPException, BackgroundTasks
import asyncio

class CartService:
    def __init__(self, db: Session):
        self.db = db

    def get_cart(self, user_id: str):
        """Get cart items with product details"""
        # Explicitly cast user_id to string to avoid PostgreSQL type issues
        cart_items = self.db.query(CartItem).filter(
            cast(CartItem.user_id, String) == str(user_id)
        ).all()
        # Load product details for each cart item
        for item in cart_items:
            item.product = self.db.query(Product).filter(Product.id == item.product_id).first()
        return cart_items

    def get_item(self, item_id: int):
        return self.db.query(CartItem).filter(CartItem.id == item_id).first()

    async def add_to_cart(self, item: CartItemCreate, background_tasks: BackgroundTasks = None):
        # Validate product existence
        product = self.db.query(Product).filter(Product.id == item.product_id).first()
        if not product:
            raise HTTPException(status_code=404, detail=f"Product with id {item.product_id} not found")

        # Check stock availability - explicitly cast user_id to string
        existing_item = self.db.query(CartItem).filter(
            cast(CartItem.user_id, String) == str(item.user_id),
            CartItem.product_id == item.product_id
        ).first()

        total_quantity = (existing_item.quantity if existing_item else 0) + item.quantity
        if total_quantity > product.stock:
            raise HTTPException(
                status_code=400, 
                detail=f"Insufficient stock. Available: {product.stock}, Requested: {total_quantity}"
            )

        if existing_item:
            existing_item.quantity += item.quantity
            self.db.commit()
            self.db.refresh(existing_item)
            
            # Send notification
            await self._trigger_notification(str(item.user_id), "update", product.name, background_tasks)
            
            return existing_item
        
        try:
            db_item = CartItem(**item.model_dump())
            self.db.add(db_item)
            self.db.commit()
            print(f"DEBUG: Cart item refreshed: {db_item.id}")
            
            # Send notification
            await self._trigger_notification(str(item.user_id), "add", product.name, background_tasks)
            
            return db_item
        except Exception as e:
            print(f"Error adding to cart: {e}")
            self.db.rollback()
            raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")

    async def _trigger_notification(self, user_id: str, action: str, product_name: str = None, background_tasks: BackgroundTasks = None):
        """Helper to trigger notifications via BackgroundTasks or asyncio"""
        notification_service = NotificationService(self.db)
        if background_tasks:
            # Use a fresh session for background tasks to avoid session closed errors
            bg_notification_service = NotificationService(None)
            background_tasks.add_task(
                bg_notification_service.notify_cart_action,
                user_id=user_id,
                action=action,
                product_name=product_name
            )
        else:
            # If no background tasks, we await it since we are in an async context now
            # This uses the current session which is safe since we are awaiting completion
            await notification_service.notify_cart_action(
                user_id=user_id,
                action=action,
                product_name=product_name
            )

    async def update_cart_item(self, item_id: int, quantity: int, user_id: str = None, is_admin: bool = False, background_tasks: BackgroundTasks = None):
        db_item = self.get_item(item_id)
        if not db_item:
            return None
        
        # Verify ownership if user_id provided, unless admin
        if user_id and db_item.user_id != user_id and not is_admin:
            raise HTTPException(status_code=403, detail="You don't have permission to update this cart item")
        
        # Check stock availability
        product = self.db.query(Product).filter(Product.id == db_item.product_id).first()
        if not product:
            raise HTTPException(status_code=404, detail="Product not found")
        
        if quantity > product.stock:
            raise HTTPException(
                status_code=400,
                detail=f"Insufficient stock. Available: {product.stock}, Requested: {quantity}"
            )
        
        db_item.quantity = quantity
        self.db.commit()
        self.db.refresh(db_item)
        
        # Send notification
        await self._trigger_notification(str(db_item.user_id), "update", product.name, background_tasks)
        
        return db_item

    async def remove_from_cart(self, item_id: int, user_id: str = None, is_admin: bool = False, background_tasks: BackgroundTasks = None):
        db_item = self.get_item(item_id)
        if not db_item:
            return False
        
        # Verify ownership if user_id provided, unless admin
        if user_id and db_item.user_id != user_id and not is_admin:
            raise HTTPException(status_code=403, detail="You don't have permission to remove this cart item")
        
        self.db.delete(db_item)
        self.db.commit()
        
        # Send notification
        await self._trigger_notification(str(db_item.user_id), "remove", background_tasks=background_tasks)
        
        return True

    async def clear_user_cart(self, user_id: str, background_tasks: BackgroundTasks = None):
        # Explicitly cast user_id to string to avoid PostgreSQL type issues
        self.db.query(CartItem).filter(
            cast(CartItem.user_id, String) == str(user_id)
        ).delete()
        self.db.commit()
        
        # Send notification
        await self._trigger_notification(str(user_id), "clear", background_tasks=background_tasks)
        
        return True
