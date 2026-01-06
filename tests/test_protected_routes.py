from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from src.api.server import app
from src.api.db.database import Base, get_db
from src.api.models.user.user import User
from src.api.security.security import create_access_token

SQLALCHEMY_DATABASE_URL = "sqlite:///./test_protected.db"

engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def override_get_db():
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()

app.dependency_overrides[get_db] = override_get_db

client = TestClient(app)

@pytest.fixture(autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    # Create a test user
    db = TestingSessionLocal()
    user = User(email="protected@example.com", hashed_password="hashed_password", full_name="Protected User", is_verified=True)
    db.add(user)
    db.commit()
    db.close()
    yield
    Base.metadata.drop_all(bind=engine)

def test_protected_product_route_unauthorized():
    response = client.post("/api/v1/products/", json={"name": "Test", "description": "Test", "price": 10.0, "stock": 100})
    assert response.status_code == 401

def test_protected_cart_route_unauthorized():
    response = client.get("/api/v1/cart/")
    assert response.status_code == 401

def test_protected_cart_route_authorized():
    token = create_access_token({"sub": "protected@example.com"})
    response = client.get("/api/v1/cart/", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200

def test_protected_order_route_unauthorized():
    response = client.get("/api/v1/orders/my-orders")
    assert response.status_code == 401

def test_protected_order_route_authorized():
    token = create_access_token({"sub": "protected@example.com"})
    response = client.get("/api/v1/orders/my-orders", headers={"Authorization": f"Bearer {token}"})
    # Since there are no orders, it might return 200 or 404 depending on service but definitely not 401
    assert response.status_code in [200, 404]
