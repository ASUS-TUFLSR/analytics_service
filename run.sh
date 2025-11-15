#!/bin/bash

# Start Redis (assuming it's installed; if using Docker, adjust accordingly)
# redis-server &  # Uncomment if not running Redis separately

# Create DB if not exists (runs app.py briefly to init tables)
uvicorn app:app --reload &  # Start API
sleep 2  # Wait for API to init DB

# Start processor
python processor.py &