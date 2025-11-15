from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import create_engine, Column, Integer, String, func, text
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy.exc import SQLAlchemyError
import redis
from datetime import datetime
import os
from dotenv import load_dotenv

load_dotenv()

app = FastAPI()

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
Base = declarative_base()

class Event(Base):
    __tablename__ = "events"
    id = Column(Integer, primary_key=True, index=True)
    site_id = Column(String, index=True)
    event_type = Column(String)
    path = Column(String)
    user_id = Column(String)
    timestamp = Column(String)

Base.metadata.create_all(bind=engine)

# Ingestion Model
class EventIn(BaseModel):
    site_id: str
    event_type: str
    path: str | None = None
    user_id: str | None = None
    timestamp: str | None = None

@app.post("/event")
async def ingest_event(event: EventIn):
    if not event.site_id or not event.event_type:
        raise HTTPException(status_code=400, detail="site_id and event_type are required")
    
    # Set default timestamp if not provided
    if not event.timestamp:
        event.timestamp = datetime.utcnow().isoformat() + "Z"
    
    # Push to Redis queue (very fast)
    redis_client.rpush("event_queue", event.model_dump_json())
    return {"status": "success"}

# Reporting Endpoint
@app.get("/stats")
async def get_stats(site_id: str = Query(...), date: str | None = None):
    db = SessionLocal()
    try:
        query = """
        SELECT 
            COUNT(*) as total_views,
            COUNT(DISTINCT user_id) as unique_users
        FROM events
        WHERE site_id = :site_id
        """
        params = {"site_id": site_id}
        
        if date:
            query += " AND date(timestamp) = :date"
            params["date"] = date
        
        result = db.execute(text(query), params).fetchone()
        total_views = result[0] if result else 0
        unique_users = result[1] if result else 0
        
        top_paths_query = """
        SELECT path, COUNT(*) as views
        FROM events
        WHERE site_id = :site_id
        """
        if date:
            top_paths_query += " AND date(timestamp) = :date"
        top_paths_query += """
        GROUP BY path
        ORDER BY views DESC
        LIMIT 10
        """
        top_paths_result = db.execute(text(top_paths_query), params).fetchall()
        top_paths = [{"path": row[0], "views": row[1]} for row in top_paths_result if row[0]]
        
        return {
            "site_id": site_id,
            "date": date,
            "total_views": total_views,
            "unique_users": unique_users,
            "top_paths": top_paths
        }
    except SQLAlchemyError as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        db.close()