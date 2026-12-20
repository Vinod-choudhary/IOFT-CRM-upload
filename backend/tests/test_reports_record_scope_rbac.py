"""Database-backed regression tests for role-scoped detailed reports."""

import unittest

from fastapi import HTTPException
from sqlalchemy import CheckConstraint, MetaData, create_engine
from sqlalchemy.orm import sessionmaker

import app.database.models  # noqa: F401 - register model metadata
from app.modules.institutions.institution import Institution
from app.modules.leads.lead import Lead
from app.modules.reports.service import get_detailed_report
from app.modules.users.geographic_scope import UserGeographicScope
from app.modules.users.role import Role
from app.modules.users.user import User


class ReportRecordScopeRbacTests(unittest.TestCase):

    def setUp(self):
        self.engine = create_engine("sqlite://")

        # Create isolated metadata for SQLite testing.
        # Copy all referenced tables into the same metadata so that
        # Lead foreign keys can resolve correctly.
        self.test_metadata = MetaData()

        test_tables = [
            Role.__table__,
            User.__table__,
            Institution.__table__,
            UserGeographicScope.__table__,
        ]

        for table in test_tables:
            table.to_metadata(self.test_metadata)

        # Copy Lead into the same metadata.
        # Remove PostgreSQL-specific CHECK constraints for SQLite.
        lead_table = Lead.__table__.to_metadata(self.test_metadata)

        for constraint in list(lead_table.constraints):
            if isinstance(constraint, CheckConstraint):
                lead_table.constraints.remove(constraint)

        # Create all test tables together.
        self.test_metadata.create_all(self.engine)

        self.db = sessionmaker(bind=self.engine)()

        roles = {
            name: Role(name=name)
            for name in (
                "ADMIN",
                "REGIONAL_MANAGER",
                "EMPLOYEE",
            )
        }

        self.db.add_all(roles.values())
        self.db.flush()

        self.manager = self._user(
            "Regional Manager",
            "rm",
            roles["REGIONAL_MANAGER"],
        )

        self.employee = self._user(
            "Employee",
            "employee",
            roles["EMPLOYEE"],
        )

        self.other_employee = self._user(
            "Other Employee",
            "other",
            roles["EMPLOYEE"],
        )

        self.admin = self._user(
            "Admin",
            "admin",
            roles["ADMIN"],
        )

        self.db.flush()

        self.mumbai = self._institution(
            "Mumbai",
            "Maharashtra",
        )

        self.delhi = self._institution(
            "Delhi",
            "Delhi",
        )

        self.db.add(
            UserGeographicScope(
                user_id=self.manager.id,
                country="India",
                state="Maharashtra",
            )
        )

        self.mumbai_lead = self._lead(
            "Mumbai Lead",
            self.mumbai,
            self.employee,
        )

        self.delhi_lead = self._lead(
            "Delhi Lead",
            self.delhi,
            self.other_employee,
        )

        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def _user(self, name, suffix, role):
        user = User(
            full_name=name,
            email=f"{suffix}@reports.test",
            hashed_password="test",
            role=role,
            is_active=True,
        )

        self.db.add(user)
        return user

    def _institution(self, city, state):
        record = Institution(
            name=f"{city} Institute",
            institution_type="SCHOOL",
            country="India",
            state=state,
            district=city,
            city=city,
            status="ACTIVE",
            is_active=True,
        )

        self.db.add(record)
        self.db.flush()

        return record

    def _lead(self, name, institution, employee):
        record = Lead(
            lead_name=name,
            institution_id=institution.id,
            institution_name=institution.name,
            institution_category="SCHOOL",
            lead_status="NEW",
            priority="MEDIUM",
            assigned_employee_id=employee.id,
            created_by_id=employee.id,
        )

        self.db.add(record)
        self.db.flush()

        return record

    def test_regional_manager_lead_report_contains_only_assigned_geography(self):
        result = get_detailed_report(
            self.db,
            self.manager,
            "leads",
        )

        self.assertEqual(1, result["total"])

        self.assertEqual(
            [self.mumbai_lead.id],
            [row["id"] for row in result["records"]],
        )

    def test_regional_manager_lead_report_fails_closed_without_scope(self):
        self.db.query(UserGeographicScope).filter(
            UserGeographicScope.user_id == self.manager.id
        ).delete()

        self.db.commit()

        result = get_detailed_report(
            self.db,
            self.manager,
            "leads",
        )

        self.assertEqual(0, result["total"])
        self.assertEqual([], result["records"])

    def test_employee_lead_report_contains_only_assigned_leads(self):
        result = get_detailed_report(
            self.db,
            self.employee,
            "leads",
        )

        self.assertEqual(1, result["total"])

        self.assertEqual(
            [self.mumbai_lead.id],
            [row["id"] for row in result["records"]],
        )

    def test_employee_cannot_open_trainer_report(self):
        with self.assertRaises(HTTPException) as raised:
            get_detailed_report(
                self.db,
                self.employee,
                "trainers",
            )

        self.assertEqual(
            403,
            raised.exception.status_code,
        )

    def test_admin_lead_report_remains_organization_wide(self):
        result = get_detailed_report(
            self.db,
            self.admin,
            "leads",
        )

        self.assertEqual(2, result["total"])

        self.assertEqual(
            {
                self.mumbai_lead.id,
                self.delhi_lead.id,
            },
            {
                row["id"]
                for row in result["records"]
            },
        )


if __name__ == "__main__":
    unittest.main()