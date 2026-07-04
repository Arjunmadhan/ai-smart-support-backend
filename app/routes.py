"""
routes.py
---------
Defines all HTTP endpoints. This is the ONLY layer that knows about HTTP
(status codes, path parameters, request/response bodies). It delegates:
- database work -> crud.py
- AI work -> ai_service.py
This keeps routes.py thin and readable — a strong clean-architecture signal.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app import crud
from app.ai_service import analyze_ticket, AIServiceError
from app.database import get_db
from app.schemas import TicketCreate, TicketUpdate, TicketResponse

router = APIRouter()


@router.post("/tickets", response_model=TicketResponse, status_code=status.HTTP_201_CREATED)
def create_ticket_endpoint(ticket: TicketCreate, db: Session = Depends(get_db)):
    """
    Customer submits a new ticket.
    FastAPI automatically validates the request body against TicketCreate —
    if a field is missing or the email is malformed, it returns 422 before
    this function even runs.
    """
    new_ticket = crud.create_ticket(db, ticket)
    return new_ticket


@router.get("/tickets", response_model=list[TicketResponse])
def get_all_tickets_endpoint(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """Support dashboard: list all tickets, newest first, with pagination."""
    return crud.get_all_tickets(db, skip=skip, limit=limit)


@router.get("/tickets/{ticket_id}", response_model=TicketResponse)
def get_ticket_endpoint(ticket_id: uuid.UUID, db: Session = Depends(get_db)):
    """Fetch a single ticket's full detail, including AI analysis if present."""
    ticket = crud.get_ticket(db, ticket_id)
    if ticket is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")
    return ticket


@router.put("/tickets/{ticket_id}", response_model=TicketResponse)
def update_ticket_endpoint(ticket_id: uuid.UUID, update: TicketUpdate, db: Session = Depends(get_db)):
    """Support staff updates ticket status (Open -> In Progress -> Resolved)."""
    ticket = crud.update_ticket_status(db, ticket_id, update)
    if ticket is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")
    return ticket


@router.delete("/tickets/{ticket_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_ticket_endpoint(ticket_id: uuid.UUID, db: Session = Depends(get_db)):
    """Support staff deletes a ticket permanently."""
    deleted = crud.delete_ticket(db, ticket_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")
    # 204 No Content responses must not return a body.
    return None


@router.post("/tickets/{ticket_id}/analyze", response_model=TicketResponse)
def analyze_ticket_endpoint(ticket_id: uuid.UUID, db: Session = Depends(get_db)):
    """
    Triggers AI analysis for an existing ticket.
    Flow:
    1. Look up the ticket (404 if missing).
    2. Send its description to Gemini via ai_service.analyze_ticket().
    3. If Gemini fails or returns bad data, return 502 (Bad Gateway) —
       the correct HTTP status for "an upstream service failed us".
    4. Save the structured result onto the ticket row and return it.
    """
    ticket = crud.get_ticket(db, ticket_id)
    if ticket is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")

    try:
        analysis_result = analyze_ticket(ticket.description)
    except AIServiceError as e:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(e))

    updated_ticket = crud.save_ai_analysis(db, ticket_id, analysis_result)
    return updated_ticket