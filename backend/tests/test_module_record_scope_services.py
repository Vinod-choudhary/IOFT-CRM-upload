"""Record-level geographic scope regression tests for CRM services.

These exercise the same service functions called by FastAPI list/detail routes,
including direct-ID lookups that must not bypass Regional Manager scope.
"""

import unittest
from datetime import date

from fastapi import HTTPException
from sqlalchemy import CheckConstraint, MetaData, create_engine
from sqlalchemy.orm import sessionmaker

import app.database.models  # noqa: F401 - register model metadata
from app.database.session import Base

from app.modules.collaborations.college_engagement import CollegeEngagement
from app.modules.collaborations.school_partnership import SchoolPartnership
from app.modules.collaborations.school_partnership_academic_year import (
    SchoolPartnershipAcademicYear,
)
from app.modules.collaborations.service import (
    _get_scoped_collaboration,
    list_school_partnerships,
)

from app.modules.institutions.institution import Institution
from app.modules.leads.lead import Lead
from app.modules.leads import service as lead_service

from app.modules.training.program_schemas import TrainingProgramFilter
from app.modules.training.service import (
    _scope_program_query,
    get_program,
    list_programs,
)
from app.modules.training.training_program import TrainingProgram

from app.modules.users.geographic_scope import UserGeographicScope
from app.modules.users.role import Role
from app.modules.users.user import User


