from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from src.api.server import app
from src.api.db.database import Base, get_db
from src.api.models.user.user import User

SQLALCHEMY_DATABASE_URL = "sqlite:///./test_auth.db"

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
    yield
    Base.metadata.drop_all(bind=engine)

def test_full_auth_flow():
    # 1. Signup
    signup_resp = client.post(
        "/api/v1/users/signup",
        json={"email": "newuser@example.com", "password": "password123", "full_name": "New User"}
    )
    assert signup_resp.status_code == 200
    assert "Signup successful" in signup_resp.text

    # 2. Login Step 1 (Request Login OTP)
    login_step1 = client.post(
        "/api/v1/users/login",
        json={"email": "newuser@example.com", "password": "password123"}
    )
    assert login_step1.status_code == 200
    assert login_step1.json()["step"] == "otp_required"
    
    # 3. Get Login OTP from DB
    db = TestingSessionLocal()
    user = db.query(User).filter(User.email == "newuser@example.com").first()
    otp_login = user.otp
    db.close()
    
    # 4. Login Step 2 (Submit Login OTP)
    login_step2 = client.post(
        "/api/v1/users/login",
        json={"email": "newuser@example.com", "password": "password123", "otp": otp_login}
    )
    assert login_step2.status_code == 200
    assert "access_token" in login_step2.json()
    assert "refresh_token" not in login_step2.json()

def test_login_form_data():
    # 1. Signup & Verify
    client.post(
        "/api/v1/users/signup",
        json={"email": "testform@example.com", "password": "password123", "full_name": "Test Form"}
    )
    db = TestingSessionLocal()
    user = db.query(User).filter(User.email == "testform@example.com").first()
    otp = user.otp
    user.is_verified = True
    db.commit()
    db.close()

    # 2. Login via Form Data
    response = client.post(
        "/api/v1/users/login",
        data={"username": "testform@example.com", "password": "password123"}
    )
    assert response.status_code == 200
    assert response.json()["step"] == "otp_required"

def test_resend_otp():
    # Signup
    client.post(
        "/api/v1/users/signup",
        json={"email": "testresend@example.com", "password": "password123", "full_name": "Test Resend"}
    )
    
    # Resend OTP
    resend_resp = client.post(
        "/api/v1/users/resend-otp",
        json={"email": "testresend@example.com"}
    )
    assert resend_resp.status_code == 200
    assert "new OTP has been sent" in resend_resp.json()["msg"]

def test_forgot_password_flow():
    # 1. Signup & Verify
    client.post(
        "/api/v1/users/signup",
        json={"email": "forgot_test@example.com", "password": "oldpassword", "full_name": "Forgot Test"}
    )
    db = TestingSessionLocal()
    user = db.query(User).filter(User.email == "forgot_test@example.com").first()
    user.is_verified = True
    db.commit()
    db.close()

    # 2. Forgot Password Request
    forgot_resp = client.post(
        "/api/v1/users/forgot-password",
        json={"email": "forgot_test@example.com"}
    )
    assert forgot_resp.status_code == 200

    # 3. Get OTP from DB
    db = TestingSessionLocal()
    user = db.query(User).filter(User.email == "forgot_test@example.com").first()
    otp = user.otp
    db.close()

    # 4. Reset Password
    reset_resp = client.post(
        "/api/v1/users/reset-password",
        json={"email": "forgot_test@example.com", "otp": otp, "new_password": "newpassword123"}
    )
    assert reset_resp.status_code == 200
    assert "successfully" in reset_resp.json()["msg"]
