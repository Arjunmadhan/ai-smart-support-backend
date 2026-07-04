"""
routes.py
---------
Defines all HTTP endpoints. Delegates database work to crud.py, AI work to
ai_service.py, and auth checks to auth.py's dependencies.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app import crud
from app.ai_service import analyze_ticket, draft_reply, AIServiceError
from app.auth import (
    hash_password,
    verify_password,
    create_access_token,
    get_current_user,
    require_admin,
)
from app.config import settings
from app.database import get_db
from app.models import User, UserRole
from app.schemas import (
    TicketCreate,
    TicketUpdate,
    TicketResponse,
    UserRegister,
    UserLogin,
    UserResponse,
    ProfileUpdate,
    Token,
    ReplyCreate,
    ReplyDraftResponse,
    TicketReplyResponse,
)

router = APIRouter()


# ---------------------------------------------------------------------------
# AUTH ROUTES
# ---------------------------------------------------------------------------
@router.post("/auth/register", response_model=Token, status_code=status.HTTP_201_CREATED)
def register(user_data: UserRegister, db: Session = Depends(get_db)):
    """
    Registers a new user. To register as an ADMIN (support staff), the
    request must include role="admin" AND the correct admin_code, which
    is compared against settings.ADMIN_SECRET_CODE (set in .env). This
    stops random signups from granting themselves support-staff access.
    """
    existing_user = crud.get_user_by_email(db, user_data.email)
    if existing_user:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")

    if user_data.role == UserRole.ADMIN:
        if user_data.admin_code != settings.ADMIN_SECRET_CODE:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Invalid admin code - cannot register as admin",
            )

    hashed = hash_password(user_data.password)
    new_user = crud.create_user(db, user_data, hashed)

    token = create_access_token(new_user.id, new_user.role)
    return Token(access_token=token, role=new_user.role, user_id=new_user.id, name=new_user.name)


@router.post("/auth/login", response_model=Token)
def login(credentials: UserLogin, db: Session = Depends(get_db)):
    """Verifies email + password, returns a fresh JWT if correct."""
    user = crud.get_user_by_email(db, credentials.email)
    if user is None or not verify_password(credentials.password, user.hashed_password):
        # Deliberately vague message - never reveal whether the email
        # exists or the password was wrong, to avoid helping attackers.
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect email or password")

    token = create_access_token(user.id, user.role)
    return Token(access_token=token, role=user.role, user_id=user.id, name=user.name)


# ---------------------------------------------------------------------------
# PROFILE ROUTES
# ---------------------------------------------------------------------------
@router.get("/users/me", response_model=UserResponse)
def get_my_profile(current_user: User = Depends(get_current_user)):
    """Returns the logged-in user's own profile - works for both customer and admin."""
    return current_user


@router.put("/users/me", response_model=UserResponse)
def update_my_profile(
    update: ProfileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Lets the logged-in user update their own display name."""
    updated_user = crud.update_user_name(db, current_user.id, update.name)
    return updated_user


# ---------------------------------------------------------------------------
# TICKET ROUTES (all protected - require a valid JWT)
# ---------------------------------------------------------------------------
@router.post("/tickets", response_model=TicketResponse, status_code=status.HTTP_201_CREATED)
def create_ticket_endpoint(
    ticket: TicketCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Any logged-in user (customer) can submit a ticket - it's owned by them."""
    new_ticket = crud.create_ticket(db, ticket, current_user)
    return new_ticket


@router.get("/tickets", response_model=list[TicketResponse])
def get_all_tickets_endpoint(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Admins see every ticket; customers see only their own (enforced in crud.py)."""
    return crud.get_all_tickets(db, current_user, skip=skip, limit=limit)


@router.get("/tickets/{ticket_id}", response_model=TicketResponse)
def get_ticket_endpoint(
    ticket_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ticket = crud.get_ticket(db, ticket_id)
    if ticket is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")

    # Ownership check: a customer can only view THEIR OWN ticket, not others'.
    if current_user.role != UserRole.ADMIN and ticket.customer_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to view this ticket")

    return ticket


@router.put("/tickets/{ticket_id}", response_model=TicketResponse)
def update_ticket_endpoint(
    ticket_id: uuid.UUID,
    update: TicketUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Only admins (support staff) can change ticket status."""
    ticket = crud.update_ticket_status(db, ticket_id, update)
    if ticket is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")
    return ticket


@router.delete("/tickets/{ticket_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_ticket_endpoint(
    ticket_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Only admins can delete tickets."""
    deleted = crud.delete_ticket(db, ticket_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")
    return None


@router.post("/tickets/{ticket_id}/analyze", response_model=TicketResponse)
def analyze_ticket_endpoint(
    ticket_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Triggers AI analysis. Allowed for the ticket's OWNER (customer, right after
    submitting) or any ADMIN (in case they want to re-run analysis later).
    """
    ticket = crud.get_ticket(db, ticket_id)
    if ticket is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")

    if current_user.role != UserRole.ADMIN and ticket.customer_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized for this ticket")

    try:
        analysis_result = analyze_ticket(ticket.description)
    except AIServiceError as e:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(e))

    updated_ticket = crud.save_ai_analysis(db, ticket_id, analysis_result)
    return updated_ticket


# ---------------------------------------------------------------------------
# REPLY ROUTES
# ---------------------------------------------------------------------------
@router.post("/tickets/{ticket_id}/draft-reply", response_model=ReplyDraftResponse)
def draft_reply_endpoint(
    ticket_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """
    Admin-only: asks Gemini to draft a customer-facing reply based on the
    ticket + its AI analysis. This is NOT saved to the DB - the admin reviews
    and edits it in the UI, then calls POST /tickets/{id}/reply to actually send it.
    """
    ticket = crud.get_ticket(db, ticket_id)
    if ticket is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")

    try:
        draft = draft_reply(ticket.subject, ticket.description, ticket.summary, ticket.suggested_solution)
    except AIServiceError as e:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(e))

    return draft


@router.post("/tickets/{ticket_id}/reply", response_model=TicketReplyResponse, status_code=status.HTTP_201_CREATED)
def send_reply_endpoint(
    ticket_id: uuid.UUID,
    reply: ReplyCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Admin-only: saves the FINAL reply (after editing the AI draft, or written from scratch)."""
    ticket = crud.get_ticket(db, ticket_id)
    if ticket is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")

    new_reply = crud.create_reply(db, ticket_id, UserRole.ADMIN, reply.message)
    return new_reply


@router.get("/tickets/{ticket_id}/replies", response_model=list[TicketReplyResponse])
def get_replies_endpoint(
    ticket_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Anyone with access to the ticket (owner or admin) can view its reply thread."""
    ticket = crud.get_ticket(db, ticket_id)
    if ticket is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")

    if current_user.role != UserRole.ADMIN and ticket.customer_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized for this ticket")

    return crud.get_replies_for_ticket(db, ticket_id)
