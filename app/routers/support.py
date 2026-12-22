from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.auth import get_current_admin_user, get_current_user
from app.database import get_db, utc_now
from app.models.support import SupportMessage, SupportTicket
from app.models.user import User
from app.schemas.support import (
    SupportMessageCreate,
    SupportMessageRead,
    SupportStatusUpdate,
    SupportTicketCreate,
    SupportTicketRead,
)

router = APIRouter(prefix="/support/tickets", tags=["Поддержка"])


def ticket_response(ticket: SupportTicket) -> SupportTicketRead:
    return SupportTicketRead(
        id=ticket.id,
        user_id=ticket.user_id,
        user_name=ticket.user.full_name,
        user_email=ticket.user.email,
        subject=ticket.subject,
        status=ticket.status,
        created_at=ticket.created_at,
        updated_at=ticket.updated_at,
        messages=[
            SupportMessageRead(
                id=message.id,
                sender_id=message.sender_id,
                sender_name=message.sender.full_name,
                is_staff=message.sender.role == "admin",
                body=message.body,
                created_at=message.created_at,
            )
            for message in ticket.messages
        ],
    )


def get_ticket_for_user(ticket_id: int, current_user: User, db: Session) -> SupportTicket:
    ticket = (
        db.query(SupportTicket)
        .options(
            joinedload(SupportTicket.user),
            joinedload(SupportTicket.messages).joinedload(SupportMessage.sender),
        )
        .filter(SupportTicket.id == ticket_id)
        .first()
    )
    if not ticket:
        raise HTTPException(status_code=404, detail="Обращение не найдено")
    if current_user.role != "admin" and ticket.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Нет доступа к этому обращению")
    return ticket


@router.post("/", response_model=SupportTicketRead, status_code=status.HTTP_201_CREATED)
def create_ticket(
    ticket_in: SupportTicketCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not ticket_in.subject.strip() or not ticket_in.message.strip():
        raise HTTPException(status_code=422, detail="Тема и текст обращения не могут быть пустыми")
    ticket = SupportTicket(user_id=current_user.id, subject=ticket_in.subject.strip())
    ticket.messages.append(
        SupportMessage(sender_id=current_user.id, body=ticket_in.message.strip())
    )
    db.add(ticket)
    db.commit()
    ticket = get_ticket_for_user(ticket.id, current_user, db)
    return ticket_response(ticket)


@router.get("/", response_model=list[SupportTicketRead])
def list_tickets(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(SupportTicket).options(
        joinedload(SupportTicket.user),
        joinedload(SupportTicket.messages).joinedload(SupportMessage.sender),
    )
    if current_user.role != "admin":
        query = query.filter(SupportTicket.user_id == current_user.id)
    tickets = query.order_by(SupportTicket.updated_at.desc()).all()
    return [ticket_response(ticket) for ticket in tickets]


@router.get("/{ticket_id}", response_model=SupportTicketRead)
def read_ticket(
    ticket_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return ticket_response(get_ticket_for_user(ticket_id, current_user, db))


@router.post("/{ticket_id}/messages", response_model=SupportTicketRead)
def add_message(
    ticket_id: int,
    message_in: SupportMessageCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ticket = get_ticket_for_user(ticket_id, current_user, db)
    if not message_in.body.strip():
        raise HTTPException(status_code=422, detail="Сообщение не может быть пустым")
    if ticket.status == "closed" and current_user.role != "admin":
        raise HTTPException(status_code=409, detail="Обращение закрыто; создайте новое")
    ticket.messages.append(
        SupportMessage(sender_id=current_user.id, body=message_in.body.strip())
    )
    ticket.updated_at = utc_now()
    if current_user.role == "admin" and ticket.status != "closed":
        ticket.status = "in_progress"
    db.commit()
    ticket = get_ticket_for_user(ticket.id, current_user, db)
    return ticket_response(ticket)


@router.patch("/{ticket_id}/status", response_model=SupportTicketRead)
def update_ticket_status(
    ticket_id: int,
    status_in: SupportStatusUpdate,
    current_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    ticket = get_ticket_for_user(ticket_id, current_user, db)
    ticket.status = status_in.status
    ticket.updated_at = utc_now()
    db.commit()
    ticket = get_ticket_for_user(ticket.id, current_user, db)
    return ticket_response(ticket)
