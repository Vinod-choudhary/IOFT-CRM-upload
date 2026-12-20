import unittest

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.session import Base
import app.database.models
from app.modules.institutions.institution import Institution
from app.modules.institutions.contact_routes import CONTACT_ROLES, authorize_institution_scope
from app.modules.users.geographic_scope import UserGeographicScope
from app.modules.users.role import Role
from app.modules.users.user import User


class InstitutionContactAuthorizationTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(
            self.engine,
            tables=[
                Role.__table__,
                User.__table__,
                Institution.__table__,
                UserGeographicScope.__table__,
            ],
        )
        self.db = sessionmaker(bind=self.engine)()
        self.roles = {
            name: Role(name=name)
            for name in (
                "ADMIN", "MANAGEMENT", "REGIONAL_MANAGER", "EMPLOYEE",
                "TRAINER_COORDINATOR",
            )
        }
        self.db.add_all(self.roles.values())
        self.db.flush()
        self.admin = self.make_user("admin", "ADMIN")
        self.management = self.make_user("management", "MANAGEMENT")
        self.regional_manager = self.make_user("regional", "REGIONAL_MANAGER")
        self.employee = self.make_user("employee", "EMPLOYEE")
        self.other_employee = self.make_user("other", "EMPLOYEE")
        self.coordinator = self.make_user("coordinator", "TRAINER_COORDINATOR")
        self.mumbai = self.make_institution(
            "Mumbai School", "Maharashtra", "Mumbai", self.employee.id
        )
        self.pune = self.make_institution(
            "Pune College", "Maharashtra", "Pune", self.other_employee.id
        )
        self.delhi = self.make_institution(
            "Delhi School", "Delhi", "Delhi", self.employee.id
        )
        self.db.add(
            UserGeographicScope(
                user_id=self.regional_manager.id,
                country="India",
                state="Maharashtra",
            )
        )
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def make_user(self, name, role_name):
        user = User(
            full_name=name,
            email=f"{name}@example.test",
            hashed_password="not-a-real-password",
            role=self.roles[role_name],
            is_active=True,
        )
        self.db.add(user)
        self.db.flush()
        return user

    def make_institution(self, name, state, city, assigned_employee_id):
        institution = Institution(
            name=name,
            institution_type="SCHOOL" if "School" in name else "COLLEGE",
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

    def test_admin_and_management_can_access_any_institution(self):
        for user in (self.admin, self.management):
            with self.subTest(role=user.role.name):
                self.assertEqual(
                    self.delhi.id,
                    authorize_institution_scope(self.db, self.delhi.id, user).id,
                )

    def test_regional_manager_can_access_only_matching_geographic_scope(self):
        self.assertEqual(
            self.mumbai.id,
            authorize_institution_scope(
                self.db, self.mumbai.id, self.regional_manager
            ).id,
        )
        with self.assertRaises(HTTPException) as denied:
            authorize_institution_scope(self.db, self.delhi.id, self.regional_manager)
        self.assertEqual(404, denied.exception.status_code)

    def test_regional_manager_without_scope_fails_closed(self):
        self.db.query(UserGeographicScope).filter(
            UserGeographicScope.user_id == self.regional_manager.id
        ).delete()
        self.db.commit()
        with self.assertRaises(HTTPException) as denied:
            authorize_institution_scope(
                self.db, self.mumbai.id, self.regional_manager
            )
        self.assertEqual(404, denied.exception.status_code)

    def test_employee_can_access_only_directly_assigned_institutions(self):
        self.assertEqual(
            self.mumbai.id,
            authorize_institution_scope(self.db, self.mumbai.id, self.employee).id,
        )
        with self.assertRaises(HTTPException) as denied:
            authorize_institution_scope(self.db, self.pune.id, self.employee)
        self.assertEqual(404, denied.exception.status_code)

    def test_trainer_coordinator_is_not_granted_unscoped_contact_access(self):
        self.assertNotIn("TRAINER_COORDINATOR", CONTACT_ROLES)
        with self.assertRaises(HTTPException) as denied:
            authorize_institution_scope(self.db, self.mumbai.id, self.coordinator)
        self.assertEqual(403, denied.exception.status_code)

    def test_unknown_institution_returns_not_found(self):
        with self.assertRaises(HTTPException) as missing:
            authorize_institution_scope(self.db, 999999, self.admin)
        self.assertEqual(404, missing.exception.status_code)


if __name__ == "__main__":
    unittest.main()
