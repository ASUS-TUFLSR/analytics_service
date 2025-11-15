# Website Analytics Service

## Architecture Decision

- **Asynchronous Processing**: We use Redis as a simple queue (list) for decoupling ingestion from processing. The ingestion API pushes events to a Redis list (`rpush`), which is extremely fast (sub-millisecond). The processor pops events (`blpop`) in a loop and writes to the DB. This ensures the client doesn't wait for DB writes. Redis was chosen over alternatives like RabbitMQ for simplicity and speed in a high-volume scenario—no heavy setup, and it's in-memory.
- **Why this stack?**: FastAPI for APIs (async, lightweight). SQLite for DB (file-based, no server needed for demo). This keeps the system minimal for a 4-hour build while handling high volume (Redis can manage millions of ops/sec).

## Database Schema

Table: `events`

- id: INTEGER PRIMARY KEY
- site_id: TEXT (indexed)
- event_type: TEXT
- path: TEXT
- user_id: TEXT
- timestamp: TEXT (ISO format)

No complex relations needed for this MVP. Aggregations are done via SQL queries in the reporting API.

## Setup Instructions

1. **Prerequisites**:

   - Python 3.10+ installed.
   - Redis installed and running (e.g., `brew install redis` on Mac, `apt install redis-server` on Ubuntu, or use Docker: `docker run -d -p 6379:6379 redis`).
   - Install dependencies: `pip install -r requirements.txt`.

2. **Initialize**:

   - Ensure Redis is running on localhost:6379 (or update .env).
   - Run the API once to create the DB: `uvicorn app:app --reload` (Ctrl+C after it starts).

3. **Run the System**:

   - Use the script: `./run.sh` (starts API and processor in background).
   - Alternatively:
     - Start API: `uvicorn app:app --reload`
     - In another terminal: `python processor.py`

4. **Stop**: Kill the processes (e.g., `pkill -f uvicorn` and `pkill -f processor.py`).

## API Usage

- **POST /event** (Ingestion):
  curl -X POST http://127.0.0.1:8000/event
  -H "Content-Type: application/json"
  -d '{"site_id": "site-abc-123", "event_type": "page_view", "path": "/pricing", "user_id": "user-xyz-789", "timestamp": "2025-11-12T19:30:01Z"}'

Expected response: `{"status": "success"}`

- **GET /stats** (Reporting):
- For all data: `curl "http://127.0.0.1:8000/stats?site_id=site-abc-123"`
- For specific date: `curl "http://127.0.0.1:8000/stats?site_id=site-abc-123&date=2025-11-12"`
  Expected response: JSON summary as in the problem statement.

Notes:

- The processor runs continuously. Events are processed async.
- For production, use a proper supervisor (e.g., systemd) for the processor, and consider PostgreSQL over SQLite for scale.
- Test high volume: Use tools like Apache Bench (`ab -n 1000 -c 100 ...`).

Full Flow Diagram
[Client]
POST /event
↓
[FastAPI] → Validate → Redis.rpush("event_queue")
↓ (immediate 200 OK)
[Processor] ← Redis.blpop() ←────┐
↓ │
INSERT INTO SQLite │
↓ │
[Reporting API] ← SQL queries ──┘
GET /stats → JSON summary
