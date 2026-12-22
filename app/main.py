from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, Depends
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import inspect
from sqlalchemy.orm import Session

from app.database import engine, Base, get_db
from app.models import Certificate, Review, User, Category, Service
from app.auth import get_password_hash
from app.routers import auth, categories, services, cart, orders, profile, reviews, support

BASE_DIR = Path(__file__).resolve().parent  # папка app/


def seed_data(db: Session):
    """Начальное наполнение БД (учебные данные)"""
    if not db.query(User).filter(User.email == "admin@repair.local").first():
        db.add(User(
            email="admin@repair.local",
            hashed_password=get_password_hash("admin123"),
            full_name="Администратор",
            phone="+77001112233",
            role="admin",
        ))
    if not db.query(User).filter(User.email == "client@example.com").first():
        db.add(User(
            email="client@example.com",
            hashed_password=get_password_hash("client123"),
            full_name="Иванов Иван",
            phone="+77005556677",
            role="client",
        ))

    categories_data = [
        ("Сантехника", "Работы по сантехнике", "santehnika"),
        ("Электрика", "Электромонтажные работы", "elektrika"),
        ("Бытовая техника", "Ремонт бытовой техники", "bytovaya-tehnika"),
        ("Отделочные работы", "Штукатурка, покраска, плитка", "otdelka"),
    ]
    for name, description, slug in categories_data:
        if not db.query(Category).filter(Category.slug == slug).first():
            db.add(Category(name=name, description=description, slug=slug))
    db.flush()

    specialties = [
        {
            "email": "petrov@repair.local", "name": "Петров Алексей Викторович",
            "phone": "+77001230001", "specialties": "Сантехника, установка смесителей, устранение протечек",
            "experience": 5, "bio": "Выполняю сантехнические работы аккуратно и с предварительным согласованием стоимости.",
        },
        {
            "email": "sidorov@repair.local", "name": "Сидоров Кирилл Михайлович",
            "phone": "+77001230002", "specialties": "Электромонтаж, замена розеток, прокладка проводки",
            "experience": 8, "bio": "Специализируюсь на электромонтажных работах в квартирах и частных домах.",
        },
        {
            "email": "kozlov@repair.local", "name": "Козлов Дмитрий Иванович",
            "phone": "+77001230003", "specialties": "Ремонт стиральных машин и бытовой техники",
            "experience": 6, "bio": "Провожу диагностику и ремонт бытовой техники с объяснением причины неисправности.",
        },
        {
            "email": "morozov@repair.local", "name": "Морозов Евгений Сергеевич",
            "phone": "+77001230004", "specialties": "Плиточные и отделочные работы",
            "experience": 10, "bio": "Выполняю укладку плитки и отделку ванных комнат и кухонь.",
        },
    ]
    specialists = {}
    for item in specialties:
        specialist = db.query(User).filter(User.email == item["email"]).first()
        if not specialist:
            specialist = User(
                email=item["email"],
                hashed_password=get_password_hash("specialist123"),
                full_name=item["name"],
                phone=item["phone"],
                role="specialist",
                city="Алматы",
                specialties=item["specialties"],
                experience_years=item["experience"],
                bio=item["bio"],
                education="",
                work_schedule="Пн–Сб, 09:00–18:00",
                is_verified=True,
                public_phone=True,
            )
            db.add(specialist)
        specialists[item["email"]] = specialist
    db.flush()

    if not db.query(Service).first():
        cats = {category.slug: category for category in db.query(Category).all()}
        services_data = [
            Service(category_id=cats["santehnika"].id, title="Установка смесителя", specialist_name="Петров А.В.", specialist=specialists["petrov@repair.local"], price=8000, experience_years=5, rating=4.7, description="Установка и замена смесителей любой сложности"),
            Service(category_id=cats["santehnika"].id, title="Устранение протечки", specialist_name="Петров А.В.", specialist=specialists["petrov@repair.local"], price=5000, experience_years=5, rating=4.8, description="Поиск и устранение протечек труб"),
            Service(category_id=cats["elektrika"].id, title="Замена розетки", specialist_name="Сидоров К.М.", specialist=specialists["sidorov@repair.local"], price=3000, experience_years=8, rating=4.9, description="Замена и установка розеток и выключателей"),
            Service(category_id=cats["elektrika"].id, title="Прокладка проводки", specialist_name="Сидоров К.М.", specialist=specialists["sidorov@repair.local"], price=25000, experience_years=8, rating=4.6, description="Монтаж электропроводки в квартире"),
            Service(category_id=cats["bytovaya-tehnika"].id, title="Ремонт стиральной машины", specialist_name="Козлов Д.И.", specialist=specialists["kozlov@repair.local"], price=12000, experience_years=6, rating=4.5, description="Диагностика и ремонт стиральных машин"),
            Service(category_id=cats["otdelka"].id, title="Укладка плитки", specialist_name="Морозов Е.С.", specialist=specialists["morozov@repair.local"], price=15000, experience_years=10, rating=4.8, description="Укладка керамической плитки в ванной и кухне"),
        ]
        db.add_all(services_data)
    else:
        for service in db.query(Service).filter(Service.specialist_id.is_(None)).all():
            match = next(
                (item for item in specialties if service.specialist_name.startswith(item["name"].split()[0])),
                None,
            )
            if match:
                service.specialist = specialists[match["email"]]
    db.commit()


