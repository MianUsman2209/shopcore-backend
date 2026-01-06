from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from src.api.utils.config import settings
from src.api.models.notification.notification import Notification
from datetime import datetime, timedelta

engine = create_engine(settings.DATABASE_URL)
SessionLocal = sessionmaker(bind=engine)
db = SessionLocal()

try:
    five_mins_ago = datetime.utcnow() - timedelta(minutes=5)
    print(f"Checking notifications since: {five_mins_ago}")
    notifications = db.query(Notification).filter(Notification.created_at >= five_mins_ago).order_by(Notification.created_at.desc()).all()
    if not notifications:
        print("No notifications found in the last 5 minutes.")
    for n in notifications:
        print(f"[{n.created_at}] ID: {n.id}, User: {n.user_id}, Title: {n.title}")
finally:
    db.close()
