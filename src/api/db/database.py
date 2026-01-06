from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from src.api.utils.config import settings

engine = create_engine(
    settings.DATABASE_URL,
    echo=True,
    pool_pre_ping=True,  # Test connections before using them (handles stale connections)
    pool_recycle=300,    # Recycle connections after 5 minutes to prevent SSL timeout
    pool_size=5,         # Number of connections to keep in the pool
    max_overflow=10,     # Allow up to 10 additional connections beyond pool_size
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
