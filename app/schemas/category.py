from pydantic import BaseModel, Field
from typing import Optional


class CategoryBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=100, title="Название")
    description: Optional[str] = Field(None, title="Описание")
    slug: str = Field(..., min_length=2, max_length=100, title="Короткая ссылка")


class CategoryCreate(CategoryBase):
    pass


class CategoryRead(CategoryBase):
    id: int

    class Config:
        from_attributes = True
