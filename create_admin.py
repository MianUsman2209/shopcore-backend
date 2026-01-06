from src.api.db.database import SessionLocal
from src.api.models.user.user import User
from src.api.security.security import hash_password

def create_admin():
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == "test_admin@example.com").first()
        if not user:
            user = User(
                email="test_admin@example.com",
                full_name="Test Admin",
                hashed_password=hash_password("password123"),
                role="admin",
                is_active=True
            )
            db.add(user)
            db.commit()
            db.refresh(user)
            print(f"Admin created: {user.id}")
        else:
            print(f"Admin exists: {user.id}")
    finally:
        db.close()

if __name__ == "__main__":
    create_admin()
