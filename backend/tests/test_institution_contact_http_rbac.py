"""HTTP-level regression tests for institution-contact authorization."""

import unittest

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.database.models
from app.core.dependencies import get_current_user, get_db
from app.database.session import Base
from app.modules.institutions.contact_routes import router as contact_router
from app.modules.institutions.institution import Institution
from app.modules.users.geographic_scope import UserGeographicScope
from app.modules.users.role import Role
from app.modules.users.user import User


class InstitutionContactHttpRBACTests(unittest.TestCase):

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
                Institution.__table__,
                UserGeographicScope.__table__,
            ],
        )

        self.session_factory = sessionmaker(
            bind=self.engine,
            expire_on_commit=False,
        )

        self.db = self.session_factory()

        role_names = (
            "ADMIN",
            "MANAGEMENT",
            "REGIONAL_MANAGER",
            "EMPLOYEE",
            "TRAINER_COORDINATOR",
        )

        self.roles = {
            name: Role(name=name)
            for name in role_names
        }

        self.db.add_all(self.roles.values())
        self.db.flush()

        self.employee = self._make_user("employee", "EMPLOYEE")
        self.other_employee = self._make_user(
            "other-employee",
            "EMPLOYEE",
        )
        self.regional_manager = self._make_user(
            "regional-manager",
            "REGIONAL_MANAGER",
        )
        self.coordinator = self._make_user(
            "coordinator",
            "TRAINER_COORDINATOR",
        )

        self.mumbai = self._make_institution(
            "Mumbai",
            "Maharashtra",
            self.employee.id,
        )

        self.delhi = self._make_institution(
            "Delhi",
            "Delhi",
            self.other_employee.id,
        )

        self.db.add(
            UserGeographicScope(
                user_id=self.regional_manager.id,
                country="India",
                state="Maharashtra",
            )
        )

        self.db.commit()

        self.app = FastAPI()
        self.app.include_router(contact_router)

        self.request_user = None

        self.app.dependency_overrides[get_db] = self._override_db
        self.app.dependency_overrides[get_current_user] = self._override_user

        self.client = TestClient(self.app)

    def tearDown(self):
        self.client.close()
        self.app.dependency_overrides.clear()
        self.db.close()
        self.engine.dispose()

    def _override_db(self):
        yield self.db

    def _override_user(self):
        return self.request_user

    def _make_user(self, name, role_name):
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

    def _make_institution(self, city, state, assigned_employee_id):
        institution = Institution(
            name=f"{city} Institution",
            institution_type="SCHOOL",
            country="India",
            state=state,
            district=city,
            city=city,
            assigned_employee_id=assigned_employee_id,
            status="ACTIVE",
            is_active=True,
        )

        self.db.add(institution)
        self.db.flush()

        return institution

    def _all_contact_operations(self, institution_id):
        base = f"/institutions/{institution_id}/contacts"

        valid_contact = {
            "full_name": "Test Contact",
            "phone": "9876543210",
        }

        return (
            ("post", base, {"json": valid_contact}),
            ("get", base, {}),
            ("get", f"{base}/1", {}),
            (
                "put",
                f"{base}/1",
                {"json": {"full_name": "Updated Contact"}},
            ),
            ("patch", f"{base}/1/archive", {}),
            ("patch", f"{base}/1/restore", {}),
        )

    def _assert_all_operations_denied(
        self,
        institution_id,
        expected_status,
    ):
        for method, path, kwargs in self._all_contact_operations(
            institution_id
        ):
            with self.subTest(
                method=method,
                path=path,
                role=self.request_user.role.name,
            ):
                response = getattr(self.client, method)(
                    path,
                    **kwargs,
                )

                self.assertEqual(
                    expected_status,
                    response.status_code,
                    response.text,
                )

    def test_employee_cannot_http_access_another_employees_institution_contacts(self):
        self.request_user = self.employee

        self._assert_all_operations_denied(
            self.delhi.id,
            404,
        )

    def test_regional_manager_cannot_http_access_another_region_contacts(self):
        self.request_user = self.regional_manager

        self._assert_all_operations_denied(
            self.delhi.id,
            404,
        )

    def test_trainer_coordinator_is_denied_by_http_role_dependency(self):
        self.request_user = self.coordinator

        self._assert_all_operations_denied(
            self.mumbai.id,
            403,
        )

    def test_regional_manager_without_scope_is_denied_over_http(self):
        self.db.query(UserGeographicScope).filter(
            UserGeographicScope.user_id == self.regional_manager.id
        ).delete()

        self.db.commit()

        self.request_user = self.regional_manager

        self._assert_all_operations_denied(
            self.mumbai.id,
            404,
        )


if __name__ == "__main__":
    unittest.main()