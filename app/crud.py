"""
crud.py
-------
CRUD = Create, Read, Update, Delete. Talks directly to the database via
SQLAlchemy Sessions. Routes call these functions instead of writing queries themselves.
"""

import uuid
from typing import Optional

from sqlalchemy.orm import Session, joinedload

from app.models import Ticket, TicketReply, User, UserRole
from app.schemas import TicketCreate, TicketUpdate, AIAnalysisResult, UserRegister


# ---------------------------------------------------------------------------
# USER / AUTH
# ---------------------------------------------------------------------------
def get_user_by_email(db: Session, email: str) -> Optional[User]:
    return db.query(User).filter(User.email == email).first()


def get_user(db: Session, user_id: uuid.UUID) -> Optional[User]:
    return db.get(User, user_id)


def create_user(db: Session, user_data: UserRegister, hashed_password: str) -> User:
    new_user = User(
        name=user_data.name,
        email=user_data.email,
        hashed_password=hashed_password,
        role=user_data.role,
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return new_user


def update_user_name(db: Session, user_id: uuid.UUID, new_name: str) -> Optional[User]:
    user = db.get(User, user_id)
    if user is None:
        return None
    user.name = new_name
    db.commit()
    db.refresh(user)
    return user


# ---------------------------------------------------------------------------
# TICKETS
# ---------------------------------------------------------------------------
def create_ticket(db: Session, ticket_data: TicketCreate, customer: User) -> Ticket:
    """
    customer_name/email are pulled from the AUTHENTICATED user, not the
    request body - a customer cannot submit a ticket as someone else.
    """
    new_ticket = Ticket(
        subject=ticket_data.subject,
        description=ticket_data.description,
        customer_id=customer.id,
        customer_name=customer.name,
        email=customer.email,
    )
    db.add(new_ticket)
    db.commit()
    db.refresh(new_ticket)
    return new_ticket


def get_ticket(db: Session, ticket_id: uuid.UUID) -> Optional[Ticket]:
    return (
        db.query(Ticket)
        .options(joinedload(Ticket.replies))
        .filter(Ticket.id == ticket_id)
        .first()
    )


def get_all_tickets(
    db: Session, current_user: User, skip: int = 0, limit: int = 100
) -> list[Ticket]:
    """
    Role-aware listing:
    - Admins see every ticket (the support dashboard view).
    - Customers see ONLY tickets they created.
    """
    query = db.query(Ticket).options(joinedload(Ticket.replies))

    if current_user.role != UserRole.ADMIN:
        query = query.filter(Ticket.customer_id == current_user.id)

    return query.order_by(Ticket.created_at.desc()).offset(skip).limit(limit).all()


def update_ticket_status(db: Session, ticket_id: uuid.UUID, update_data: TicketUpdate) -> Optional[Ticket]:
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
    ticket = get_ticket(db, ticket_id)
    if ticket is None:
        return False

    db.delete(ticket)
    db.commit()
    return True


# ---------------------------------------------------------------------------
# TICKET REPLIES
# ---------------------------------------------------------------------------
def create_reply(db: Session, ticket_id: uuid.UUID, sender_role: UserRole, message: str) -> TicketReply:
    reply = TicketReply(ticket_id=ticket_id, sender_role=sender_role, message=message)
    db.add(reply)
    db.commit()
    db.refresh(reply)
    return reply


def get_replies_for_ticket(db: Session, ticket_id: uuid.UUID) -> list[TicketReply]:
    return (
        db.query(TicketReply)
        .filter(TicketReply.ticket_id == ticket_id)
        .order_by(TicketReply.created_at.asc())
        .all()
    )
