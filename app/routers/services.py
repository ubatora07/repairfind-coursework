from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.service import Service
from app.models.user import User
from app.schemas.service import ServiceCreate, ServiceUpdate, ServiceRead
from app.auth import get_current_admin_user

router = APIRouter(prefix="/services", tags=["Услуги"])


@router.get("/", response_model=List[ServiceRead], summary="Список услуг")
def list_services(
    skip: int = 0,
    limit: int = Query(12, ge=1, le=100),
    category_id: Optional[int] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
):
    query = db.query(Service).filter(Service.is_active == True)
    if category_id is not None:
        query = query.filter(Service.category_id == category_id)
    if min_price is not None:
        query = query.filter(Service.price >= min_price)
    if max_price is not None:
        query = query.filter(Service.price <= max_price)
    if search:
        query = query.filter(Service.title.ilike(f"%{search}%"))
    return query.order_by(Service.id.desc()).offset(skip).limit(limit).all()


@router.get("/{service_id}", response_model=ServiceRead, summary="Получить услугу")
def get_service(service_id: int, db: Session = Depends(get_db)):
    service = db.query(Service).filter(Service.id == service_id, Service.is_active == True).first()
    if not service:
        raise HTTPException(status_code=404, detail="Услуга не найдена")
    return service


@router.post("/", response_model=ServiceRead, status_code=status.HTTP_201_CREATED, summary="Создать услугу")
def create_service(
    service_in: ServiceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
):
    service_data = service_in.model_dump()
    specialist_id = service_data.get("specialist_id")
    if specialist_id is not None:
        specialist = db.get(User, specialist_id)
        if not specialist or specialist.role != "specialist":
            raise HTTPException(status_code=400, detail="Профиль специалиста не найден")
    service = Service(**service_data)
    db.add(service)
    db.commit()
    db.refresh(service)
    return service


@router.put("/{service_id}", response_model=ServiceRead, summary="Изменить услугу")
def update_service(
    service_id: int,
    service_in: ServiceUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
):
    service = db.query(Service).filter(Service.id == service_id).first()
    if not service:
        raise HTTPException(status_code=404, detail="Услуга не найдена")
    data = service_in.model_dump(exclude_unset=True)
    if data.get("specialist_id") is not None:
        specialist = db.get(User, data["specialist_id"])
        if not specialist or specialist.role != "specialist":
            raise HTTPException(status_code=400, detail="Профиль специалиста не найден")
    for field, value in data.items():
        setattr(service, field, value)
    db.commit()
    db.refresh(service)
    return service


@router.delete("/{service_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Удалить услугу")
def delete_service(
    service_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
):
    service = db.query(Service).filter(Service.id == service_id).first()
    if not service:
        raise HTTPException(status_code=404, detail="Услуга не найдена")
    service.is_active = False  # мягкое удаление
    db.commit()
    return None
