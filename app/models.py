"""
models.py
---------
Defines the tickets table using SQLAlchemy ORM.
"""

import enum
import uuid
from datetime import datetime

from sqlalchemy import Column, String, Text, DateTime, Enum
from sqlalchemy.dialects.postgresql import UUID

from app.database import Base


class TicketStatus(str, enum.Enum):
    OPEN = "Open"
    IN_PROGRESS = "In Progress"
    RESOLVED = "Resolved"


class Ticket(Base):
    __tablename__ = "tickets"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)

    customer_name = Column(String(100), nullable=False)
    email = Column(String(150), nullable=False, index=True)
    subject = Column(String(200), nullable=False)
    description = Column(Text, nullable=False)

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

    def __repr__(self):
        return f"<Ticket id={self.id} subject='{self.subject}' status='{self.status}'>"
        
        