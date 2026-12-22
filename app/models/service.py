from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, utc_now

if TYPE_CHECKING:
    from app.models.category import Category
    from app.models.order import CartItem, OrderItem
    from app.models.review import Review
    from app.models.user import User


class Service(Base):
    __tablename__ = "services"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    specialist_name: Mapped[str] = mapped_column(String(150), nullable=False)
    specialist_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    price: Mapped[float] = mapped_column(Float, nullable=False)
    experience_years: Mapped[int] = mapped_column(Integer, default=0, nullable=True)
    rating: Mapped[float] = mapped_column(Float, default=0.0, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=True)

    category: Mapped[Category] = relationship(back_populates="services")
    specialist: Mapped[User | None] = relationship(back_populates="services")
    cart_items: Mapped[list[CartItem]] = relationship(back_populates="service")
    order_items: Mapped[list[OrderItem]] = relationship(back_populates="service")
    reviews: Mapped[list[Review]] = relationship(
        back_populates="service", cascade="all, delete-orphan"
    )
