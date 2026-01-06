import asyncio
import os
import sys

# Add the project root to sys.path
sys.path.append(os.getcwd())

from src.api.db.database import SessionLocal
from src.api.services.notification_service import NotificationService
from src.api.models.notification.notification import Notification

async def test_manual_notification():
    db = SessionLocal()
    try:
        service = NotificationService(db)
        print("Triggering notification...")
        notification = await service.notify_user(
            user_id="12", 
            title="Manual Test", 
            message="This is a test notification from a script",
            notification_type="test"
        )
        if notification:
            print(f"Notification created with ID: {notification.id}")
            # Verify in DB
            db_check = db.query(Notification).filter(Notification.id == notification.id).first()
            if db_check:
                print("Successfully verified in database!")
            else:
                print("FAILED to verify in database!")
        else:
            print("Notification service returned None")
    except Exception as e:
        import traceback
        print(f"An error occurred: {e}")
        traceback.print_exc()
    finally:
        db.close()

if __name__ == "__main__":
    asyncio.run(test_manual_notification())