def ensure_schema_compatibility():
    additions = {
        "users": {
            "avatar_url": "VARCHAR(500)",
            "bio": "VARCHAR(2000)",
            "city": "VARCHAR(100)",
            "specialties": "VARCHAR(500)",
            "experience_years": "INTEGER NOT NULL DEFAULT 0",
            "education": "VARCHAR(500)",
            "work_schedule": "VARCHAR(200)",
            "is_verified": "BOOLEAN NOT NULL DEFAULT 0",
            "public_phone": "BOOLEAN NOT NULL DEFAULT 0",
        },
        "services": {"specialist_id": "INTEGER"},
    }
    with engine.begin() as connection:
        inspector = inspect(connection)
        for table_name, columns in additions.items():
            existing = {column["name"] for column in inspector.get_columns(table_name)}
            for column_name, definition in columns.items():
                if column_name not in existing:
                    connection.exec_driver_sql(
                        f"ALTER TABLE {table_name} ADD COLUMN {column_name} {definition}"
                    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Создание таблиц и начальные данные
    Base.metadata.create_all(bind=engine)
    ensure_schema_compatibility()
    db = next(get_db())
    try:
        seed_data(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="Платформа поиска специалистов по ремонту",
    description="REST API и веб-интерфейс для поиска мастеров по ремонту",
    version="1.0.0",
    lifespan=lifespan,
    openapi_tags=[
        {"name": "Аутентификация", "description": "Регистрация, вход и данные пользователя"},
        {"name": "Профиль", "description": "Личные данные, фото и публичные профили специалистов"},
        {"name": "Категории", "description": "Управление категориями услуг"},
        {"name": "Услуги", "description": "Поиск и управление услугами ремонта"},
        {"name": "Корзина", "description": "Управление услугами в корзине"},
        {"name": "Заявки", "description": "Оформление и просмотр заявок"},
    ],
    swagger_ui_parameters={
        "docExpansion": "list",
        "defaultModelsExpandDepth": -1,
        "displayRequestDuration": True,
        "persistAuthorization": True,
        "locale": "ru",
    },
)

app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))
app.state.demo_accounts = ()

app.include_router(auth.router)
app.include_router(categories.router)
app.include_router(services.router)
app.include_router(cart.router)
app.include_router(orders.router)
app.include_router(profile.router)
app.include_router(reviews.router)
app.include_router(support.router)


@app.get("/")
def index(
    request: Request,
    category_id: str = "",
    min_price: str = "",
    max_price: str = "",
    search: str = "",
    db: Session = Depends(get_db),
):
    q = db.query(Service).filter(Service.is_active == True)
    if category_id.isdigit():
        q = q.filter(Service.category_id == int(category_id))
    if min_price.isdigit():
        q = q.filter(Service.price >= int(min_price))
    if max_price.isdigit():
        q = q.filter(Service.price <= int(max_price))
    services_list = q.order_by(Service.rating.desc()).all()
    if search.strip():
        needle = search.strip().casefold()
        services_list = [s for s in services_list if needle in s.title.casefold()]
    categories_list = db.query(Category).all()
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "services": services_list,
            "categories": categories_list,
            "cat_names": {c.id: c.name for c in categories_list},
            "f": {
                "category_id": category_id,
                "min_price": min_price,
                "max_price": max_price,
                "search": search,
            },
        },
    )


@app.get("/login")
def login_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="login.html",
    )


@app.get("/register")
def register_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="register.html",
    )


@app.get("/cart")
def cart_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="cart.html",
    )


@app.get("/orders")
def orders_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="orders.html",
    )


@app.get("/profile")
def profile_page(request: Request):
    return templates.TemplateResponse(request=request, name="profile.html")


@app.get("/support")
def support_page(request: Request):
    return templates.TemplateResponse(request=request, name="support.html")


@app.get("/admin")
def admin_page(request: Request):
    return templates.TemplateResponse(request=request, name="admin.html")


@app.get("/specialists/{specialist_id}")
def specialist_page(specialist_id: int, request: Request, db: Session = Depends(get_db)):
    specialist = (
        db.query(User)
        .filter(User.id == specialist_id, User.role == "specialist", User.is_active == True)
        .first()
    )
    if not specialist:
        return templates.TemplateResponse(
            request=request,
            name="404.html",
            status_code=404,
        )
    specialist_services = (
        db.query(Service)
        .filter(Service.specialist_id == specialist.id, Service.is_active == True)
        .order_by(Service.rating.desc())
        .all()
    )
    specialist_reviews = (
        db.query(Review)
        .join(Service, Review.service_id == Service.id)
        .filter(Service.specialist_id == specialist.id)
        .order_by(Review.created_at.desc())
        .all()
    )
    average_rating = (
        sum(review.rating for review in specialist_reviews) / len(specialist_reviews)
        if specialist_reviews
        else (
            sum(service.rating for service in specialist_services) / len(specialist_services)
            if specialist_services
            else 0
        )
    )
    approved_certificates = (
        db.query(Certificate)
        .filter(
            Certificate.specialist_id == specialist.id,
            Certificate.status == "approved",
        )
        .order_by(Certificate.created_at.desc())
        .all()
    )
    return templates.TemplateResponse(
        request=request,
        name="specialist_profile.html",
        context={
            "specialist": specialist,
            "services": specialist_services,
            "average_rating": average_rating,
            "reviews": specialist_reviews,
            "certificates": approved_certificates,
        },
    )


@app.get("/service/{service_id}")
def service_page(service_id: int, request: Request, db: Session = Depends(get_db)):
    service = (
        db.query(Service)
        .filter(Service.id == service_id, Service.is_active == True)
        .first()
    )
    if not service:
        return templates.TemplateResponse(
            request=request,
            name="404.html",
            status_code=404,
        )
    return templates.TemplateResponse(
        request=request,
        name="service_detail.html",
        context={
            "service": service,
            "category": db.get(Category, service.category_id),
        },
    )
