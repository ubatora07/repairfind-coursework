from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class CertificateRead(BaseModel):
    id: int
    title: str
    issuer: Optional[str] = None
    status: str
    rejection_reason: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class AdminCertificateRead(CertificateRead):
    specialist_id: int
    specialist_name: str
    specialist_email: str
    file_url: str


class CertificateReviewUpdate(BaseModel):
    status: str = Field(..., pattern="^(approved|rejected)$")
    rejection_reason: Optional[str] = Field(None, max_length=500)
