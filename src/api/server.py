from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
import traceback
from fastapi.staticfiles import StaticFiles
from src.api.routes.order import order
from src.api.routes.product import product
from src.api.routes.user import user
from src.api.routes.payment import payment
from src.api.routes.notification import notification
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware
from src.api.db.database import Base, engine
from src.api.utils.config import settings
from src.api.models import User, Product, Order, OrderItem, CartItem, Payment, Notification
from src.api.routes.cart import cart
from pathlib import Path
import os

# Ensure tables exist
Base.metadata.create_all(bind=engine)

# Ensure uploads directory exists
UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

app = FastAPI(
    title="Scalable E-Commerce Platform",
    version="1.0.0"
)

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    print(f"DEBUG: GLOBAL EXCEPTION CAUGHT: {exc}")
    traceback.print_exc()
    return JSONResponse(
        status_code=500,
        content={"message": str(exc), "traceback": traceback.format_exc()},
    )

# Middleware
app.add_middleware(SessionMiddleware, secret_key=settings.SECRET_KEY)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins for development
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static file serving for product images
if os.path.exists("uploads"):
    app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")

# Include Routers
app.include_router(user.router, prefix="/api/v1")
app.include_router(product.router, prefix="/api/v1")
app.include_router(cart.router, prefix="/api/v1")
app.include_router(order.router, prefix="/api/v1")
app.include_router(payment.router, prefix="/api/v1")
from src.api.routes.admin import admin
app.include_router(admin.router, prefix="/api/v1")
app.include_router(notification.router, prefix="/api/v1")

@app.get("/")
def read_root():
    return {
        "message": "Welcome to Scalable E-Commerce Platform API",
        "documentation": "/docs"
    }

main = app