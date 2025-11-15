import redis
import time
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import json
import os
from dotenv import load_dotenv

load_dotenv()

# Redis connection
redis_client = redis.Redis(
    host=os.getenv("REDIS_HOST", "localhost"),
    port=int(os.getenv("REDIS_PORT", 6379)),
    db=int(os.getenv("REDIS_DB", 0))
)

# Database setup (SQLite)
DATABASE_URL = "sqlite:///./analytics.db"
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def process_event(event_data):
    db = SessionLocal()
    try:
        insert_query = """
        INSERT INTO events (site_id, event_type, path, user_id, timestamp)
        VALUES (:site_id, :event_type, :path, :user_id, :timestamp)
        """
        db.execute(insert_query, event_data)
        db.commit()
    except Exception as e:
        print(f"Error processing event: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    print("Starting processor...")
    while True:
        # Pop from queue (blocks if empty)
        _, event_json = redis_client.blpop("event_queue")
        event_data = json.loads(event_json)
        process_event(event_data)
        time.sleep(0.01)  # Small delay to avoid CPU spin