"""
models.py
---------
Defines the database TABLE structures using SQLAlchemy's ORM.

Tables in this file:
- User        -> customers AND admins (support staff), differentiated by `role`
- Ticket      -> a support ticket, now linked to the customer who created it
- TicketReply -> a message thread between admin and customer on a ticket
"""

import enum
import uuid
from datetime import datetime

from sqlalchemy import Column, String, Text, DateTime, Enum, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.database import Base


class TicketStatus(str, enum.Enum):
    OPEN = "Open"
    IN_PROGRESS = "In Progress"
    RESOLVED = "Resolved"


class UserRole(str, enum.Enum):
    """
    Two roles in the system:
    - CUSTOMER: can submit tickets, view only their own tickets and replies.
    - ADMIN: support staff, can view/manage ALL tickets and reply using AI drafts.
    """
    CUSTOMER = "customer"
    ADMIN = "admin"


class User(Base):
    """
    Single table for BOTH customers and admins, distinguished by the `role`
    column. This is a common, simple pattern for small-to-medium apps instead
    of maintaining two separate tables with duplicated auth logic.
    """
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    name = Column(String(100), nullable=False)
    email = Column(String(150), nullable=False, unique=True, index=True)

    # Never store plain-text passwords. This holds a bcrypt HASH only.
    hashed_password = Column(String(255), nullable=False)

    role = Column(
        Enum(UserRole, name="user_role", values_callable=lambda e: [x.value for x in e]),
        nullable=False,
        default=UserRole.CUSTOMER,
        server_default=UserRole.CUSTOMER.value,
    )

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Convenience relationship: user.tickets gives all tickets this user created (if customer)
    tickets = relationship("Ticket", back_populates="customer")

    def __repr__(self):
        return f"<User id={self.id} email='{self.email}' role='{self.role}'>"


class Ticket(Base):
    __tablename__ = "tickets"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)

    # ---- Link to the customer who owns this ticket ----
    # nullable=True so any tickets created before auth existed don't break.
    customer_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True, index=True)
    customer = relationship("User", back_populates="tickets")

    # ---- Customer-submitted fields (kept for display, even though customer_id now links the real owner) ----
    customer_name = Column(String(100), nullable=False)
    email = Column(String(150), nullable=False, index=True)
    subject = Column(String(200), nullable=False)
    description = Column(Text, nullable=False)

    # ---- AI-generated fields ----
    category = Column(String(50), nullable=True)
    priority = Column(String(20), nullable=True)
    sentiment = Column(String(20), nullable=True)
    summary = Column(Text, nullable=True)
    suggested_solution = Column(Text, nullable=True)

    status = Column(
        Enum(
            TicketStatus,
            name="ticket_status",
            values_callable=lambda enum_cls: [e.value for e in enum_cls],
        ),
        nullable=False,
        default=TicketStatus.OPEN,
        server_default=TicketStatus.OPEN.value,
    )

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Convenience relationship: ticket.replies gives the full reply thread
    replies = relationship("TicketReply", back_populates="ticket", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Ticket id={self.id} subject='{self.subject}' status='{self.status}'>"


class TicketReply(Base):
    """
    A single message in the reply thread of a ticket.
    sender_role tells the frontend whether to show it as "Support Team" or "You" (customer).
    """
    __tablename__ = "ticket_replies"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    ticket_id = Column(UUID(as_uuid=True), ForeignKey("tickets.id"), nullable=False, index=True)
    ticket = relationship("Ticket", back_populates="replies")

    sender_role = Column(
        Enum(UserRole, name="reply_sender_role", values_callable=lambda e: [x.value for x in e]),
        nullable=False,
    )
    message = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f"<TicketReply id={self.id} ticket_id={self.ticket_id} sender_role='{self.sender_role}'>"
