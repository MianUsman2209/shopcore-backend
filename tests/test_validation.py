from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from src.api.server import app
from src.api.db.database import Base, get_db
from src.api.models.user.user import User
from src.api.models.product.product import Product
from src.api.security.security import create_access_token

SQLALCHEMY_DATABASE_URL = "sqlite:///./test_validation.db"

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

@pytest.fixture
def test_data():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    user = User(email="val@example.com", hashed_password="hashed_password", full_name="Val User", is_verified=True)
    product = Product(name="Test Product", description="Test Desc", price=10.0, stock=100)
    db.add(user)
    db.add(product)
    db.commit()
    db.refresh(user)
    db.refresh(product)
    
    token = create_access_token({"sub": user.email})
    data = {"user_id": user.id, "product_id": product.id, "token": token}
    db.close()
    yield data
    Base.metadata.drop_all(bind=engine)

def test_add_to_cart_non_existent_product(test_data):
    response = client.post(
        "/api/v1/cart/add",
        json={"product_id": 999123, "quantity": 1},
        headers={"Authorization": f"Bearer {test_data['token']}"}
    )
    assert response.status_code == 404
    assert "not found" in response.json()["detail"]

def test_place_order_non_existent_product(test_data):
    response = client.post(
        "/api/v1/orders/",
        json={
            "items": [{"product_id": 999123, "quantity": 1, "price": 10.0}],
            "total_amount": 10.0,
            "status": "PENDING"
        },
        headers={"Authorization": f"Bearer {test_data['token']}"}
    )
    assert response.status_code == 404
    assert "Product with id 999123 not found" in response.json()["detail"]
