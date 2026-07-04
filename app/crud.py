"""
crud.py
-------
CRUD = Create, Read, Update, Delete.

This file contains functions that talk DIRECTLY to the database via
SQLAlchemy Sessions. Routes never write raw queries themselves — they
call these functions instead.

Why separate this from routes.py?
- Routes should only worry about HTTP concerns (status codes, request/response).
- crud.py should only worry about DATABASE concerns (queries, transactions).
- This makes both files easier to test and easier to explain individually
  in an interview: "routes.py is the HTTP layer, crud.py is the data layer."
"""

import uuid
from typing import Optional

from sqlalchemy.orm import Session

from app.models import Ticket
from app.schemas import TicketCreate, TicketUpdate, AIAnalysisResult


def create_ticket(db: Session, ticket_data: TicketCreate) -> Ticket:
    """
    Inserts a new ticket row into the database.

    Steps:
    1. ticket_data.model_dump() converts the validated Pydantic object
       into a plain dict: {"customer_name": "...", "email": "...", ...}
    2. Ticket(**dict) unpacks that dict into keyword arguments for the
       SQLAlchemy model constructor — this creates an in-memory Python object.
    3. db.add() stages it for insertion (nothing is written to Postgres yet).
    4. db.commit() actually executes the INSERT and saves it permanently.
    5. db.refresh() re-fetches the row from the DB so our Python object
       picks up DB-generated values (id, created_at, default status, etc.)
    """
    new_ticket = Ticket(**ticket_data.model_dump())
    db.add(new_ticket)
    db.commit()
    db.refresh(new_ticket)
    return new_ticket


def get_ticket(db: Session, ticket_id: uuid.UUID) -> Optional[Ticket]:
    """
    Fetches a single ticket by its UUID primary key.
    .get() is the fastest lookup method for primary-key queries in SQLAlchemy.
    Returns None if not found — the route layer decides what HTTP status that becomes (404).
    """
    return db.get(Ticket, ticket_id)


def get_all_tickets(db: Session, skip: int = 0, limit: int = 100) -> list[Ticket]:
    """
    Fetches multiple tickets with pagination.
    skip/limit are standard REST pagination params (?skip=0&limit=20).
    order_by(Ticket.created_at.desc()) shows newest tickets first — what a
    support dashboard actually wants to see.
    """
    return (
        db.query(Ticket)
        .order_by(Ticket.created_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )


def update_ticket_status(db: Session, ticket_id: uuid.UUID, update_data: TicketUpdate) -> Optional[Ticket]:
    """
    Updates only the fields that were actually provided in the request.
    exclude_unset=True is important: if the client only sends {"status": "Resolved"},
    we don't want to accidentally overwrite other fields with None.
    """
    ticket = get_ticket(db, ticket_id)
    if ticket is None:
        return None

    update_fields = update_data.model_dump(exclude_unset=True)
    for field, value in update_fields.items():
        setattr(ticket, field, value)

    db.commit()
    db.refresh(ticket)
    return ticket


def save_ai_analysis(db: Session, ticket_id: uuid.UUID, analysis: AIAnalysisResult) -> Optional[Ticket]:
    """
    Writes the AI's structured analysis result onto an existing ticket row.
    Separate from update_ticket_status() because this is triggered by the
    AI pipeline (POST /tickets/{id}/analyze), not by a manual staff edit.
    """
    ticket = get_ticket(db, ticket_id)
    if ticket is None:
        return None

    ticket.category = analysis.category
    ticket.priority = analysis.priority
    ticket.sentiment = analysis.sentiment
    ticket.summary = analysis.summary
    ticket.suggested_solution = analysis.suggested_solution

    db.commit()
    db.refresh(ticket)
    return ticket


def delete_ticket(db: Session, ticket_id: uuid.UUID) -> bool:
    """
    Deletes a ticket permanently.
    Returns True/False instead of raising an error here — the route layer
    decides how to respond (404 if False, 204 No Content if True).
    """
    ticket = get_ticket(db, ticket_id)
    if ticket is None:
        return False

    db.delete(ticket)
    db.commit()
    return True