from sqlalchemy import create_engine, text
from src.api.utils.config import settings

engine = create_engine(settings.DATABASE_URL)
with engine.connect() as conn:
    result = conn.execute(text("SELECT id, email FROM users LIMIT 5"))
    for row in result:
        print(f"User ID: {row[0]}, Email: {row[1]}")
