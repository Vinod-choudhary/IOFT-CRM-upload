import unittest
import os
import tempfile
from datetime import date, datetime, time
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.session import Base
import app.database.models
from app.core.dependencies import require_roles
from app.modules.users.role import Role
from app.modules.users.user import User
from app.modules.trainers import trainer_service
from app.modules.trainers import document_service
from app.modules.trainers.document_schemas import TrainerDocumentResponse
from app.modules.trainers.schemas import (
    TrainerAssignmentHistoryItem,
    TrainerCreate,
    TrainerFilter,
    TrainerStatusUpdate,
    TrainerUpdate,
)
from app.modules.trainers.skill_schemas import TrainerSkillCreate
from app.modules.trainers.availability_schemas import TrainerAvailabilityCreate
from app.modules.trainers.qualification_schemas import TrainerQualificationCreate
from app.modules.trainers.trainer import Trainer
from app.modules.trainers.trainer_skill import TrainerSkill
from app.modules.trainers.trainer_availability import TrainerAvailability
from app.modules.trainers.trainer_qualification import TrainerQualification
from app.modules.trainers.trainer_document import TrainerDocument
from app.modules.audit.models import AuditLog
from app.modules.training.trainer_assignment import TrainerAssignment
from app.modules.trainers.routes import READ_ROLES, WRITE_ROLES
from app.modules.dashboard import service as dashboard_service
from fastapi import HTTPException


class TrainerManagementTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(self.engine, tables=[
            Role.__table__, User.__table__, Trainer.__table__,
            TrainerSkill.__table__, TrainerAvailability.__table__,
            TrainerQualification.__table__, TrainerDocument.__table__,
            AuditLog.__table__, TrainerAssignment.__table__,
        ])
        self.db = sessionmaker(bind=self.engine)()
        self.roles = {
            name: Role(name=name)
            for name in (
                "ADMIN",
                "MANAGEMENT",
                "EMPLOYEE",
                "TRAINER_COORDINATOR",
                "TRAINER",
            )
        }
        self.db.add_all(self.roles.values()); self.db.flush()
        self.admin = self.user("Admin", "admin", "ADMIN")
        self.manager = self.user("Manager", "manager", "MANAGEMENT")
        self.coordinator = self.user("Coordinator", "coordinator", "TRAINER_COORDINATOR")
        self.employee = self.user("Employee", "employee", "EMPLOYEE")
        self.trainer_user = self.user("Trainer", "trainer", "TRAINER")
        self.trainer_user_two = self.user("Trainer Two", "trainer-two", "TRAINER")
        self.db.commit()
        self.document_storage = tempfile.TemporaryDirectory()
        self.previous_document_storage = os.environ.get(
            "TRAINER_DOCUMENT_STORAGE_DIR"
        )
        os.environ["TRAINER_DOCUMENT_STORAGE_DIR"] = self.document_storage.name

    def tearDown(self):
        self.db.close()
        self.engine.dispose()
        self.document_storage.cleanup()
        if self.previous_document_storage is None:
            os.environ.pop("TRAINER_DOCUMENT_STORAGE_DIR", None)
        else:
            os.environ["TRAINER_DOCUMENT_STORAGE_DIR"] = self.previous_document_storage
    def user(self, name, email, role):
        user = User(full_name=name, email=email + "@test.local", hashed_password="x", role=self.roles[role], is_active=True)
        self.db.add(user); self.db.flush(); return user
    def create(self, trainer_type="FREELANCE", user_id=None, email="trainer@example.com"):
        return trainer_service.create_trainer(self.db, TrainerCreate(full_name="Trainer One", trainer_type=trainer_type, user_id=user_id, email=email), self.admin)

    def test_all_types_may_be_unlinked_or_linked(self):
        internal = self.create("INTERNAL", None, "internal@example.com")
        external = self.create("EXTERNAL", self.trainer_user.id, "external@example.com")
        freelance = self.create("FREELANCE", self.trainer_user_two.id, "freelance@example.com")
        unlinked_freelance = self.create("FREELANCE", None, "freelance-unlinked@example.com")
        self.assertIsNone(internal.user_id)
        self.assertEqual(external.user_id, self.trainer_user.id)
        self.assertEqual(freelance.user_id, self.trainer_user_two.id)
        self.assertIsNone(unlinked_freelance.user_id)

    def test_link_is_preserved_when_type_changes(self):
        trainer = self.create("EXTERNAL", self.trainer_user.id)
        updated = trainer_service.update_trainer(self.db, trainer.id, TrainerUpdate(trainer_type="FREELANCE"), self.admin)
        self.assertEqual(updated.user_id, self.trainer_user.id)

    def test_codes_are_unique_and_generated(self):
        one = self.create(email="one@example.com"); two = self.create(email="two@example.com")
        self.assertTrue(one.trainer_code.startswith("TRN-")); self.assertNotEqual(one.trainer_code, two.trainer_code)

    def test_duplicate_email_and_user_link_are_rejected(self):
        trainer = self.create("EXTERNAL", self.trainer_user.id)
        with self.assertRaises(HTTPException) as duplicate_user:
            self.create("FREELANCE", self.trainer_user.id, "two@example.com")
        with self.assertRaises(HTTPException) as duplicate_email:
            self.create("FREELANCE", None, trainer.email)
        self.assertEqual(duplicate_user.exception.status_code, 409); self.assertEqual(duplicate_email.exception.status_code, 409)

    def test_admin_can_create_and_link_a_trainer_user_atomically(self):
        trainer = trainer_service.create_trainer(
            self.db,
            TrainerCreate(
                full_name="New Linked Trainer",
                email="new-linked@example.com",
                trainer_type="INTERNAL",
                create_linked_user=True,
                linked_user_password="SecurePass123!",
            ),
            self.admin,
        )

        linked_user = self.db.get(User, trainer.user_id)
        self.assertIsNotNone(linked_user)
        self.assertEqual(linked_user.role.name, "TRAINER")
        self.assertEqual(linked_user.email, "new-linked@example.com")
        self.assertTrue(linked_user.is_active)

    def test_non_admin_cannot_create_a_linked_trainer_user(self):
        with self.assertRaises(HTTPException) as denied:
            trainer_service.create_trainer(
                self.db,
                TrainerCreate(
                    full_name="Unauthorized Linked Trainer",
                    email="unauthorized-linked@example.com",
                    trainer_type="EXTERNAL",
                    create_linked_user=True,
                    linked_user_password="SecurePass123!",
                ),
                self.manager,
            )

        self.assertEqual(denied.exception.status_code, 403)
        self.assertIsNone(
            self.db.query(User)
            .filter(User.email == "unauthorized-linked@example.com")
            .first()
        )

    def test_non_trainer_crm_user_cannot_be_newly_linked(self):
        with self.assertRaises(HTTPException) as invalid_role:
            self.create("EXTERNAL", self.employee.id)
        self.assertEqual(invalid_role.exception.status_code, 422)

    def test_available_link_accounts_are_limited_to_trainer_role(self):
        trainer = self.create("EXTERNAL", self.trainer_user.id)
        available = trainer_service.list_available_trainer_users(self.db)
        current = trainer_service.list_available_trainer_users(
            self.db,
            current_trainer_id=trainer.id,
        )

        self.assertNotIn(self.employee.id, [user["id"] for user in available["users"]])
        self.assertNotIn(self.trainer_user.id, [user["id"] for user in available["users"]])
        self.assertIn(self.trainer_user.id, [user["id"] for user in current["users"]])

    def test_deactivated_link_is_preserved_when_profile_type_changes(self):
        trainer = self.create("EXTERNAL", self.trainer_user.id)
        self.trainer_user.is_active = False
        self.db.commit()

        updated = trainer_service.update_trainer(
            self.db,
            trainer.id,
            TrainerUpdate(trainer_type="INTERNAL"),
            self.admin,
        )
        self.assertEqual(updated.user_id, self.trainer_user.id)

    def test_existing_legacy_user_link_is_kept_available_and_preserved(self):
        legacy_trainer = Trainer(
            trainer_code="TRN-LEGACY",
            user_id=self.employee.id,
            full_name="Legacy Trainer",
            email="legacy-trainer@example.com",
            trainer_type="EXTERNAL",
            experience_years=0,
            is_active=True,
            lifecycle_status="ACTIVE",
        )
        self.db.add(legacy_trainer)
        self.db.commit()

        available = trainer_service.list_available_trainer_users(
            self.db,
            current_trainer_id=legacy_trainer.id,
        )
        updated = trainer_service.update_trainer(
            self.db,
            legacy_trainer.id,
            TrainerUpdate(trainer_type="FREELANCE"),
            self.admin,
        )

        self.assertIn(self.employee.id, [user["id"] for user in available["users"]])
        self.assertEqual(updated.user_id, self.employee.id)

    def test_multiple_skills_qualifications_and_certifications(self):
        trainer = self.create()
        trainer_service.create_trainer_skill(self.db, TrainerSkillCreate(trainer_id=trainer.id, skill_name="Python"))
        trainer_service.create_trainer_skill(self.db, TrainerSkillCreate(trainer_id=trainer.id, skill_name="Robotics"))
        trainer_service.create_trainer_qualification(self.db, TrainerQualificationCreate(trainer_id=trainer.id, record_type="QUALIFICATION", title="B.Tech"), self.admin)
        trainer_service.create_trainer_qualification(self.db, TrainerQualificationCreate(trainer_id=trainer.id, record_type="CERTIFICATION", title="AWS"), self.admin)
        self.assertEqual(len(trainer_service.list_trainer_qualifications(self.db, trainer.id)), 2)

    def test_qualification_title_uniqueness_is_case_insensitive_in_database(self):
        trainer = self.create()
        self.db.add(
            TrainerQualification(
                trainer_id=trainer.id,
                record_type="CERTIFICATION",
                title="AWS",
            )
        )
        self.db.commit()
        self.db.add(
            TrainerQualification(
                trainer_id=trainer.id,
                record_type="CERTIFICATION",
                title="aws",
            )
        )

        with self.assertRaises(IntegrityError):
            self.db.commit()
        self.db.rollback()

    def test_lifecycle_archives_and_restores_without_deleting_link(self):
        trainer = self.create("EXTERNAL", self.trainer_user.id)
        inactive = trainer_service.update_trainer_status(
            self.db,
            trainer.id,
            TrainerStatusUpdate(is_active=False),
            self.admin,
        )
        self.assertEqual((inactive.lifecycle_status, inactive.is_active), ("INACTIVE", False))
        archived = trainer_service.update_trainer_lifecycle(self.db, trainer.id, "ARCHIVED", "Retired", self.admin)
        self.assertEqual((archived.lifecycle_status, archived.is_active, archived.user_id), ("ARCHIVED", False, self.trainer_user.id))
        with self.assertRaises(HTTPException) as archived_status:
            trainer_service.update_trainer_status(
                self.db,
                trainer.id,
                TrainerStatusUpdate(is_active=True),
                self.admin,
            )
        restored = trainer_service.update_trainer_lifecycle(self.db, trainer.id, "ACTIVE", None, self.admin)
        self.assertEqual((restored.lifecycle_status, restored.is_active, restored.user_id), ("ACTIVE", True, self.trainer_user.id))
        self.assertEqual(archived_status.exception.status_code, 409)

    def test_directory_filters_apply_before_pagination(self):
        matching = trainer_service.create_trainer(
            self.db,
            TrainerCreate(
                full_name="Robotics Coach",
                email="robotics@example.com",
                trainer_type="EXTERNAL",
                city="Bengaluru",
                experience_years=5,
            ),
            self.admin,
        )
        trainer_service.create_trainer_skill(
            self.db,
            TrainerSkillCreate(
                trainer_id=matching.id,
                skill_name="Python",
                technical_domain="Robotics",
            ),
        )
        trainer_service.create_trainer_availability(
            self.db,
            TrainerAvailabilityCreate(
                trainer_id=matching.id,
                day_of_week="MONDAY",
                start_time=time(9),
                end_time=time(10),
            ),
            self.admin,
        )
        self.create("FREELANCE", email="unmatched@example.com")

        result = trainer_service.list_trainers(
            self.db,
            TrainerFilter(
                trainer_type="EXTERNAL",
                location="Bengaluru",
                skill_name="python",
                technical_domain="robotics",
                availability_day="MONDAY",
                availability_is_available=True,
                lifecycle_status="ACTIVE",
                sort_by="full_name",
                sort_order="asc",
            ),
            skip=0,
            limit=1,
        )

        self.assertEqual(result["total"], 1)
        self.assertEqual([item.id for item in result["trainers"]], [matching.id])

    def test_trainer_audit_history_is_recorded(self):
        trainer = self.create()
        records, total = trainer_service.audit_service.get_entity_history(self.db, "Trainer", trainer.id)
        self.assertEqual(total, 1); self.assertEqual(records[0].action, "TRAINER_CREATED")

    def test_trainer_activity_history_is_scoped_to_the_profile(self):
        trainer = self.create("EXTERNAL", self.trainer_user.id)
        other_trainer = self.create(
            "FREELANCE",
            self.trainer_user_two.id,
            "other-activity@example.com",
        )

        activity = trainer_service.list_trainer_activity(
            self.db,
            trainer.id,
        )
        own_activity = trainer_service.list_trainer_activity_for_user(
            self.db,
            self.trainer_user,
        )

        self.assertEqual(activity["total"], 1)
        self.assertEqual(own_activity["total"], 1)
        self.assertEqual(activity["records"][0].entity_id, str(trainer.id))
        self.assertNotEqual(activity["records"][0].entity_id, str(other_trainer.id))

    def test_dashboard_trainer_statistics_use_live_relationships(self):
        trainer = self.create("INTERNAL", self.trainer_user.id, "dashboard@example.com")
        trainer.city = "Bengaluru"
        self.db.commit()
        trainer_service.create_trainer_skill(
            self.db,
            TrainerSkillCreate(
                trainer_id=trainer.id,
                skill_name="Python",
                technical_domain="Data Science",
            ),
        )
        trainer_service.update_trainer_lifecycle(
            self.db,
            trainer.id,
            "ARCHIVED",
            "Retired",
            self.admin,
        )

        statistics = dashboard_service.get_trainer_statistics(self.db)

        self.assertEqual(statistics["total_trainers"], 1)
        self.assertEqual(statistics["archived_trainers"], 1)
        self.assertEqual(statistics["linked_trainers"], 1)
        self.assertEqual(statistics["unlinked_trainers"], 0)
        self.assertEqual(statistics["trainers_by_domain"], {"Data Science": 1})
        self.assertEqual(statistics["trainers_by_location"], {"Bengaluru": 1})

    def test_trainer_role_can_only_read_its_own_profile_and_assignment_history(self):
        trainer = self.create("EXTERNAL", self.trainer_user.id)
        other_trainer = self.create("FREELANCE", self.trainer_user_two.id, "other@example.com")
        assignment = TrainerAssignment(
            trainer_id=trainer.id,
            training_program_id=1,
            assignment_title="Robotics workshop",
            start_date=date(2026, 1, 1),
            assignment_status="COMPLETED",
            remarks="Internal coordinator note",
            created_at=datetime(2026, 1, 1),
            updated_at=datetime(2026, 1, 1),
        )
        self.db.add(assignment)
        self.db.commit()

        own_profile = trainer_service.get_trainer_for_user(
            self.db,
            self.trainer_user,
        )
        history = trainer_service.list_trainer_assignment_history(
            self.db,
            self.trainer_user,
        )
        serialized_assignment = TrainerAssignmentHistoryItem.model_validate(
            history["assignments"][0]
        ).model_dump()

        self.assertEqual(own_profile.id, trainer.id)
        self.assertNotEqual(own_profile.id, other_trainer.id)
        self.assertEqual(history["total"], 1)
        self.assertNotIn("remarks", serialized_assignment)
        with self.assertRaises(HTTPException):
            require_roles(*READ_ROLES)(self.trainer_user)

    def test_employee_cannot_archive_trainer(self):
        trainer = self.create()
        with self.assertRaises(HTTPException) as unauthorized:
            require_roles(*WRITE_ROLES)(self.employee)

        self.assertEqual(unauthorized.exception.status_code, 403)
        self.assertEqual(trainer.lifecycle_status, "ACTIVE")

    def test_document_upload_list_and_download_are_private_and_audited(self):
        trainer = self.create("EXTERNAL", self.trainer_user.id)
        content = b"%PDF-1.7\nprivate trainer resume"
        document = document_service.upload_trainer_document(
            self.db,
            trainer.id,
            "RESUME",
            "resume.pdf",
            content,
            self.trainer_user,
        )

        listed = document_service.list_trainer_documents(
            self.db,
            trainer.id,
            self.trainer_user,
        )
        downloaded, path = document_service.get_trainer_document_for_download(
            self.db,
            trainer.id,
            document.id,
            self.trainer_user,
        )
        serialized = TrainerDocumentResponse.model_validate(document).model_dump()

        self.assertEqual([item.id for item in listed], [document.id])
        self.assertEqual(downloaded.id, document.id)
        self.assertEqual(path.read_bytes(), content)
        self.assertEqual(serialized["file_format"], "PDF")
        self.assertNotIn("storage_key", serialized)
        records, total = trainer_service.audit_service.get_entity_history(
            self.db,
            "Trainer",
            trainer.id,
        )
        self.assertEqual(total, 3)
        self.assertEqual(
            {record.action for record in records},
            {
                "TRAINER_CREATED",
                "TRAINER_DOCUMENT_UPLOADED",
                "TRAINER_DOCUMENT_DOWNLOADED",
            },
        )

    def test_document_upload_rejects_bad_content_and_oversized_files(self):
        trainer = self.create()
        with self.assertRaises(HTTPException) as bad_content:
            document_service.upload_trainer_document(
                self.db,
                trainer.id,
                "OTHER",
                "notes.pdf",
                b"not a PDF",
                self.admin,
            )
        self.assertEqual(bad_content.exception.status_code, 422)

        with self.assertRaises(HTTPException) as oversized:
            document_service.upload_trainer_document(
                self.db,
                trainer.id,
                "OTHER",
                "large.pdf",
                b"%PDF-" + b"x" * document_service.MAX_DOCUMENT_SIZE,
                self.admin,
            )
        self.assertEqual(oversized.exception.status_code, 413)

        with self.assertRaises(HTTPException) as invalid_extension:
            document_service.upload_trainer_document(
                self.db,
                trainer.id,
                "OTHER",
                "script.exe",
                b"%PDF-1.7",
                self.admin,
            )
        self.assertEqual(invalid_extension.exception.status_code, 422)

    def test_document_access_is_scoped_to_trainer_or_authorized_managers(self):
        own_trainer = self.create("EXTERNAL", self.trainer_user.id)
        other_trainer = self.create(
            "FREELANCE",
            self.trainer_user_two.id,
            "other-trainer@example.com",
        )
        document = document_service.upload_trainer_document(
            self.db,
            own_trainer.id,
            "OTHER",
            "support.pdf",
            b"%PDF-1.7\nsupport",
            self.trainer_user,
        )

        own_documents = document_service.list_trainer_documents(
            self.db,
            own_trainer.id,
            self.trainer_user,
        )
        self.assertEqual([item.id for item in own_documents], [document.id])
        for unauthorized_user in (self.trainer_user_two, self.employee):
            with self.assertRaises(HTTPException) as denied:
                document_service.list_trainer_documents(
                    self.db,
                    own_trainer.id,
                    unauthorized_user,
                )
            self.assertEqual(denied.exception.status_code, 404)

        for authorized_user in (self.admin, self.manager, self.coordinator):
            documents = document_service.list_trainer_documents(
                self.db,
                own_trainer.id,
                authorized_user,
            )
            self.assertEqual([item.id for item in documents], [document.id])

        with self.assertRaises(HTTPException) as mismatched_document:
            document_service.get_trainer_document_for_download(
                self.db,
                other_trainer.id,
                document.id,
                self.admin,
            )
        self.assertEqual(mismatched_document.exception.status_code, 404)

    def test_only_authorized_managers_can_delete_documents(self):
        trainer = self.create("EXTERNAL", self.trainer_user.id)
        document = document_service.upload_trainer_document(
            self.db,
            trainer.id,
            "QUALIFICATION_CERTIFICATE",
            "degree.pdf",
            b"%PDF-1.7\ndegree certificate",
            self.admin,
        )
        stored_path = document_service._document_path(
            document.storage_key,
            trainer.id,
        )
        with self.assertRaises(HTTPException) as trainer_denied:
            document_service.delete_trainer_document(
                self.db,
                trainer.id,
                document.id,
                self.trainer_user,
            )
        self.assertEqual(trainer_denied.exception.status_code, 403)
        self.assertTrue(stored_path.is_file())

        document_service.delete_trainer_document(
            self.db,
            trainer.id,
            document.id,
            self.coordinator,
        )
        self.assertIsNone(self.db.get(TrainerDocument, document.id))
        self.assertFalse(stored_path.exists())


if __name__ == "__main__": unittest.main()
