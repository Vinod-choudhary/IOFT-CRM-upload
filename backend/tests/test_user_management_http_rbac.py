"""HTTP-level guard tests for administrative user-management endpoints."""

import unittest

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.database.models  # noqa: F401
from app.core.dependencies import get_current_user, get_db
from app.database.session import Base
from app.modules.users.role import Role
from app.modules.users.routes import router as users_router
from app.modules.users.user import User


class UserManagementHttpRBACTests(unittest.TestCase):

    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )

        Base.metadata.create_all(
            self.engine,
            tables=[Role.__table__, User.__table__],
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
            )
        }

        self.db.add_all(self.roles.values())
        self.db.flush()

        self.admin = self._user("admin", "ADMIN")
        self.non_admin = self._user("manager", "MANAGEMENT")

        self.db.commit()

        self.current_user = self.non_admin

        self.app = FastAPI()
        self.app.include_router(users_router)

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

    def test_non_admin_cannot_list_users_or_roles_or_view_user(self):
        paths = (
            "/users",
            "/users/roles",
            f"/users/{self.admin.id}",
            f"/users/{self.admin.id}/geographic-scopes",
        )

        for path in paths:
            with self.subTest(path=path):
                response = self.client.get(path)

                self.assertEqual(
                    403,
                    response.status_code,
                    response.text,
                )

    def test_admin_can_list_users_and_roles(self):
        self.current_user = self.admin

        users_response = self.client.get("/users")
        roles_response = self.client.get("/users/roles")

        self.assertEqual(200, users_response.status_code, users_response.text)
        self.assertEqual(200, roles_response.status_code, roles_response.text)


if __name__ == "__main__":
    unittest.main()