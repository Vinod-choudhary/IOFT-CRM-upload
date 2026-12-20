"""HTTP-level tests for notification role access and recipient isolation."""

import unittest

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.database.models
from app.core.dependencies import get_current_user, get_db
from app.database.session import Base
from app.modules.notifications.models import Notification
from app.modules.notifications.preferences import NotificationPreference
from app.modules.notifications.routes import router as notification_router
from app.modules.users.role import Role
from app.modules.users.user import User


class NotificationHttpRBACTests(unittest.TestCase):

    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )

        Base.metadata.create_all(
            self.engine,
            tables=[
                Role.__table__,
                User.__table__,
                Notification.__table__,
                NotificationPreference.__table__,
            ],
        )

        self.session_factory = sessionmaker(
            bind=self.engine,
            expire_on_commit=False,
        )

        self.db = self.session_factory()

        self.roles = {
            name: Role(name=name)
            for name in (
                "ADMIN",
                "MANAGEMENT",
                "REGIONAL_MANAGER",
                "EMPLOYEE",
                "TRAINER_COORDINATOR",
                "TRAINER",
                "INSTITUTIONAL_COORDINATOR",
            )
        }

        self.db.add_all(self.roles.values())
        self.db.flush()

        self.owner = self._user("owner", "EMPLOYEE")
        self.other = self._user("other", "EMPLOYEE")
        self.denied_user = self._user(
            "institutional-coordinator",
            "INSTITUTIONAL_COORDINATOR",
        )

        self.notification = Notification(
            recipient_user_id=self.owner.id,
            title="Private notice",
            message="Only the recipient can access this.",
            category="ACCOUNT",
            status="ACTIVE",
            is_read=False,
        )

        self.db.add(self.notification)
        self.db.commit()

        self.app = FastAPI()
        self.app.include_router(notification_router)

        self.current_user = self.owner

        self.app.dependency_overrides[get_db] = self._db_override
        self.app.dependency_overrides[get_current_user] = self._user_override

        self.client = TestClient(self.app)

    def _user(self, name, role_name):
        user = User(
            full_name=name,
            email=f"{name}@example.com",
            hashed_password="test-only",
            role=self.roles[role_name],
            is_active=True,
        )

        self.db.add(user)
        self.db.flush()

        return user

    def _db_override(self):
        yield self.db

    def _user_override(self):
        return self.current_user

    def tearDown(self):
        self.client.close()
        self.app.dependency_overrides.clear()
        self.db.close()
        self.engine.dispose()

    def test_list_and_unread_count_are_limited_to_authenticated_recipient(self):
        self.current_user = self.owner

        response = self.client.get("/notifications/")
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["total"], 1)

        self.current_user = self.other

        response = self.client.get("/notifications/")
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["total"], 0)

        response = self.client.get("/notifications/unread-count")
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["unread_count"], 0)

    def test_other_user_cannot_read_change_or_clear_notification(self):
        self.current_user = self.other
        notification_id = self.notification.id

        requests = (
            ("patch", f"/notifications/{notification_id}/read"),
            ("patch", f"/notifications/{notification_id}/unread"),
            ("delete", f"/notifications/{notification_id}"),
        )

        for method, path in requests:
            with self.subTest(method=method, path=path):
                response = getattr(self.client, method)(path)
                self.assertEqual(response.status_code, 404, response.text)

        self.db.refresh(self.notification)

        self.assertEqual(self.notification.status, "ACTIVE")
        self.assertFalse(self.notification.is_read)

    def test_notification_preferences_are_per_user(self):
        self.current_user = self.owner

        payload = {
            "preferences": [
                {
                    "category": "ACCOUNT",
                    "in_app_enabled": False,
                }
            ]
        }

        response = self.client.put(
            "/notifications/preferences",
            json=payload,
        )

        self.assertEqual(response.status_code, 200, response.text)

        self.current_user = self.other

        response = self.client.get("/notifications/preferences")

        self.assertEqual(response.status_code, 200, response.text)

        account = next(
            item
            for item in response.json()["preferences"]
            if item["category"] == "ACCOUNT"
        )

        self.assertTrue(account["in_app_enabled"])

    def test_unlisted_role_is_denied(self):
        self.current_user = self.denied_user

        for path in (
            "/notifications/",
            "/notifications/unread-count",
            "/notifications/preferences",
        ):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(403, response.status_code, response.text)


if __name__ == "__main__":
    unittest.main()