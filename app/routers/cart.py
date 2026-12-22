from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.order import CartItem
from app.models.service import Service
from app.models.user import User
from app.schemas.order import CartItemCreate, CartItemUpdate, CartItemRead
from app.auth import get_current_user

router = APIRouter(prefix="/cart", tags=["Корзина"])


@router.get("/", response_model=List[CartItemRead], summary="Просмотреть корзину")
def get_cart(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items = db.query(CartItem).filter(CartItem.user_id == current_user.id).all()
    result = []
    for item in items:
        result.append(CartItemRead(
            id=item.id,
            service_id=item.service_id,
            quantity=item.quantity,
            service_title=item.service.title if item.service else None,
            service_price=item.service.price if item.service else None,
        ))
    return result


@router.post("/", response_model=CartItemRead, status_code=status.HTTP_201_CREATED, summary="Добавить в корзину")
def add_to_cart(
    item_in: CartItemCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    service = db.query(Service).filter(Service.id == item_in.service_id, Service.is_active == True).first()
    if not service:
        raise HTTPException(status_code=404, detail="Услуга не найдена")

    existing = db.query(CartItem).filter(
        CartItem.user_id == current_user.id,
        CartItem.service_id == item_in.service_id
    ).first()

    if existing:
        existing.quantity += item_in.quantity
        db.commit()
        db.refresh(existing)
        item = existing
    else:
        item = CartItem(
            user_id=current_user.id,
            service_id=item_in.service_id,
            quantity=item_in.quantity,
        )
        db.add(item)
        db.commit()
        db.refresh(item)

    return CartItemRead(
        id=item.id,
        service_id=item.service_id,
        quantity=item.quantity,
        service_title=service.title,
        service_price=service.price,
    )


@router.put("/{item_id}", response_model=CartItemRead, summary="Изменить позицию корзины")
def update_cart_item(
    item_id: int,
    item_in: CartItemUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = db.query(CartItem).filter(
        CartItem.id == item_id,
        CartItem.user_id == current_user.id
    ).first()
    if not item:
        raise HTTPException(status_code=404, detail="Позиция корзины не найдена")
    item.quantity = item_in.quantity
    db.commit()
    db.refresh(item)
    return CartItemRead(
        id=item.id,
        service_id=item.service_id,
        quantity=item.quantity,
        service_title=item.service.title if item.service else None,
        service_price=item.service.price if item.service else None,
    )


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Удалить позицию из корзины")
def remove_from_cart(
    item_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = db.query(CartItem).filter(
        CartItem.id == item_id,
        CartItem.user_id == current_user.id
    ).first()
    if not item:
        raise HTTPException(status_code=404, detail="Позиция корзины не найдена")
    db.delete(item)
    db.commit()
    return None
