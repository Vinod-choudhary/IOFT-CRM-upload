"""Persistence and authorization contract tests for self-service profiles."""

import unittest

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.database.models  # noqa: F401
from app.core.dependencies import get_current_user, get_db
from app.database.session import Base
from app.modules.auth.routes import router as auth_router
from app.modules.users.role import Role
from app.modules.users.user import User


class MyProfilePersistenceTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine, tables=[Role.__table__, User.__table__])
        self.Session = sessionmaker(bind=self.engine, expire_on_commit=False)
        self.db = self.Session()
        self.roles = {
            name: Role(name=name)
            for name in ("ADMIN", "MANAGEMENT", "EMPLOYEE", "TRAINER_COORDINATOR", "TRAINER")
        }
        self.db.add_all(self.roles.values())
        self.db.flush()
        self.user = User(
            full_name="Initial Name",
            email="person@example.com",
            hashed_password="test-only",
            role=self.roles["ADMIN"],
            is_active=True,
        )
        self.db.add(self.user)
        self.db.commit()

        self.app = FastAPI()
        self.app.include_router(auth_router)
        self.app.dependency_overrides[get_db] = self._db_override
        self.app.dependency_overrides[get_current_user] = self._user_override
        self.client = TestClient(self.app)

    def _db_override(self):
        yield self.db

    def _user_override(self):
        return self.user

    def tearDown(self):
        self.client.close()
        self.app.dependency_overrides.clear()
        self.db.close()
        self.engine.dispose()

    def test_profile_patch_persists_and_is_returned_by_get_me(self):
        payload = {
            "full_name": "Updated Person",
            "phone": "+91 9876543210",
            "alternate_phone": "02212345678",
            "city": "Mumbai",
            "state": "Maharashtra",
            "country": "India",
            "address": "Goregaon East, Mumbai",
        }
        response = self.client.patch("/auth/me", json=payload)
        self.assertEqual(200, response.status_code, response.text)
        self.assertEqual("Updated Person", response.json()["full_name"])
        self.assertEqual("Mumbai", response.json()["city"])

        with self.Session() as verification_db:
            persisted = verification_db.get(User, self.user.id)
            self.assertEqual("Updated Person", persisted.full_name)
            self.assertEqual("+91 9876543210", persisted.phone)
            self.assertEqual("02212345678", persisted.alternate_phone)
            self.assertEqual("Goregaon East, Mumbai", persisted.address)

        get_response = self.client.get("/auth/me")
        self.assertEqual(200, get_response.status_code, get_response.text)
        self.assertEqual(payload["city"], get_response.json()["city"])

    def test_profile_patch_cannot_change_email_role_or_account_status(self):
        response = self.client.patch(
            "/auth/me",
            json={
                "full_name": "Updated Person",
                "email": "attacker@example.test",
                "role_id": 1,
                "is_active": False,
            },
        )
        self.assertEqual(422, response.status_code, response.text)
        self.db.refresh(self.user)
        self.assertEqual("person@example.com", self.user.email)
        self.assertTrue(self.user.is_active)

    def test_trainer_identity_fields_remain_protected_by_verification_workflow(self):
        self.user.role = self.roles["TRAINER"]
        self.db.commit()
        response = self.client.patch(
            "/auth/me",
            json={
                "full_name": "Changed Trainer Name",
                "phone": "9876543210",
                "alternate_phone": None,
                "city": "Mumbai",
                "state": "Maharashtra",
                "country": "India",
                "address": None,
            },
        )
        self.assertEqual(400, response.status_code, response.text)
        self.db.refresh(self.user)
        self.assertEqual("Initial Name", self.user.full_name)

    def test_blank_name_is_rejected(self):
        response = self.client.patch("/auth/me", json={"full_name": "  "})
        self.assertEqual(422, response.status_code, response.text)


if __name__ == "__main__":
    unittest.main()
