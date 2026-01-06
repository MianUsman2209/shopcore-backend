from fastapi import HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
import random
from datetime import datetime, timedelta
from src.api.schema.user.user import UserCreate
from src.api.security.security import verify_password, create_access_token, hash_password
from src.api.utils.exceptions import InvalidCredentialsException, EmailAlreadyRegisteredException
from src.api.models.user.user import User

# --- Repository Functions ---

def get_user_by_email(db: Session, email: str):
    return db.query(User).filter(User.email == email).first()

def get_user_by_id(db: Session, user_id: str):
    return db.query(User).filter(User.id == user_id).first()

def create_user(db: Session, user: UserCreate, is_oauth=False, is_verified=False):
    user_dict = {
        "email": user.email,
        "hashed_password": hash_password(user.password) if user.password else None,
        "full_name": user.full_name,
        "is_oauth": is_oauth,
        "is_verified": is_verified
    }
    if user.user_id:
        user_dict["id"] = str(user.user_id)
    
    db_user = User(**user_dict)
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user

def update_user_password(db: Session, user: User, new_password: str):
    user.hashed_password = hash_password(new_password)
    db.commit()
    db.refresh(user)
    return user

def update_user_otp(db: Session, user: User, otp: str, expiry: str):
    user.otp = otp
    user.otp_expiry = expiry
    db.commit()
    db.refresh(user)
    return user

def generate_otp(db: Session, email: str):
    user = get_user_by_email(db, email)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    otp = str(random.randint(100000, 999999))
    expiry = (datetime.utcnow() + timedelta(minutes=10)).isoformat()
    
    update_user_otp(db, user, otp, expiry)
    return otp


# --- Service Functions ---

def signup_user(db: Session, user_data: UserCreate):
    """
    Create a new user in an unverified state. Email verification is handled
    separately via a verification link sent to the user's email.
    """
    import uuid
    db_user = get_user_by_email(db, user_data.email)
    if db_user:
        raise EmailAlreadyRegisteredException()

    # Use provided user_id or generate a new one
    user_id = str(user_data.user_id) if user_data.user_id else str(uuid.uuid4())

    # Check for user_id collision
    if get_user_by_id(db, user_id):
         raise HTTPException(status_code=400, detail="User ID already exists")

    db_user = User(
        id=user_id,
        email=user_data.email,
        hashed_password=hash_password(user_data.password),
        full_name=user_data.full_name,
        is_verified=False,
        is_active=True,
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)

    return db_user


def authenticate_user(db: Session, email: str, password: str):
    user = get_user_by_email(db, email)
    if user is None:
        raise InvalidCredentialsException()
        
    if not user.hashed_password:
        raise InvalidCredentialsException()

    if not verify_password(password, user.hashed_password):
        raise InvalidCredentialsException()

    if not user.is_verified:
        raise HTTPException(status_code=400, detail="Email not verified. Please verify your email before logging in.")

    access_token = create_access_token(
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
        "user": user,
    }


def request_password_reset(db: Session, email: str, background_tasks: BackgroundTasks):
    from src.api.services.email_service import EmailService
    print(f"DEBUG: Password reset requested for email: {email}")
    user = get_user_by_email(db, email)
    if not user:
        print(f"DEBUG: User not found for email: {email}")
        # Don't reveal if user exists for security, but we'll return same msg
        return {"msg": "If the email is registered, an OTP has been sent."}
    
    print(f"DEBUG: User found: {user.id}, generating OTP...")
    otp = str(random.randint(100000, 999999))
    expiry = (datetime.utcnow() + timedelta(minutes=10)).isoformat()
    update_user_otp(db, user, otp, expiry)
    
    print(f"DEBUG: OTP generated: {otp}, scheduling email task...")
    background_tasks.add_task(EmailService.send_otp_email, email, otp)
    print(f"DEBUG: Email task scheduled for {email}")
    return {"msg": "If the email is registered, an OTP has been sent."}

def reset_password_with_otp(db: Session, email: str, otp: str, new_password: str):
    user = get_user_by_email(db, email)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    if user.otp != otp or not user.otp_expiry:
        raise HTTPException(status_code=400, detail="Invalid OTP")
    
    if datetime.utcnow() > datetime.fromisoformat(user.otp_expiry):
        raise HTTPException(status_code=400, detail="OTP expired")
    
    update_user_password(db, user, new_password)
    update_user_otp(db, user, None, None)
    return {"msg": "Password updated successfully"}

def signup_oauth_user(db: Session, email: str, full_name: str = None):
    db_user = get_user_by_email(db, email)
    if not db_user:
        user_data = UserCreate(email=email, password="", full_name=full_name)
        return create_user(db, user_data, is_oauth=True, is_verified=True) # OAuth users are verified
    
    # If user exists but not marked as oauth or verified, update them
    updated = False
    if not db_user.is_verified:
        db_user.is_verified = True
        updated = True
    if not db_user.is_oauth:
        db_user.is_oauth = True
        updated = True
    
    if updated:
        db.commit()
        db.refresh(db_user)
        
    return db_user

def get_profile(db: Session, email: str):
    return get_user_by_email(db, email)
