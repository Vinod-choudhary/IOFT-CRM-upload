"""Record-level geographic and assignment authorization regression tests."""

import unittest
from types import SimpleNamespace

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.database.models
from app.core.geographic_access import apply_geographic_scope, ensure_geographic_access
from app.database.session import Base
from app.modules.documents.service import _record_access
from app.modules.institutions.institution import Institution
from app.modules.users.geographic_scope import UserGeographicScope
from app.modules.users.role import Role
from app.modules.users.user import User


class GeographicRecordAccessRBACTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(
            self.engine,
            tables=[Role.__table__, User.__table__, Institution.__table__, UserGeographicScope.__table__],
        )
        self.db = sessionmaker(bind=self.engine)()
        self.admin_role = Role(name="ADMIN")
        self.employee_role = Role(name="EMPLOYEE")
        self.rm_role = Role(name="REGIONAL_MANAGER")
        self.db.add_all([self.admin_role, self.employee_role, self.rm_role])
        self.db.flush()
        self.employee = self._user("employee", self.employee_role)
        self.other_employee = self._user("other", self.employee_role)
        self.manager = self._user("manager", self.rm_role)
        self.mumbai = self._institution("Mumbai", "Maharashtra", self.employee.id)
        self.pune = self._institution("Pune", "Maharashtra", self.other_employee.id)
        self.delhi = self._institution("Delhi", "Delhi", self.other_employee.id)
        self.db.add_all([
            UserGeographicScope(user_id=self.manager.id, country="India", state="Maharashtra"),
            UserGeographicScope(user_id=self.manager.id, country="India", state="Delhi"),
        ])
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def _user(self, name, role):
        user = User(full_name=name, email=f"{name}@test.local", hashed_password="test", role=role, is_active=True)
        self.db.add(user)
        self.db.flush()
        return user

    def _institution(self, city, state, employee_id):
        record = Institution(
            name=f"{city} School", institution_type="SCHOOL", country="India",
            state=state, district=city, city=city, assigned_employee_id=employee_id,
            status="ACTIVE", is_active=True,
        )
        self.db.add(record)
        self.db.flush()
        return record

    def test_regional_manager_sees_only_records_in_any_assigned_scope(self):
        rows = apply_geographic_scope(self.db.query(Institution), Institution, self.db, self.manager).all()
        self.assertEqual({self.mumbai.id, self.pune.id, self.delhi.id}, {row.id for row in rows})

    def test_regional_manager_cannot_access_out_of_scope_record_by_id(self):
        self.db.query(UserGeographicScope).filter(UserGeographicScope.user_id == self.manager.id).delete()
        self.db.add(UserGeographicScope(user_id=self.manager.id, country="India", state="Maharashtra"))
        self.db.commit()
        with self.assertRaises(HTTPException) as raised:
            ensure_geographic_access(self.db, Institution, self.delhi, self.manager)
        self.assertEqual(404, raised.exception.status_code)

    def test_missing_regional_manager_scope_fails_closed(self):
        self.db.query(UserGeographicScope).filter(UserGeographicScope.user_id == self.manager.id).delete()
        self.db.commit()
        rows = apply_geographic_scope(self.db.query(Institution), Institution, self.db, self.manager).all()
        self.assertEqual([], rows)

    def test_document_employee_access_uses_institution_assignment(self):
        self.assertTrue(_record_access(self.db, self.employee, "INSTITUTION", self.mumbai))
        self.assertFalse(_record_access(self.db, self.employee, "INSTITUTION", self.delhi))

    def test_document_regional_manager_access_uses_institution_geography(self):
        self.assertTrue(_record_access(self.db, self.manager, "INSTITUTION", self.mumbai))
        self.db.query(UserGeographicScope).filter(UserGeographicScope.user_id == self.manager.id).delete()
        self.db.add(UserGeographicScope(user_id=self.manager.id, country="India", state="Maharashtra"))
        self.db.commit()
        self.assertFalse(_record_access(self.db, self.manager, "INSTITUTION", self.delhi))


if __name__ == "__main__":
    unittest.main()
