import asyncio
import tempfile
import unittest
from io import BytesIO
from pathlib import Path

from fastapi import HTTPException, UploadFile
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from starlette.datastructures import Headers

from app.database import Base
from app.models import Category, Certificate, Order, OrderItem, Review, Service, User
from app.routers import profile as profile_router
from app.routers import reviews as reviews_router
from app.routers import support as support_router
from app.routers import orders as orders_router
from app.schemas.certificate import CertificateReviewUpdate
from app.schemas.order import OrderStatusUpdate
from app.schemas.review import ReviewCreate
from app.schemas.support import SupportMessageCreate, SupportStatusUpdate, SupportTicketCreate


class ExtendedFeatureTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.session = sessionmaker(bind=self.engine)()

        self.admin = User(
            email="admin@example.test",
            hashed_password="hash",
            full_name="Администратор",
            role="admin",
        )
        self.client = User(
            email="client@example.test",
            hashed_password="hash",
            full_name="Клиент",
            role="client",
        )
        self.other_client = User(
            email="other@example.test",
            hashed_password="hash",
            full_name="Другой клиент",
            role="client",
        )
        self.specialist = User(
            email="specialist@example.test",
            hashed_password="hash",
            full_name="Специалист",
            role="specialist",
        )
        self.category = Category(name="Ремонт", description="Тест", slug="test-repair")
        self.session.add_all([self.admin, self.client, self.other_client, self.specialist, self.category])
        self.session.flush()

        self.service = Service(
            category_id=self.category.id,
            title="Установка смесителя",
            specialist_name=self.specialist.full_name,
            specialist_id=self.specialist.id,
            price=1000,
            rating=0,
        )
        self.session.add(self.service)
        self.session.flush()
        self.order = Order(
            user_id=self.client.id,
            status="new",
            address="Тестовый адрес",
            total_price=1000,
        )
        self.session.add(self.order)
        self.session.flush()
        self.session.add(
            OrderItem(
                order_id=self.order.id,
                service_id=self.service.id,
                quantity=1,
                price_at_order=1000,
            )
        )
        self.session.commit()

    def tearDown(self):
        self.session.close()
        self.engine.dispose()

    def test_review_requires_completed_order_and_cannot_be_duplicated(self):
        review_in = ReviewCreate(
            order_id=self.order.id,
            service_id=self.service.id,
            rating=5,
            comment="Отличная работа",
        )
        with self.assertRaises(HTTPException) as incomplete_order:
            reviews_router.create_review(review_in, self.client, self.session)
        self.assertEqual(incomplete_order.exception.status_code, 400)

        completed_order = orders_router.update_order_status(
            self.order.id,
            OrderStatusUpdate(status="completed"),
            self.admin,
            self.session,
        )
        self.assertEqual(completed_order.status, "completed")
        review = reviews_router.create_review(review_in, self.client, self.session)
        self.assertEqual(review.rating, 5)
        self.assertEqual(self.session.get(Service, self.service.id).rating, 5)
        self.assertEqual(self.session.query(Review).count(), 1)

        with self.assertRaises(HTTPException) as duplicate:
            reviews_router.create_review(review_in, self.client, self.session)
        self.assertEqual(duplicate.exception.status_code, 409)

    def test_certificate_upload_and_admin_approval_verify_specialist(self):
        original_dir = profile_router.CERTIFICATE_DIR
        with tempfile.TemporaryDirectory() as temp_dir:
            profile_router.CERTIFICATE_DIR = Path(temp_dir)
            self.addCleanup(setattr, profile_router, "CERTIFICATE_DIR", original_dir)
            uploaded_file = UploadFile(
                filename="certificate.pdf",
                file=BytesIO(b"%PDF-1.7\ncertificate"),
                headers=Headers({"content-type": "application/pdf"}),
            )
            certificate = asyncio.run(
                profile_router.upload_certificate(
                    title="Сертификат специалиста",
                    issuer="Учебный центр",
                    document=uploaded_file,
                    db=self.session,
                    current_user=self.specialist,
                )
            )
            stored_certificate = self.session.get(Certificate, certificate.id)
            self.assertEqual(stored_certificate.status, "pending")
            self.assertTrue(Path(stored_certificate.file_path).is_file())

            approved = profile_router.review_certificate(
                certificate.id,
                CertificateReviewUpdate(status="approved"),
                self.admin,
                self.session,
            )
            self.assertEqual(approved.status, "approved")
            self.assertTrue(self.specialist.is_verified)

    def test_support_ticket_access_and_admin_reply(self):
        ticket = support_router.create_ticket(
            SupportTicketCreate(subject="Вопрос по заявке", message="Нужна помощь"),
            self.client,
            self.session,
        )
        with self.assertRaises(HTTPException) as forbidden:
            support_router.get_ticket_for_user(ticket.id, self.other_client, self.session)
        self.assertEqual(forbidden.exception.status_code, 403)

        replied_ticket = support_router.add_message(
            ticket.id,
            SupportMessageCreate(body="Мы проверим вашу заявку"),
            self.admin,
            self.session,
        )
        self.assertEqual(len(replied_ticket.messages), 2)
        self.assertTrue(replied_ticket.messages[-1].is_staff)

        closed_ticket = support_router.update_ticket_status(
            ticket.id,
            SupportStatusUpdate(status="closed"),
            self.admin,
            self.session,
        )
        self.assertEqual(closed_ticket.status, "closed")


if __name__ == "__main__":
    unittest.main()
