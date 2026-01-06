import os
import sys

# Add the project root to sys.path
sys.path.append(os.getcwd())

from src.api.db.database import SessionLocal
from src.api.models.user.user import User

def find_user():
    db = SessionLocal()
    try:
        user = db.query(User).first()
        if user:
            print(f"FOUND_USER_ID:{user.id}")
        else:
            print("NO_USERS_FOUND")
    except Exception as e:
        print(f"ERROR:{e}")
    finally:
        db.close()

if __name__ == "__main__":
    find_user()
