from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class SupportTicketCreate(BaseModel):
    subject: str = Field(..., min_length=4, max_length=200)
    message: str = Field(..., min_length=2, max_length=4000)


class SupportMessageCreate(BaseModel):
    body: str = Field(..., min_length=2, max_length=4000)


class SupportStatusUpdate(BaseModel):
    status: str = Field(..., pattern="^(open|in_progress|closed)$")


class SupportMessageRead(BaseModel):
    id: int
    sender_id: int
    sender_name: str
    is_staff: bool
    body: str
    created_at: datetime


class SupportTicketRead(BaseModel):
    id: int
    user_id: int
    user_name: str
    user_email: str
    subject: str
    status: str
    created_at: datetime
    updated_at: datetime
    messages: List[SupportMessageRead] = Field(default_factory=list)
