from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


class CartItemCreate(BaseModel):
    service_id: int = Field(..., title="Услуга")
    quantity: int = Field(1, ge=1, title="Количество")


class CartItemUpdate(BaseModel):
    quantity: int = Field(..., ge=1, title="Количество")


class CartItemRead(BaseModel):
    id: int
    service_id: int
    quantity: int
    service_title: Optional[str] = None
    service_price: Optional[float] = None

    class Config:
        from_attributes = True


class OrderCreate(BaseModel):
    address: str = Field(..., min_length=5, max_length=300, title="Адрес")
    comment: Optional[str] = Field(None, title="Комментарий")


class OrderItemRead(BaseModel):
    id: int
    service_id: int
    quantity: int
    price_at_order: float
    service_title: Optional[str] = None

    class Config:
        from_attributes = True


class OrderRead(BaseModel):
    id: int
    status: str
    address: str
    comment: Optional[str] = None
    total_price: float
    created_at: datetime
    items: List[OrderItemRead] = []

    class Config:
        from_attributes = True


class OrderStatusUpdate(BaseModel):
    status: str
