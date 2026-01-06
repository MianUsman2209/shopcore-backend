from sqlalchemy.orm import Session
from src.api.models.order.order import Order, OrderItem
from src.api.models.product.product import Product
from src.api.models.user.user import User
from src.api.schema.order.order import OrderCreate
from src.api.services.payment_service import PaymentService
from src.api.services.notification_service import NotificationService
from fastapi import HTTPException, BackgroundTasks
import asyncio
import logging

class OrderService:
    def __init__(self, db: Session):
        self.db = db

    async def place_order(self, order: OrderCreate, background_tasks: BackgroundTasks = None):
        # Validate user existence
        user = self.db.query(User).filter(User.id == order.user_id).first()
        if not user:
            raise HTTPException(status_code=404, detail=f"User with id {order.user_id} not found")

        # Validate product existence and check stock availability
        products_to_update = []
        for item in order.items:
            product = self.db.query(Product).filter(Product.id == item.product_id).first()
            if not product:
                raise HTTPException(status_code=404, detail=f"Product with id {item.product_id} not found")
            
            # Check stock availability
            if product.stock < item.quantity:
                raise HTTPException(
                    status_code=400,
                    detail=f"Insufficient stock for product '{product.name}'. Available: {product.stock}, Requested: {item.quantity}"
                )
            
            products_to_update.append((product, item.quantity))

        # Create order in database
        db_order = Order(
            user_id=order.user_id,
            total_amount=order.total_amount,
            status=order.status,
            customer_email=order.customer_email or user.email,
            customer_phone=order.customer_phone,
            customer_name=order.customer_name or user.full_name
        )
        self.db.add(db_order)
        self.db.commit()
        self.db.refresh(db_order)

        # Add order items and reserve stock
        for item in order.items:
            db_item = OrderItem(
                order_id=db_order.id,
                product_id=item.product_id,
                quantity=item.quantity,
                price=item.price
            )
            self.db.add(db_item)
            
            # Reserve stock (deduct from available stock)
            product = self.db.query(Product).filter(Product.id == item.product_id).first()
            product.stock -= item.quantity
        
        self.db.commit()
        self.db.refresh(db_order)
        
        # Reload order with items for proper serialization
        from sqlalchemy.orm import joinedload
        db_order = self.db.query(Order).options(joinedload(Order.items)).filter(Order.id == db_order.id).first()

        # Payment intent creation is now handled by the separate /payments/create-intent endpoint
        # to ensure the frontend gets the client_secret it needs.

        # Send order confirmation notification
        try:
            notification_service = NotificationService(self.db)
            # Real-time notification
            if background_tasks:
                bg_notification_service = NotificationService(None)
                background_tasks.add_task(
                    bg_notification_service.notify_user,
                    user_id=order.user_id,
                    title="Order Placed",
                    message=f"Order #{db_order.id} has been placed successfully!",
                    notification_type="order"
                )
            else:
                await notification_service.notify_user(
                    user_id=order.user_id,
                    title="Order Placed",
                    message=f"Order #{db_order.id} has been placed successfully!",
                    notification_type="order"
                )
            # Legacy notifications (Email/SMS)
            if order.customer_email and order.customer_phone:
                if background_tasks:
                    bg_notification_service = NotificationService(None)
                    background_tasks.add_task(
                        bg_notification_service.send_order_confirmation,
                        customer_email=order.customer_email,
                        customer_phone=order.customer_phone,
                        order_id=db_order.id,
                        total_amount=order.total_amount,
                        customer_name=order.customer_name
                    )
                else:
                    # Use a fresh session for non-awaited async task to avoid session closure
                    bg_notification_service = NotificationService(None)
                    asyncio.create_task(
                        bg_notification_service.send_order_confirmation(
                            customer_email=order.customer_email,
                            customer_phone=order.customer_phone,
                            order_id=db_order.id,
                            total_amount=order.total_amount,
                            customer_name=order.customer_name
                        )
                    )
        except Exception as e:
            print(f"Notification sending failed: {str(e)}")

        return db_order

    def get_history(self, user_id: str):
        from sqlalchemy.orm import joinedload
        orders = self.db.query(Order).options(joinedload(Order.items)).filter(Order.user_id == user_id).all()
        return orders
    
    async def create_order_from_cart(self, user_id: str, customer_email: str = None, customer_phone: str = None, customer_name: str = None, background_tasks: BackgroundTasks = None):
        """Create an order from user's cart items"""
        from src.api.models.cart.cart import CartItem
        
        # Get user's cart items - explicitly cast user_id to string
        from sqlalchemy import cast, String
        cart_items = self.db.query(CartItem).filter(
            cast(CartItem.user_id, String) == str(user_id)
        ).all()
        if not cart_items:
            raise HTTPException(status_code=400, detail="Cart is empty")
        
        # Get user
        user = self.db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        
        # Calculate total and validate stock
        total_amount = 0.0
        order_items_data = []
        
        for cart_item in cart_items:
            product = self.db.query(Product).filter(Product.id == cart_item.product_id).first()
            if not product:
                raise HTTPException(status_code=404, detail=f"Product with id {cart_item.product_id} not found")
            
            if product.stock < cart_item.quantity:
                raise HTTPException(
                    status_code=400,
                    detail=f"Insufficient stock for product '{product.name}'. Available: {product.stock}, In cart: {cart_item.quantity}"
                )
            
            item_total = product.price * cart_item.quantity
            total_amount += item_total
            
            order_items_data.append({
                'product_id': product.id,
                'quantity': cart_item.quantity,
                'price': product.price
            })
        
        # Create order
        db_order = Order(
            user_id=user_id,
            total_amount=total_amount,
            status="PENDING",
            customer_email=customer_email or user.email,
            customer_phone=customer_phone,
            customer_name=customer_name or user.full_name
        )
        self.db.add(db_order)
        self.db.commit()
        self.db.refresh(db_order)
        
        # Add order items and reserve stock
        for item_data in order_items_data:
            db_item = OrderItem(
                order_id=db_order.id,
                product_id=item_data['product_id'],
                quantity=item_data['quantity'],
                price=item_data['price']
            )
            self.db.add(db_item)
            
            # Reserve stock
            product = self.db.query(Product).filter(Product.id == item_data['product_id']).first()
            product.stock -= item_data['quantity']
        
        # Clear cart - explicitly cast user_id to string
        from sqlalchemy import cast, String
        self.db.query(CartItem).filter(
            cast(CartItem.user_id, String) == str(user_id)
        ).delete()
        
        self.db.commit()
        self.db.refresh(db_order)
        
        # Reload order with items for proper serialization
        from sqlalchemy.orm import joinedload
        db_order = self.db.query(Order).options(joinedload(Order.items)).filter(Order.id == db_order.id).first()
        
        # Payment intent creation is handled by the dedicated /payments/create-intent endpoint
        
        # Send order confirmation notification
        try:
            notification_service = NotificationService(self.db)
            # Real-time notification
            if background_tasks:
                bg_notification_service = NotificationService(None)
                background_tasks.add_task(
                    bg_notification_service.notify_user,
                    user_id=user_id,
                    title="Order Placed",
                    message=f"Order #{db_order.id} has been placed successfully from your cart!",
                    notification_type="order"
                )
            else:
                await notification_service.notify_user(
                    user_id=user_id,
                    title="Order Placed",
                    message=f"Order #{db_order.id} has been placed successfully from your cart!",
                    notification_type="order"
                )
            # Legacy notifications (Email/SMS)
            if db_order.customer_email and db_order.customer_phone:
                if background_tasks:
                    bg_notification_service = NotificationService(None)
                    background_tasks.add_task(
                        bg_notification_service.send_order_confirmation,
                        customer_email=db_order.customer_email,
                        customer_phone=db_order.customer_phone,
                        order_id=db_order.id,
                        total_amount=total_amount,
                        customer_name=db_order.customer_name
                    )
                else:
                    asyncio.create_task(
                        notification_service.send_order_confirmation(
                            customer_email=db_order.customer_email,
                            customer_phone=db_order.customer_phone,
                            order_id=db_order.id,
                            total_amount=total_amount,
                            customer_name=db_order.customer_name
                        )
                    )
        except Exception as e:
            print(f"Notification sending failed: {str(e)}")
        
        return db_order

    def get_order(self, order_id: int):
        from sqlalchemy.orm import joinedload
        return self.db.query(Order).options(joinedload(Order.items)).filter(Order.id == order_id).first()

    def get_status(self, order_id: int):
        order = self.get_order(order_id)
        return order.status if order else None

    async def update_status(self, order_id: int, status: str, background_tasks: BackgroundTasks = None):
        db_order = self.get_order(order_id)
        if db_order:
            old_status = db_order.status
            db_order.status = status
            self.db.commit()
            self.db.refresh(db_order)

            # Send notifications based on status change
            try:
                notification_service = NotificationService(self.db)
                
                # Real-time notification for status change
                if background_tasks:
                    bg_notification_service = NotificationService(None)
                    background_tasks.add_task(
                        bg_notification_service.notify_user,
                        user_id=db_order.user_id,
                        title=f"Order {status}",
                        message=f"Your order #{db_order.id} status has been updated to {status}.",
                        notification_type="order"
                    )
                else:
                    await notification_service.notify_user(
                        user_id=db_order.user_id,
                        title=f"Order {status}",
                        message=f"Your order #{db_order.id} status has been updated to {status}.",
                        notification_type="order"
                    )

                if db_order.customer_email and db_order.customer_phone:
                    if status == "PAID" and old_status != "PAID":
                        if background_tasks:
                            bg_notification_service = NotificationService(None)
                            background_tasks.add_task(
                                bg_notification_service.send_payment_confirmation,
                                customer_email=db_order.customer_email,
                                customer_phone=db_order.customer_phone,
                                order_id=db_order.id,
                                amount=db_order.total_amount,
                                customer_name=db_order.customer_name
                            )
                        else:
                            bg_notification_service = NotificationService(None)
                            asyncio.create_task(
                                bg_notification_service.send_payment_confirmation(
                                    customer_email=db_order.customer_email,
                                    customer_phone=db_order.customer_phone,
                                    order_id=db_order.id,
                                    amount=db_order.total_amount,
                                    customer_name=db_order.customer_name
                                )
                            )
                    elif status == "SHIPPED":
                        if background_tasks:
                            bg_notification_service = NotificationService(None)
                            background_tasks.add_task(
                                bg_notification_service.send_shipping_update,
                                customer_email=db_order.customer_email,
                                customer_phone=db_order.customer_phone,
                                order_id=db_order.id,
                                customer_name=db_order.customer_name
                            )
                        else:
                            asyncio.create_task(
                                notification_service.send_shipping_update(
                                    customer_email=db_order.customer_email,
                                    customer_phone=db_order.customer_phone,
                                    order_id=db_order.id,
                                    customer_name=db_order.customer_name
                                )
                            )
                    elif status == "DELIVERED":
                        if background_tasks:
                            bg_notification_service = NotificationService(None)
                            background_tasks.add_task(
                                bg_notification_service.send_delivery_confirmation,
                                customer_email=db_order.customer_email,
                                customer_phone=db_order.customer_phone,
                                order_id=db_order.id,
                                customer_name=db_order.customer_name
                            )
                        else:
                            asyncio.create_task(
                                notification_service.send_delivery_confirmation(
                                    customer_email=db_order.customer_email,
                                    customer_phone=db_order.customer_phone,
                                    order_id=db_order.id,
                                    customer_name=db_order.customer_name
                                )
                            )
                    elif status == "CANCELLED":
                        if background_tasks:
                            bg_notification_service = NotificationService(None)
                            background_tasks.add_task(
                                bg_notification_service.send_order_cancelled,
                                customer_email=db_order.customer_email,
                                customer_phone=db_order.customer_phone,
                                order_id=db_order.id,
                                customer_name=db_order.customer_name
                            )
                        else:
                            asyncio.create_task(
                                notification_service.send_order_cancelled(
                                    customer_email=db_order.customer_email,
                                    customer_phone=db_order.customer_phone,
                                    order_id=db_order.id,
                                    customer_name=db_order.customer_name
                                )
                            )
            except Exception as e:
                print(f"Notification sending failed: {str(e)}")
            return db_order
        return None


    def get_order_details(self, order_id: int, user_id: str, is_admin: bool = False):
        """Get full order details, ensuring the user owns the order, unless admin"""
        from sqlalchemy.orm import joinedload
        order = self.db.query(Order).options(joinedload(Order.items)).filter(Order.id == order_id).first()
        
        if not order:
            raise HTTPException(status_code=404, detail="Order not found")
        
        # Ensure user owns the order OR is an admin
        if str(order.user_id) != str(user_id) and not is_admin:
            raise HTTPException(status_code=403, detail="Not authorized to view this order")
            
        return order
