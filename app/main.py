"""
main.py
-------
The entrypoint of the application. This is what `uvicorn app.main:app` runs.

Responsibilities:
1. Create the FastAPI app instance.
2. Create all database tables on startup (Base.metadata.create_all).
3. Enable CORS so the frontend (served separately) can call this API.
4. Register all routes from routes.py.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import Base, engine
from app.routes import router

# Creates all tables defined in models.py (via Base) if they don't already exist.
# In a real production system you'd use Alembic migrations instead, but for
# this project-scale app, create_all() is the standard simple approach.
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="AI Smart Support Assistant",
    description="Customer support ticketing system with AI-powered analysis",
    version="1.0.0",
)

# CORS: allows the frontend (running on a different origin, e.g. file:// or
# a different port) to make fetch() requests to this API without the browser
# blocking them. In production you'd restrict allow_origins to your real
# frontend domain instead of "*".
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# All routes defined in routes.py get registered under this prefix-less router.
app.include_router(router)


@app.get("/")
def health_check():
    """Simple endpoint to confirm the API is alive. Not part of the ticket domain."""
    return {"status": "ok", "message": "AI Smart Support Assistant API is running"}
