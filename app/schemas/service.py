from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class ServiceBase(BaseModel):
    title: str = Field(..., min_length=3, max_length=200, title="Название услуги")
    description: Optional[str] = Field(None, title="Описание")
    specialist_name: str = Field(..., min_length=2, max_length=150, title="ФИО специалиста")
    specialist_id: Optional[int] = Field(None, gt=0, title="Профиль специалиста")
    price: float = Field(..., gt=0, title="Стоимость")
    experience_years: int = Field(0, ge=0, title="Опыт, лет")
    rating: float = Field(0.0, ge=0, le=5, title="Рейтинг")
    category_id: int = Field(..., title="Категория")


class ServiceCreate(ServiceBase):
    pass


class ServiceUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=3, max_length=200, title="Название услуги")
    description: Optional[str] = Field(None, title="Описание")
    specialist_name: Optional[str] = Field(None, min_length=2, max_length=150, title="ФИО специалиста")
    specialist_id: Optional[int] = Field(None, gt=0, title="Профиль специалиста")
    price: Optional[float] = Field(None, gt=0, title="Стоимость")
    experience_years: Optional[int] = Field(None, ge=0, title="Опыт, лет")
    rating: Optional[float] = Field(None, ge=0, le=5, title="Рейтинг")
    category_id: Optional[int] = Field(None, title="Категория")
    is_active: Optional[bool] = Field(None, title="Активна")


class ServiceRead(ServiceBase):
    id: int
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True
