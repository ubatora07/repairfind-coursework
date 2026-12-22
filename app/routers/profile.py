from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.auth import get_current_admin_user, get_current_user
from app.database import get_db
from app.models.certificate import Certificate
from app.models.service import Service
from app.models.user import User
from app.schemas.certificate import (
    AdminCertificateRead,
    CertificateRead,
    CertificateReviewUpdate,
)
from app.schemas.service import ServiceRead
from app.schemas.user import SpecialistRead, UserProfileUpdate, UserRead

router = APIRouter(prefix="/profile", tags=["Профиль"])
UPLOAD_DIR = Path(__file__).resolve().parent.parent / "static" / "uploads" / "profiles"
CERTIFICATE_DIR = Path(__file__).resolve().parent.parent / "private_uploads" / "certificates"
MAX_AVATAR_SIZE = 5 * 1024 * 1024
MAX_CERTIFICATE_SIZE = 10 * 1024 * 1024
IMAGE_SIGNATURES = {
    "image/jpeg": lambda data: data.startswith(b"\xff\xd8\xff"),
    "image/png": lambda data: data.startswith(b"\x89PNG\r\n\x1a\n"),
    "image/webp": lambda data: len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP",
}
IMAGE_EXTENSIONS = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
CERTIFICATE_FORMATS = {
    "application/pdf": (".pdf", lambda data: data.startswith(b"%PDF-")),
    **{
        content_type: (extension, signature_check)
        for content_type, extension, signature_check in (
            ("image/jpeg", ".jpg", IMAGE_SIGNATURES["image/jpeg"]),
            ("image/png", ".png", IMAGE_SIGNATURES["image/png"]),
            ("image/webp", ".webp", IMAGE_SIGNATURES["image/webp"]),
        )
    },
}


@router.get("/me", response_model=UserRead, summary="Мой профиль")
def read_profile(current_user: User = Depends(get_current_user)):
    return current_user


