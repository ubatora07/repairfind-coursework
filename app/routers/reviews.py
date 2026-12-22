from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models.order import Order, OrderItem
from app.models.review import Review
from app.models.service import Service
from app.models.user import User
from app.schemas.review import ReviewCreate, ReviewRead

router = APIRouter(prefix="/reviews", tags=["Отзывы"])


@router.post("/", response_model=ReviewRead, status_code=status.HTTP_201_CREATED)
def create_review(
    review_in: ReviewCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role != "client":
        raise HTTPException(status_code=403, detail="Оставлять отзывы могут только клиенты")

    order = (
        db.query(Order)
        .filter(
            Order.id == review_in.order_id,
            Order.user_id == current_user.id,
        )
        .first()
    )
    if not order:
        raise HTTPException(status_code=404, detail="Заявка не найдена")
    if order.status != "completed":
        raise HTTPException(status_code=400, detail="Оставить отзыв можно после выполнения заявки")

    order_item = (
        db.query(OrderItem)
        .filter(
            OrderItem.order_id == order.id,
            OrderItem.service_id == review_in.service_id,
        )
        .first()
    )
    if not order_item:
        raise HTTPException(status_code=400, detail="Услуга не входит в эту заявку")
    existing_review = (
        db.query(Review)
        .filter(
            Review.order_id == order.id,
            Review.service_id == review_in.service_id,
            Review.user_id == current_user.id,
        )
        .first()
    )
    if existing_review:
        raise HTTPException(status_code=409, detail="Вы уже оставили отзыв на эту услугу")

    service = db.get(Service, review_in.service_id)
    if not service:
        raise HTTPException(status_code=404, detail="Услуга не найдена")
    review = Review(
        user_id=current_user.id,
        service_id=review_in.service_id,
        order_id=order.id,
        rating=review_in.rating,
        comment=review_in.comment.strip() if review_in.comment else None,
    )
    db.add(review)
    db.flush()
    service.rating = (
        db.query(func.avg(Review.rating))
        .filter(Review.service_id == service.id)
        .scalar()
        or 0
    )
    db.commit()
    db.refresh(review)
    return ReviewRead(
        id=review.id,
        order_id=review.order_id,
        service_id=review.service_id,
        rating=review.rating,
        comment=review.comment,
        author_name=current_user.full_name,
        created_at=review.created_at,
    )


@router.get("/mine", response_model=list[ReviewRead])
def list_my_reviews(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    reviews = (
        db.query(Review)
        .filter(Review.user_id == current_user.id)
        .order_by(Review.created_at.desc())
        .all()
    )
    return [
        ReviewRead(
            id=review.id,
            order_id=review.order_id,
            service_id=review.service_id,
            rating=review.rating,
            comment=review.comment,
            author_name=current_user.full_name,
            created_at=review.created_at,
        )
        for review in reviews
    ]


@router.get("/specialist/{specialist_id}", response_model=list[ReviewRead])
def list_specialist_reviews(
    specialist_id: int,
    db: Session = Depends(get_db),
):
    specialist = (
        db.query(User)
        .filter(User.id == specialist_id, User.role == "specialist", User.is_active.is_(True))
        .first()
    )
    if not specialist:
        raise HTTPException(status_code=404, detail="Профиль специалиста не найден")
    reviews = (
        db.query(Review)
        .join(Service, Review.service_id == Service.id)
        .filter(Service.specialist_id == specialist.id)
        .order_by(Review.created_at.desc())
        .all()
    )
    return [
        ReviewRead(
            id=review.id,
            order_id=review.order_id,
            service_id=review.service_id,
            rating=review.rating,
            comment=review.comment,
            author_name=review.author.full_name,
            created_at=review.created_at,
        )
        for review in reviews
    ]
