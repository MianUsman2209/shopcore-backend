from sqlalchemy.orm import Session
from src.api.db.database import SessionLocal
from src.api.models.user.user import User
from src.api.security.security import hash_password

def create_test_user():
    db = SessionLocal()
    try:
        email = "rt_test@example.com"
        # Check if exists
        user = db.query(User).filter(User.email == email).first()
        if not user:
            user = User(
                email=email,
                full_name="Realtime Test User",
                hashed_password=hash_password("password123"),
                is_active=True,
                role="user"
            )
            db.add(user)
            db.commit()
            db.refresh(user)
    except Exception as e:
        db.rollback()
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
        return None
    finally:
        db.close()

if __name__ == "__main__":
    create_test_user()
