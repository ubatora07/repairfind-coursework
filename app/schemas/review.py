from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class ReviewCreate(BaseModel):
    order_id: int = Field(..., gt=0)
    service_id: int = Field(..., gt=0)
    rating: int = Field(..., ge=1, le=5)
    comment: Optional[str] = Field(None, max_length=2000)


class ReviewRead(BaseModel):
    id: int
    order_id: int
    service_id: int
    rating: int
    comment: Optional[str] = None
    author_name: str
    created_at: datetime
