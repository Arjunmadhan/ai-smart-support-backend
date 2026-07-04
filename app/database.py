"""
database.py
------------
Sets up the SQLAlchemy "engine" (the actual DB connection) and the
"session factory" (used per-request to talk to the DB).

Key SQLAlchemy concepts to know for interviews:
- Engine: manages the connection pool to PostgreSQL.
- SessionLocal: a factory that creates new Session objects. Each API
  request gets its OWN session — this avoids concurrency issues.
- Base: the parent class every ORM model (table) will inherit from.
  SQLAlchemy uses Base's metadata to know what tables to create.
"""

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

from app.config import settings

# The engine is the entry point to the database.
# pool_pre_ping=True checks that a connection is alive before using it,
# which prevents "stale connection" errors in long-running apps.
engine = create_engine(settings.DATABASE_URL, pool_pre_ping=True)

# sessionmaker() builds a class we can instantiate to get a new DB session.
# autocommit=False -> we control commits explicitly (safer, explicit transactions).
# autoflush=False -> SQLAlchemy won't auto-send pending changes before every query.
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# All ORM models (Ticket, etc.) will extend this Base class.
Base = declarative_base()


def get_db():
    """
    Dependency function used by FastAPI's Depends().

    Why a generator with yield?
    - FastAPI calls this before the route runs, gets the session via `yield`,
      injects it into the route function, and after the route finishes
      (success OR error), the code after `yield` runs to close the session.
    - This guarantees the DB connection is always released back to the pool,
      even if an exception occurs mid-request.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
