from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.order import CartItem, Order, OrderItem
from app.models.user import User
from app.schemas.order import OrderCreate, OrderRead, OrderItemRead, OrderStatusUpdate
from app.auth import get_current_user, get_current_admin_user

router = APIRouter(prefix="/orders", tags=["Заявки"])


@router.post("/", response_model=OrderRead, status_code=status.HTTP_201_CREATED, summary="Оформить заявку")
def create_order(
    order_in: OrderCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cart_items = db.query(CartItem).filter(CartItem.user_id == current_user.id).all()
    if not cart_items:
        raise HTTPException(status_code=400, detail="Корзина пуста")

    total = 0.0
    for item in cart_items:
        if not item.service or not item.service.is_active:
            raise HTTPException(status_code=400, detail=f"Услуга id={item.service_id} недоступна")
        total += item.service.price * item.quantity

    order = Order(
        user_id=current_user.id,
        address=order_in.address,
        comment=order_in.comment,
        total_price=total,
        status="new",
    )
    db.add(order)
    db.flush()

    for item in cart_items:
        db.add(OrderItem(
            order_id=order.id,
            service_id=item.service_id,
            quantity=item.quantity,
            price_at_order=item.service.price,
        ))
        db.delete(item)

    db.commit()
    db.refresh(order)

    items_read = [
        OrderItemRead(
            id=oi.id,
            service_id=oi.service_id,
            quantity=oi.quantity,
            price_at_order=oi.price_at_order,
            service_title=oi.service.title if oi.service else None,
        )
        for oi in order.items
    ]
    return OrderRead(
        id=order.id,
        status=order.status,
        address=order.address,
        comment=order.comment,
        total_price=order.total_price,
        created_at=order.created_at,
        items=items_read,
    )


@router.get("/", response_model=List[OrderRead], summary="Мои заявки")
def list_my_orders(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    orders = db.query(Order).filter(Order.user_id == current_user.id).order_by(Order.id.desc()).all()
    result = []
    for order in orders:
        items_read = [
            OrderItemRead(
                id=oi.id,
                service_id=oi.service_id,
                quantity=oi.quantity,
                price_at_order=oi.price_at_order,
                service_title=oi.service.title if oi.service else None,
            )
            for oi in order.items
        ]
        result.append(OrderRead(
            id=order.id,
            status=order.status,
            address=order.address,
            comment=order.comment,
            total_price=order.total_price,
            created_at=order.created_at,
            items=items_read,
        ))
    return result


@router.get("/admin/all", response_model=List[OrderRead], summary="Все заявки для администратора")
def list_all_orders(
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    orders = db.query(Order).order_by(Order.id.desc()).all()
    result = []
    for order in orders:
        items_read = [
            OrderItemRead(
                id=oi.id,
                service_id=oi.service_id,
                quantity=oi.quantity,
                price_at_order=oi.price_at_order,
                service_title=oi.service.title if oi.service else None,
            )
            for oi in order.items
        ]
        result.append(OrderRead(
            id=order.id,
            status=order.status,
            address=order.address,
            comment=order.comment,
            total_price=order.total_price,
            created_at=order.created_at,
            items=items_read,
        ))
    return result


@router.get("/{order_id}", response_model=OrderRead, summary="Получить заявку")
def get_order(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Заявка не найдена")
    if order.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Нет доступа к этой заявке")

    items_read = [
        OrderItemRead(
            id=oi.id,
            service_id=oi.service_id,
            quantity=oi.quantity,
            price_at_order=oi.price_at_order,
            service_title=oi.service.title if oi.service else None,
        )
        for oi in order.items
    ]
    return OrderRead(
        id=order.id,
        status=order.status,
        address=order.address,
        comment=order.comment,
        total_price=order.total_price,
        created_at=order.created_at,
        items=items_read,
    )


@router.patch("/{order_id}/status", response_model=OrderRead, summary="Изменить статус заявки")
def update_order_status(
    order_id: int,
    status_in: OrderStatusUpdate,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    if status_in.status not in {"new", "in_progress", "completed", "cancelled"}:
        raise HTTPException(status_code=422, detail="Недопустимый статус заявки")
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Заявка не найдена")
    order.status = status_in.status
    db.commit()
    db.refresh(order)
    items_read = [
        OrderItemRead(
            id=item.id,
            service_id=item.service_id,
            quantity=item.quantity,
            price_at_order=item.price_at_order,
            service_title=item.service.title if item.service else None,
        )
        for item in order.items
    ]
    return OrderRead(
        id=order.id,
        status=order.status,
        address=order.address,
        comment=order.comment,
        total_price=order.total_price,
        created_at=order.created_at,
        items=items_read,
    )