class ModuleRecordScopeServiceTests(unittest.TestCase):

    def setUp(self):
        self.engine = create_engine("sqlite://")

        # Build isolated metadata for SQLite compatibility.
        self.test_metadata = MetaData()

        # Include all tables referenced by the selected models.
        source_tables = [
            Role.__table__,
            User.__table__,
            Institution.__table__,
            UserGeographicScope.__table__,
            SchoolPartnership.__table__,
            SchoolPartnershipAcademicYear.__table__,
            CollegeEngagement.__table__,
            TrainingProgram.__table__,
        ]

        for table in source_tables:
            table.to_metadata(self.test_metadata)

        # Copy Lead into the same metadata so its foreign keys resolve.
        lead_table = Lead.__table__.to_metadata(self.test_metadata)

        # Remove only the PostgreSQL-specific date-cast constraint.
        # Keep all other Lead constraints unchanged.
        for constraint in list(lead_table.constraints):
            if (
                isinstance(constraint, CheckConstraint)
                and "created_at::date" in str(constraint.sqltext)
            ):
                lead_table.constraints.remove(constraint)

        self.test_metadata.create_all(self.engine)

        self.db = sessionmaker(bind=self.engine)()

        rm_role = Role(name="REGIONAL_MANAGER")
        employee_role = Role(name="EMPLOYEE")
        coordinator_role = Role(name="INSTITUTIONAL_COORDINATOR")

        self.db.add_all([
            rm_role,
            employee_role,
            coordinator_role,
        ])
        self.db.flush()

        self.manager = User(
            full_name="Regional Manager",
            email="rm@scope.test",
            hashed_password="test",
            role=rm_role,
            is_active=True,
        )

        self.employee = User(
            full_name="Employee",
            email="employee@scope.test",
            hashed_password="test",
            role=employee_role,
            is_active=True,
        )

        self.coordinator = User(
            full_name="Institutional Coordinator",
            email="coordinator@scope.test",
            hashed_password="test",
            role=coordinator_role,
            is_active=True,
        )

        self.other_employee = User(
            full_name="Other Employee",
            email="other.employee@scope.test",
            hashed_password="test",
            role=employee_role,
            is_active=True,
        )

        self.db.add_all([
            self.manager,
            self.employee,
            self.coordinator,
            self.other_employee,
        ])
        self.db.flush()

        self.mumbai = self._institution(
            "Mumbai",
            "Maharashtra",
            self.employee.id,
        )

        self.delhi = self._institution(
            "Delhi",
            "Delhi",
            self.other_employee.id,
        )

        self.db.add(
            UserGeographicScope(
                user_id=self.manager.id,
                country="India",
                state="Maharashtra",
            )
        )

        self.mumbai_partnership = self._partnership(
            self.mumbai,
            "Mumbai Partnership",
        )

        self.delhi_partnership = self._partnership(
            self.delhi,
            "Delhi Partnership",
        )

        self.mumbai_program = self._program(
            self.mumbai,
            "MUM-001",
        )

        self.delhi_program = self._program(
            self.delhi,
            "DEL-001",
        )

        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def _institution(self, city, state, assigned_employee_id):
        record = Institution(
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

        self.db.add(record)
        self.db.flush()

        return record

    def _partnership(self, institution, name):
        record = SchoolPartnership(
            institution_id=institution.id,
            partnership_name=name,
            start_date=date(2026, 1, 1),
            academic_year="2026-27",
            partnership_status="ACTIVE",
            is_active=True,
        )

        self.db.add(record)
        self.db.flush()

        return record

    def _program(self, institution, code):
        record = TrainingProgram(
            program_name=f"Program {code}",
            program_code=code,
            institution_id=institution.id,
            program_status="ACTIVE",
            is_active=True,
        )

        self.db.add(record)
        self.db.flush()

        return record

    def test_collaboration_list_only_returns_in_scope_institutions(self):
        filters = type("Filters", (), {
            "institution_id": None,
            "partnership_status": None,
            "academic_year": None,
            "is_active": None,
            "start_date_from": None,
            "start_date_to": None,
        })()

        total, records = list_school_partnerships(
            self.db,
            filters,
            current_user=self.manager,
        )

        self.assertEqual(1, total)
        self.assertEqual(
            [self.mumbai_partnership.id],
            [row.id for row in records],
        )

    def test_collaboration_direct_id_lookup_denies_out_of_scope_record(self):
        with self.assertRaises(HTTPException) as raised:
            _get_scoped_collaboration(
                self.db,
                SchoolPartnership,
                self.delhi_partnership.id,
                "School partnership",
                self.manager,
            )

        self.assertEqual(404, raised.exception.status_code)

    def test_training_program_list_only_returns_in_scope_institutions(self):
        filters = TrainingProgramFilter(
            program_status=None,
            institution_id=None,
            program_category=None,
            is_active=None,
            start_date_from=None,
            start_date_to=None,
        )

        total, records = list_programs(
            self.db,
            filters,
            current_user=self.manager,
        )

        self.assertEqual(1, total)
        self.assertEqual(
            [self.mumbai_program.id],
            [row.id for row in records],
        )

    def test_training_program_direct_id_lookup_denies_out_of_scope_record(self):
        with self.assertRaises(HTTPException) as raised:
            get_program(
                self.db,
                self.delhi_program.id,
                self.manager,
            )

        self.assertEqual(404, raised.exception.status_code)

    def test_missing_regional_scope_returns_no_training_programs(self):
        self.db.query(UserGeographicScope).filter(
            UserGeographicScope.user_id == self.manager.id
        ).delete()

        self.db.commit()

        scoped = _scope_program_query(
            self.db,
            self.db.query(TrainingProgram),
            self.manager,
        ).all()

        self.assertEqual([], scoped)

    def test_employee_collaboration_list_only_returns_assigned_institutions(self):
        filters = type("Filters", (), {
            "institution_id": None,
            "partnership_status": None,
            "academic_year": None,
            "is_active": None,
            "start_date_from": None,
            "start_date_to": None,
        })()

        total, records = list_school_partnerships(
            self.db,
            filters,
            current_user=self.employee,
        )

        self.assertEqual(1, total)
        self.assertEqual(
            [self.mumbai_partnership.id],
            [row.id for row in records],
        )

    def test_employee_cannot_read_unassigned_collaboration_by_id(self):
        with self.assertRaises(HTTPException) as raised:
            _get_scoped_collaboration(
                self.db,
                SchoolPartnership,
                self.delhi_partnership.id,
                "School partnership",
                self.employee,
            )

        self.assertEqual(404, raised.exception.status_code)

    def test_institutional_coordinator_training_list_is_assignment_scoped(self):
        filters = TrainingProgramFilter(
            program_status=None,
            institution_id=None,
            program_category=None,
            is_active=None,
            start_date_from=None,
            start_date_to=None,
        )

        total, records = list_programs(
            self.db,
            filters,
            current_user=self.coordinator,
        )

        self.assertEqual(0, total)
        self.assertEqual([], records)

    def test_employee_training_list_only_returns_assigned_institutions(self):
        filters = TrainingProgramFilter(
            program_status=None,
            institution_id=None,
            program_category=None,
            is_active=None,
            start_date_from=None,
            start_date_to=None,
        )

        total, records = list_programs(
            self.db,
            filters,
            current_user=self.employee,
        )

        self.assertEqual(1, total)
        self.assertEqual(
            [self.mumbai_program.id],
            [row.id for row in records],
        )

    def test_employee_cannot_read_unassigned_training_program_by_id(self):
        with self.assertRaises(HTTPException) as raised:
            get_program(
                self.db,
                self.delhi_program.id,
                self.employee,
            )

        self.assertEqual(404, raised.exception.status_code)

    def _lead(self, institution, assigned_user=None):
        lead = Lead(
            lead_name="Scoped Lead",
            institution_id=institution.id,
            institution_name=institution.name,
            institution_category="SCHOOL",
            lead_status="NEW",
            priority="MEDIUM",
            assigned_employee_id=(
                assigned_user or self.employee
            ).id,
            created_by_id=self.employee.id,
        )

        self.db.add(lead)
        self.db.flush()

        return lead

    def test_employee_cannot_relink_assigned_lead_to_another_institution(self):
        lead = self._lead(self.mumbai)
        self.db.commit()

        payload = type("Payload", (), {
            "model_dump": lambda _self, **kwargs: {
                "institution_id": self.delhi.id
            }
        })()

        with self.assertRaises(HTTPException) as raised:
            lead_service.update_lead(
                self.db,
                lead.id,
                payload,
                self.employee,
            )

        self.assertEqual(403, raised.exception.status_code)

    def test_employee_cannot_reassign_lead_to_another_employee(self):
        lead = self._lead(self.mumbai)
        self.db.commit()

        with self.assertRaises(HTTPException) as raised:
            lead_service.assign_lead(
                self.db,
                lead.id,
                self.manager.id,
                self.employee,
            )

        self.assertEqual(403, raised.exception.status_code)

    def test_regional_manager_cannot_read_lead_linked_to_out_of_scope_institution(self):
        lead = self._lead(self.delhi)
        self.db.commit()

        with self.assertRaises(HTTPException) as raised:
            lead_service.get_lead(
                self.db,
                lead.id,
                self.manager,
            )

        self.assertEqual(404, raised.exception.status_code)


if __name__ == "__main__":
    unittest.main()