from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks, Request, Body, Form
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from typing import Optional
from src.api.db.database import get_db
from src.api.schema.user.user import (
    UserCreate,
    UserOut,
    Token,
    PasswordResetRequest,
    PasswordReset,
    OTPRequest,
    LoginRequest,
    SignupResponse,
    AuthResponse,
)
from src.api.services import user_service, auth_service, email_service
from src.api.services.notification_service import NotificationService
from src.api.security import security
from src.api.utils.exceptions import UserNotFoundException
from src.api.models.user.user import User
from datetime import timedelta

router = APIRouter(prefix="/users", tags=["users"])

@router.post("/signup", response_model=SignupResponse)
def signup(user: UserCreate, db: Session = Depends(get_db), background_tasks: BackgroundTasks = None):
    new_user = user_service.signup_user(db, user)

    # Build verification link using a JWT-based verification token
    if background_tasks:
        background_tasks.add_task(email_service.EmailService.send_welcome_email, new_user.email, new_user.full_name)
        # create email verification token
        verification_token = security.create_access_token(
            {"sub": str(new_user.id), "user_id": str(new_user.id), "email": new_user.email, "full_name": new_user.full_name, "type": "email_verification"},
            expires_delta=timedelta(hours=24),
        )
        verification_link = f"http://localhost:8000/api/v1/users/verify-email?token={verification_token}"
        background_tasks.add_task(
            email_service.EmailService.send_verification_email,
            new_user.email,
            new_user.full_name,
            verification_link,
        )

    
    # Send real-time notification
    notification_service = NotificationService(db)
    # We use background tasks if available, or call directly
    if background_tasks:
        background_tasks.add_task(
            notification_service.notify_user,
            user_id=str(new_user.id),
            title="Welcome to ShopCore",
            message=f"Welcome {new_user.full_name}! Your account has been created successfully.",
            notification_type="success"
        )
    else:
        # Fallback if no background tasks
        import asyncio
        asyncio.create_task(notification_service.notify_user(
            user_id=str(new_user.id),
            title="Welcome to ShopCore",
            message=f"Welcome {new_user.full_name}! Your account has been created successfully.",
            notification_type="success"
        ))

    return SignupResponse(
        message="Signup successful. Please check your email to verify your account.",
        user=new_user
    )


@router.get("/verify-email", response_model=str)
def verify_email(token: str, db: Session = Depends(get_db)):
    """
    Verifies a user's email using a verification token sent via email.
    """
    payload = security.decode_access_token(token)
    if not payload or payload.get("type") != "email_verification":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired verification token")

    user_id = payload.get("sub")
    email = payload.get("email")
    if not user_id or not email:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid verification token")

    user = user_service.get_user_by_id(db, user_id)
    if not user or user.email != email:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid verification token")

    if not user.is_verified:
        user.is_verified = True
        db.commit()

    return "Email verified successfully. You can now log in."


@router.post("/login", response_model=AuthResponse)
async def login(
    request: Request,
    email: Optional[str] = Body(None),
    password: Optional[str] = Body(None, alias="password"),
    username: Optional[str] = Form(None),
    form_password: Optional[str] = Form(None, alias="password"),
    db: Session = Depends(get_db),
):
    """
    Simple login flow:
    - User provides email/username and password
    - System validates credentials and email verification status
    - Returns JWT access token containing user id, email and full_name
    """
    final_email = None
    final_password = None

    content_type = request.headers.get("Content-Type", "")

    if "application/json" in content_type:
        try:
            data = await request.json()
            final_email = data.get("email")
            final_password = data.get("password")
        except Exception:
            final_email = email
            final_password = password
    else:
        try:
            form = await request.form()
            # Prefer explicit email field; fall back to username if needed
            final_email = form.get("email") or form.get("username")
            final_password = form.get("password")
        except Exception:
            # Again, prefer email over username if both are present
            final_email = email or username
            final_password = form_password or password

    if not final_email or not final_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email/username and password are required"
        )

    auth_response = user_service.authenticate_user(db, final_email, final_password)
    
    # Send real-time notification
    # Use an isolated session for background notification to avoid session closed errors
    bg_notification_service = NotificationService(None)
    import asyncio
    asyncio.create_task(bg_notification_service.notify_user(
        user_id=str(auth_response["user"].id),
        title="Login Detected",
        message=f"Hi {auth_response['user'].full_name}, you have successfully logged in.",
        notification_type="info"
    ))
    
    return auth_response


@router.post("/resend-verification-email", response_model=str)
def resend_verification_email(request: OTPRequest, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    """
    Resend an email verification link to the user, if the account exists and is not yet verified.
    """
    user = user_service.get_user_by_email(db, request.email)

    # For security, don't reveal whether the user exists. Only send email if needed.
    if user and not user.is_verified:
        verification_token = security.create_access_token(
            {"sub": str(user.id), "user_id": str(user.id), "email": user.email, "full_name": user.full_name, "type": "email_verification"},
            expires_delta=timedelta(hours=24),
        )
        verification_link = f"http://localhost:8000/api/v1/users/verify-email?token={verification_token}"
        background_tasks.add_task(
            email_service.EmailService.send_verification_email,
            user.email,
            user.full_name,
            verification_link,
        )

    return "If your account exists and is not verified, a new verification email has been sent."

# --- OAuth2 Routes ---

@router.get("/auth/google", response_model=str)
async def auth_google(request: Request):
    redirect_uri = request.url_for('auth_google_callback')
    return await auth_service.AuthService.login_google(request, str(redirect_uri))

@router.get("/auth/google/callback")
async def auth_google_callback(request: Request, db: Session = Depends(get_db)):
    user_info = await auth_service.AuthService.callback_google(request)
    if not user_info or not user_info.get('email'):
        raise HTTPException(status_code=400, detail="Google authentication failed or email missing")
    
    user = user_service.signup_oauth_user(db, user_info['email'], user_info.get('name'))
    access_token = security.create_access_token(
        {
            "sub": str(user.id),
            "user_id": str(user.id),
            "email": user.email,
            "full_name": user.full_name,
        }
    )
    
    return {
        "access_token": access_token, 
        "token_type": "bearer", 
        "user": user
    }

@router.get("/auth/github", response_model=str)
async def auth_github(request: Request):
    redirect_uri = request.url_for('auth_github_callback')
    return await auth_service.AuthService.login_github(request, str(redirect_uri))

@router.get("/auth/github/callback")
async def auth_github_callback(request: Request, db: Session = Depends(get_db)):
    user_info = await auth_service.AuthService.callback_github(request)
    if not user_info or not user_info.get('email'):
        raise HTTPException(status_code=400, detail="GitHub authentication failed or email not provided")
    
    user = user_service.signup_oauth_user(db, user_info['email'], user_info.get('name') or user_info.get('login'))
    access_token = security.create_access_token(
        {
            "sub": str(user.id),
            "user_id": str(user.id),
            "email": user.email,
            "full_name": user.full_name,
        }
    )
    
    return {
        "access_token": access_token, 
        "token_type": "bearer", 
        "user": user
    }

# --- Password Management ---

@router.post("/forgot-password")
async def forgot_password(request: PasswordResetRequest, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    return user_service.request_password_reset(db, request.email, background_tasks)

@router.post("/reset-password")
def reset_password(request: PasswordReset, db: Session = Depends(get_db)):
    return user_service.reset_password_with_otp(db, request.email, request.otp, request.new_password)

# --- Profile Management ---

@router.get("/profile", response_model=UserOut)
def get_profile(db: Session = Depends(get_db), current_user: User = Depends(security.get_current_user)):
    """Get current user's profile"""
    return current_user
