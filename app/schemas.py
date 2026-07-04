"""
schemas.py
----------
Pydantic request/response models — the API contract, separate from the DB model.
"""

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, ConfigDict, Field

from app.models import TicketStatus


class TicketCreate(BaseModel):
    customer_name: str = Field(..., min_length=1, max_length=100)
    email: EmailStr
    subject: str = Field(..., min_length=1, max_length=200)
    description: str = Field(..., min_length=1)


class TicketUpdate(BaseModel):
    status: Optional[TicketStatus] = None


class TicketResponse(BaseModel):
    id: uuid.UUID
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

    model_config = ConfigDict(from_attributes=True)


class AIAnalysisResult(BaseModel):
    category: str
    priority: str
    sentiment: str
    summary: str
    suggested_solution: str