from pydantic import BaseModel, Field
from typing import Literal, Optional
from datetime import datetime


class UserCreate(BaseModel):
    email: str = Field(..., min_length=5, max_length=255, title="Электронная почта")
    password: str = Field(..., min_length=6, title="Пароль")
    full_name: str = Field(..., min_length=2, max_length=150, title="ФИО")
    phone: Optional[str] = Field(None, title="Телефон")
    role: Literal["client", "specialist"] = Field("client", title="Тип аккаунта")
    city: Optional[str] = Field(None, max_length=100, title="Город")
    specialties: Optional[str] = Field(None, max_length=500, title="Специализации")
    experience_years: int = Field(0, ge=0, le=70, title="Опыт работы, лет")
    bio: Optional[str] = Field(None, max_length=2000, title="О себе")
    public_phone: bool = Field(False, title="Показывать телефон в профиле")


class UserRead(BaseModel):
    id: int
    email: str
    full_name: str
    phone: Optional[str] = None
    role: str
    is_active: bool
    created_at: datetime
    avatar_url: Optional[str] = None
    bio: Optional[str] = None
    city: Optional[str] = None
    specialties: Optional[str] = None
    experience_years: int = 0
    education: Optional[str] = None
    work_schedule: Optional[str] = None
    is_verified: bool = False
    public_phone: bool = False

    class Config:
        from_attributes = True


class UserProfileUpdate(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150)
    phone: Optional[str] = Field(None, max_length=30)
    bio: Optional[str] = Field(None, max_length=2000)
    city: Optional[str] = Field(None, max_length=100)
    specialties: Optional[str] = Field(None, max_length=500)
    experience_years: int = Field(0, ge=0, le=70)
    education: Optional[str] = Field(None, max_length=500)
    work_schedule: Optional[str] = Field(None, max_length=200)
    public_phone: bool = False


class SpecialistRead(BaseModel):
    id: int
    full_name: str
    phone: Optional[str] = None
    avatar_url: Optional[str] = None
    bio: Optional[str] = None
    city: Optional[str] = None
    specialties: Optional[str] = None
    experience_years: int = 0
    education: Optional[str] = None
    work_schedule: Optional[str] = None
    is_verified: bool = False
    created_at: datetime

    class Config:
        from_attributes = True


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    email: Optional[str] = None