@router.patch("/me", response_model=UserRead, summary="Обновить профиль")
def update_profile(
    profile_in: UserProfileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    for field, value in profile_in.model_dump().items():
        setattr(current_user, field, value)
    db.commit()
    db.refresh(current_user)
    return current_user


@router.post("/avatar", response_model=UserRead, summary="Загрузить фото профиля")
async def upload_avatar(
    image: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    content_type = image.content_type or ""
    signature_check = IMAGE_SIGNATURES.get(content_type)
    if not signature_check:
        raise HTTPException(status_code=415, detail="Поддерживаются только изображения JPEG, PNG и WebP")

    contents = await image.read(MAX_AVATAR_SIZE + 1)
    if len(contents) > MAX_AVATAR_SIZE:
        raise HTTPException(status_code=413, detail="Размер фото не должен превышать 5 МБ")
    if not signature_check(contents):
        raise HTTPException(status_code=415, detail="Файл не является корректным изображением выбранного формата")

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid4().hex}{IMAGE_EXTENSIONS[content_type]}"
    (UPLOAD_DIR / filename).write_bytes(contents)
    current_user.avatar_url = f"/static/uploads/profiles/{filename}"
    db.commit()
    db.refresh(current_user)
    return current_user


@router.get("/certificates", response_model=list[CertificateRead], summary="Мои сертификаты")
def list_my_certificates(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role != "specialist":
        raise HTTPException(status_code=403, detail="Сертификаты доступны только специалистам")
    return (
        db.query(Certificate)
        .filter(Certificate.specialist_id == current_user.id)
        .order_by(Certificate.created_at.desc())
        .all()
    )


@router.post(
    "/certificates",
    response_model=CertificateRead,
    status_code=201,
    summary="Загрузить сертификат на проверку",
)
async def upload_certificate(
    title: str = Form(..., min_length=2, max_length=200),
    issuer: str = Form("", max_length=200),
    document: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role != "specialist":
        raise HTTPException(status_code=403, detail="Загружать сертификаты могут только специалисты")

    content_type = document.content_type or ""
    file_format = CERTIFICATE_FORMATS.get(content_type)
    if not file_format:
        raise HTTPException(status_code=415, detail="Поддерживаются только PDF, JPEG, PNG и WebP")

    contents = await document.read(MAX_CERTIFICATE_SIZE + 1)
    if len(contents) > MAX_CERTIFICATE_SIZE:
        raise HTTPException(status_code=413, detail="Размер документа не должен превышать 10 МБ")
    extension, signature_check = file_format
    if not signature_check(contents):
        raise HTTPException(status_code=415, detail="Содержимое файла не соответствует выбранному формату")

    CERTIFICATE_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid4().hex}{extension}"
    file_path = CERTIFICATE_DIR / filename
    file_path.write_bytes(contents)
    certificate = Certificate(
        specialist_id=current_user.id,
        title=title.strip(),
        issuer=issuer.strip() or None,
        file_path=str(file_path),
    )
    try:
        db.add(certificate)
        db.commit()
        db.refresh(certificate)
    except SQLAlchemyError:
        db.rollback()
        file_path.unlink(missing_ok=True)
        raise
    return certificate


@router.get("/certificates/{certificate_id}/file", summary="Скачать документ сертификата")
def download_certificate(
    certificate_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    certificate = db.get(Certificate, certificate_id)
    if not certificate:
        raise HTTPException(status_code=404, detail="Сертификат не найден")
    if current_user.role != "admin" and certificate.specialist_id != current_user.id:
        raise HTTPException(status_code=403, detail="Нет доступа к этому документу")
    file_path = Path(certificate.file_path)
    if not file_path.is_file():
        raise HTTPException(status_code=404, detail="Файл сертификата не найден")
    return FileResponse(file_path, filename=f"certificate-{certificate.id}{file_path.suffix}")


@router.delete("/certificates/{certificate_id}", status_code=204, summary="Удалить свой сертификат")
def delete_certificate(
    certificate_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    certificate = db.get(Certificate, certificate_id)
    if not certificate:
        raise HTTPException(status_code=404, detail="Сертификат не найден")
    if current_user.role != "specialist" or certificate.specialist_id != current_user.id:
        raise HTTPException(status_code=403, detail="Удалить можно только свой сертификат")
    file_path = Path(certificate.file_path)
    db.delete(certificate)
    current_user.is_verified = (
        db.query(Certificate)
        .filter(
            Certificate.specialist_id == current_user.id,
            Certificate.status == "approved",
            Certificate.id != certificate_id,
        )
        .first()
        is not None
    )
    db.commit()
    if file_path.is_file():
        file_path.unlink()
    return None


@router.get(
    "/admin/certificates",
    response_model=list[AdminCertificateRead],
    summary="Сертификаты на модерации",
)
def list_certificates_for_review(
    status: str = "pending",
    _admin_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    if status not in {"pending", "approved", "rejected", "all"}:
        raise HTTPException(status_code=422, detail="Недопустимый статус сертификата")
    query = db.query(Certificate).join(User, Certificate.specialist_id == User.id)
    if status != "all":
        query = query.filter(Certificate.status == status)
    certificates = query.order_by(Certificate.created_at.asc()).all()
    return [
        AdminCertificateRead(
            id=certificate.id,
            title=certificate.title,
            issuer=certificate.issuer,
            status=certificate.status,
            rejection_reason=certificate.rejection_reason,
            created_at=certificate.created_at,
            specialist_id=certificate.specialist_id,
            specialist_name=certificate.specialist.full_name,
            specialist_email=certificate.specialist.email,
            file_url=f"/profile/certificates/{certificate.id}/file",
        )
        for certificate in certificates
    ]


@router.patch(
    "/admin/certificates/{certificate_id}",
    response_model=CertificateRead,
    summary="Подтвердить или отклонить сертификат",
)
def review_certificate(
    certificate_id: int,
    review: CertificateReviewUpdate,
    _admin_user: User = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    certificate = db.get(Certificate, certificate_id)
    if not certificate:
        raise HTTPException(status_code=404, detail="Сертификат не найден")
    if review.status == "rejected" and not (review.rejection_reason or "").strip():
        raise HTTPException(status_code=422, detail="Укажите причину отклонения")
    certificate.status = review.status
    certificate.rejection_reason = (
        review.rejection_reason.strip()
        if review.status == "rejected" and review.rejection_reason
        else None
    )
    approved_certificate_exists = (
        db.query(Certificate)
        .filter(
            Certificate.specialist_id == certificate.specialist_id,
            Certificate.status == "approved",
        )
        .first()
        is not None
    )
    certificate.specialist.is_verified = approved_certificate_exists
    db.commit()
    db.refresh(certificate)
    return certificate


@router.get("/specialists/{specialist_id}", summary="Публичный профиль специалиста")
def read_specialist(specialist_id: int, db: Session = Depends(get_db)):
    specialist = (
        db.query(User)
        .filter(User.id == specialist_id, User.role == "specialist", User.is_active == True)
        .first()
    )
    if not specialist:
        raise HTTPException(status_code=404, detail="Профиль специалиста не найден")
    services = (
        db.query(Service)
        .filter(
            Service.specialist_id == specialist.id,
            Service.is_active == True,
        )
        .order_by(Service.rating.desc())
        .all()
    )
    profile = SpecialistRead.model_validate(specialist)
    if not specialist.public_phone:
        profile.phone = None
    profile_certificates = (
        db.query(Certificate)
        .filter(
            Certificate.specialist_id == specialist.id,
            Certificate.status == "approved",
        )
        .order_by(Certificate.created_at.desc())
        .all()
    )
    return {
        "profile": profile,
        "services": [ServiceRead.model_validate(service) for service in services],
        "certificates": [CertificateRead.model_validate(item) for item in profile_certificates],
    }
