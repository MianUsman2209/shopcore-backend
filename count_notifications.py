from sqlalchemy import create_engine, func
from sqlalchemy.orm import sessionmaker
from src.api.utils.config import settings
from src.api.models.notification.notification import Notification

engine = create_engine(settings.DATABASE_URL)
SessionLocal = sessionmaker(bind=engine)
db = SessionLocal()

try:
    count = db.query(func.count(Notification.id)).scalar()
    print(f"Total notifications: {count}")
    
    last = db.query(Notification).order_by(Notification.created_at.desc()).first()
    if last:
        print(f"Last notification: {last.created_at} - {last.title} (User: {last.user_id})")
finally:
    db.close()
