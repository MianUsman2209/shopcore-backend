import os
import sys
import time
import traceback
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

# Add the project root to sys.path
sys.path.append(os.getcwd())

from src.api.utils.config import settings

def test_db_connection():
    print(f"Testing connection to: {settings.DATABASE_URL[:50]}...")
    try:
        start_time = time.time()
        engine = create_engine(settings.DATABASE_URL, connect_args={"connect_timeout": 10})
        Session = sessionmaker(bind=engine)
        session = Session()
        
        print("Connected! Executing query...")
        result = session.execute(text("SELECT 1")).scalar()
        print(f"Query successful! Result: {result}")
        
        end_time = time.time()
        print(f"Total time taken: {end_time - start_time:.2f} seconds")
        
        session.close()
        print("Connection closed.")
    except Exception as e:
        print("\n--- DATABASE CONNECTION ERROR ---")
        traceback.print_exc()
        print("----------------------------------\n")

if __name__ == "__main__":
    test_db_connection()
