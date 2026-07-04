"""
schemas.py
----------
Pydantic models define the "shape" of data going IN and OUT of the API.
Kept separate from models.py (the database table definitions) - see the
long comment in the original version of this file for why.
"""

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, ConfigDict, Field, field_validator

from app.models import TicketStatus, UserRole


# ---------------------------------------------------------------------------
# AUTH SCHEMAS
# ---------------------------------------------------------------------------
class UserRegister(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(..., min_length=6, max_length=128)

    # Customer is the default. To become an admin, the client must also send
    # role="admin" AND the correct admin_code - checked in routes.py, not here,
    # so we can return a clear 403 error instead of a generic validation error.
    role: UserRole = UserRole.CUSTOMER
    admin_code: Optional[str] = None


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    id: uuid.UUID
    name: str
    email: EmailStr
    role: UserRole
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class Token(BaseModel):
    """Returned after a successful login/register - the frontend stores this
    and sends it back as 'Authorization: Bearer <access_token>' on every request."""
    access_token: str
    token_type: str = "bearer"
    role: UserRole
    user_id: uuid.UUID
    name: str


class ProfileUpdate(BaseModel):
    """Used on the profile page - a user can only update their own display name."""
    name: str = Field(..., min_length=1, max_length=100)


# ---------------------------------------------------------------------------
# TICKET SCHEMAS
# ---------------------------------------------------------------------------
class TicketCreate(BaseModel):
    subject: str = Field(..., min_length=1, max_length=200)
    description: str = Field(..., min_length=1)
    # customer_name/email are no longer client-supplied - they come from the
    # logged-in user (current_user) in routes.py, so a customer can't submit
    # a ticket pretending to be someone else.


class TicketUpdate(BaseModel):
    status: Optional[TicketStatus] = None


class TicketReplyResponse(BaseModel):
    id: uuid.UUID
    ticket_id: uuid.UUID
    sender_role: UserRole
    message: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TicketResponse(BaseModel):
    id: uuid.UUID
    customer_id: Optional[uuid.UUID] = None
    customer_name: str
    email: EmailStr
    subject: str
    description: str

    category: Optional[str] = None
    priority: Optional[str] = None
    sentiment: Optional[str] = None
    summary: Optional[str] = None
    suggested_solution: Optional[str] = None

    status: TicketStatus
    created_at: datetime
    updated_at: datetime

    replies: list[TicketReplyResponse] = []

    model_config = ConfigDict(from_attributes=True)


class AIAnalysisResult(BaseModel):
    category: str
    priority: str
    sentiment: str
    summary: str
    suggested_solution: str


# ---------------------------------------------------------------------------
# REPLY SCHEMAS
# ---------------------------------------------------------------------------
class ReplyDraftResponse(BaseModel):
    """What the AI draft-reply endpoint returns - NOT saved to the DB yet,
    just shown to the admin to edit before sending."""
    draft_reply: str


class ReplyCreate(BaseModel):
    """What the admin actually sends after editing the AI draft (or writing their own)."""
    message: str = Field(..., min_length=1)
