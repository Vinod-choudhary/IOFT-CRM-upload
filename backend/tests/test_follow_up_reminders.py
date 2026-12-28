import unittest
from datetime import date, datetime, timezone
from unittest.mock import patch

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.models import FollowUp, Lead, Notification, Role, User
from app.modules.collaborations.college_engagement import CollegeEngagement
from app.modules.collaborations.school_partnership import SchoolPartnership
from app.modules.institutions.institution import Institution
from app.modules.leads import conversion_service, service as lead_service
from app.modules.leads.conversion_schemas import LeadConversionRequest
from app.modules.leads.schemas import LeadCreate, LeadStatusUpdate, LeadUpdate
from app.modules.leads.follow_up_schemas import (
    FollowUpCreate,
    FollowUpStatusUpdate,
    FollowUpUpdate,
)
from app.modules.leads.follow_up_scheduler import generate_follow_up_reminders
from app.modules.leads import follow_up_service
from app.modules.notifications.service import notification_service


TEST_SCHEMA = (
    """
    CREATE TABLE roles (
        id INTEGER PRIMARY KEY, name VARCHAR(50) NOT NULL,
        description VARCHAR(255)
    )
    """,
        """
    CREATE TABLE users (
        id INTEGER PRIMARY KEY,
        full_name VARCHAR(150) NOT NULL,
        email VARCHAR(255) NOT NULL,
        hashed_password VARCHAR(255) NOT NULL,
        role_id INTEGER NOT NULL,
        is_active BOOLEAN NOT NULL,
        token_version INTEGER NOT NULL,
        created_at DATETIME NOT NULL,
        updated_at DATETIME NOT NULL,
        phone VARCHAR(30),
        alternate_phone VARCHAR(30),
        city VARCHAR(100),
        state VARCHAR(100),
        country VARCHAR(100),
        address VARCHAR(5000),
        photo_storage_key VARCHAR(255),
        photo_mime_type VARCHAR(50),
        photo_updated_at DATETIME,
        whatsapp_phone VARCHAR(20),
        whatsapp_opt_in BOOLEAN NOT NULL DEFAULT 0,
        whatsapp_consent_at DATETIME
    )
    """,
    """
    CREATE TABLE institutions (
        id INTEGER PRIMARY KEY, name VARCHAR(200) NOT NULL,
        official_name VARCHAR(255), institution_type VARCHAR(20) NOT NULL,
        website VARCHAR(255), official_email VARCHAR(255), phone VARCHAR(20),
        alternate_phone VARCHAR(20), country VARCHAR(100), state VARCHAR(100),
        district VARCHAR(100), city VARCHAR(100), locality VARCHAR(150),
        pincode VARCHAR(10), address VARCHAR(1000), source VARCHAR(100),
        assigned_employee_id INTEGER, status VARCHAR(20) NOT NULL,
        is_active BOOLEAN NOT NULL, notes TEXT, archived_at DATETIME,
        created_by_id INTEGER, updated_by_id INTEGER, created_at DATETIME NOT NULL,
        updated_at DATETIME NOT NULL
    )
    """,
    """
    CREATE TABLE leads (
        id INTEGER PRIMARY KEY, lead_name VARCHAR(200) NOT NULL,
        institution_id INTEGER, institution_name VARCHAR(200),
        institution_category VARCHAR(20) NOT NULL, contact_person VARCHAR(150),
        contact_number VARCHAR(20), email VARCHAR(255), lead_source VARCHAR(100),
        lead_status VARCHAR(50) NOT NULL, assigned_employee_id INTEGER,
        priority VARCHAR(20) NOT NULL, expected_opportunity TEXT,
        expected_collaboration_date DATE, last_contact_date DATE,
        next_follow_up_date DATE, conversion_date DATE, lost_reason TEXT,
        remarks TEXT, created_by_id INTEGER, created_at DATETIME NOT NULL,
        updated_at DATETIME NOT NULL
    )
    """,
    """
    CREATE TABLE institution_contacts (
        id INTEGER PRIMARY KEY, institution_id INTEGER NOT NULL,
        full_name VARCHAR(150) NOT NULL, designation VARCHAR(100),
        department VARCHAR(100), email VARCHAR(255), phone VARCHAR(20),
        alternate_phone VARCHAR(20), is_primary BOOLEAN NOT NULL,
        preferred_communication VARCHAR(30),
        decision_making_authority BOOLEAN NOT NULL,
        contact_status VARCHAR(20) NOT NULL, notes TEXT,
        created_at DATETIME NOT NULL, updated_at DATETIME NOT NULL,
        archived_at DATETIME
    )
    """,
    """
    CREATE TABLE school_partnerships (
        id INTEGER PRIMARY KEY, institution_id INTEGER NOT NULL,
        partnership_name VARCHAR(200) NOT NULL, start_date DATE NOT NULL,
        end_date DATE, partnership_status VARCHAR(30) NOT NULL,
        academic_year VARCHAR(20) NOT NULL, description TEXT,
        is_active BOOLEAN NOT NULL, created_by_id INTEGER,
        created_at DATETIME NOT NULL, updated_at DATETIME NOT NULL
    )
    """,
    """
    CREATE TABLE college_engagements (
        id INTEGER PRIMARY KEY, institution_id INTEGER NOT NULL,
        engagement_name VARCHAR(200) NOT NULL,
        engagement_type VARCHAR(100) NOT NULL, start_date DATE NOT NULL,
        end_date DATE, engagement_status VARCHAR(30) NOT NULL,
        academic_year VARCHAR(20), description TEXT,
        is_active BOOLEAN NOT NULL, created_by_id INTEGER,
        created_at DATETIME NOT NULL, updated_at DATETIME NOT NULL
    )
    """,
    """
    CREATE TABLE follow_ups (
        id INTEGER PRIMARY KEY, lead_id INTEGER, institution_id INTEGER,
        contact_id INTEGER, assigned_user_id INTEGER, interaction_type VARCHAR(30) NOT NULL,
        interaction_date DATETIME NOT NULL, notes TEXT, outcome TEXT,
        next_follow_up_date DATETIME, follow_up_status VARCHAR(30) NOT NULL,
        created_at DATETIME NOT NULL, updated_at DATETIME NOT NULL
    )
    """,
    """
    CREATE TABLE notifications (
        id INTEGER PRIMARY KEY, recipient_user_id INTEGER NOT NULL,
        title VARCHAR(200) NOT NULL, message TEXT NOT NULL,
        category VARCHAR(50) NOT NULL, related_entity_type VARCHAR(100),
        related_entity_id INTEGER, dedupe_key VARCHAR(200) UNIQUE,
        status VARCHAR(20) NOT NULL, is_read BOOLEAN NOT NULL,
        created_at DATETIME NOT NULL, read_at DATETIME
    )
    """,
    """
    CREATE TABLE notification_preferences (
        id INTEGER PRIMARY KEY,
        user_id INTEGER NOT NULL,
        category VARCHAR(40) NOT NULL,
        in_app_enabled BOOLEAN NOT NULL DEFAULT 1,
        created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        CONSTRAINT uq_notification_preferences_user_category
            UNIQUE (user_id, category),
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    )
    """,
    """
    CREATE INDEX ix_notification_preferences_user_id
    ON notification_preferences (user_id)
    """,
        """
    CREATE TABLE email_outbox (
        id INTEGER PRIMARY KEY,
        recipient VARCHAR(255) NOT NULL,
        subject VARCHAR(255) NOT NULL,
        body TEXT NOT NULL,
        status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
        attempts INTEGER NOT NULL DEFAULT 0,
        last_error TEXT,
        scheduled_at DATETIME NOT NULL,
        sent_at DATETIME,
        created_at DATETIME NOT NULL,
        updated_at DATETIME NOT NULL,
        CONSTRAINT check_email_outbox_status
            CHECK (status IN ('PENDING', 'PROCESSING', 'SENT', 'FAILED')),
        CONSTRAINT check_email_outbox_attempts
            CHECK (attempts >= 0)
    )
    """,
)


class FollowUpReminderTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        with self.engine.begin() as connection:
            for statement in TEST_SCHEMA:
                connection.exec_driver_sql(statement)
        self.session_factory = sessionmaker(bind=self.engine, autoflush=False)
        self.db = self.session_factory()
        self.roles = {
            name: Role(name=name)
            for name in ("ADMIN", "MANAGEMENT", "EMPLOYEE")
        }
        self.db.add_all(self.roles.values())
        self.db.flush()

        self.admin = self._user("Admin", "admin", self.roles["ADMIN"])
        self.manager = self._user(
            "Manager", "manager", self.roles["MANAGEMENT"]
        )
        self.owner = self._user("Owner", "owner", self.roles["EMPLOYEE"])
        self.assignee = self._user(
            "Assignee", "assignee", self.roles["EMPLOYEE"]
        )
        self.other_employee = self._user(
            "Other", "other", self.roles["EMPLOYEE"]
        )
        self.db.flush()
        self.manager_id = self.manager.id
        self.assignee_id = self.assignee.id
        self.other_employee_id = self.other_employee.id

        self.lead = Lead(
            lead_name="Private lead",
            institution_category="SCHOOL",
            institution_name="Private institution",
            assigned_employee_id=self.owner.id,
        )
        self.db.add(self.lead)
        self.db.flush()
        self.follow_up = FollowUp(
            lead_id=self.lead.id,
            assigned_user_id=self.assignee.id,
            interaction_type="PHONE_CALL",
            interaction_date=datetime(2026, 1, 1, 3, tzinfo=timezone.utc),
            next_follow_up_date=datetime(2026, 1, 2, 4, tzinfo=timezone.utc),
            follow_up_status="SCHEDULED",
        )
        self.db.add(self.follow_up)
        self.db.commit()
        self.follow_up_id = self.follow_up.id

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def _user(self, name, email, role):
        user = User(
            full_name=name,
            email=f"{email}@example.test",
            hashed_password="test-hash",
            role=role,
            is_active=True,
        )
        self.db.add(user)
        return user

    def _notifications(self, recipient_id):
        return (
            self.db.query(Notification)
            .filter(Notification.recipient_user_id == recipient_id)
            .order_by(Notification.id)
            .all()
        )

    def test_reminders_are_idempotent_across_reopened_sessions_and_scoped(self):
        before_due = datetime(2026, 1, 1, 6, tzinfo=timezone.utc)
        self.assertEqual(
            generate_follow_up_reminders(self.db, before_due),
            1,
        )
        self.assertEqual(
            [item.category for item in self._notifications(self.assignee_id)],
            ["FOLLOW_UP_UPCOMING"],
        )
        self.assertNotIn(
            "Private lead",
            self._notifications(self.assignee_id)[0].message,
        )

        self.db.close()
        self.db = self.session_factory()
        self.assertEqual(
            generate_follow_up_reminders(self.db, before_due),
            0,
        )

        after_due = datetime(2026, 1, 2, 5, tzinfo=timezone.utc)
        self.assertEqual(
            generate_follow_up_reminders(self.db, after_due),
            4,
        )
        self.assertEqual(
            [item.category for item in self._notifications(self.assignee_id)],
            [
                "FOLLOW_UP_UPCOMING",
                "FOLLOW_UP_DUE_TODAY",
                "FOLLOW_UP_OVERDUE",
            ],
        )
        self.assertEqual(
            len(self._notifications(self.other_employee_id)),
            0,
        )
        manager_message = self._notifications(self.manager_id)[0].message
        self.assertIn("Private lead", manager_message)
        self.assertEqual(
            generate_follow_up_reminders(self.db, after_due),
            0,
        )

    def test_reassignment_and_completion_notifications_use_follow_up_service(self):
        update_data = FollowUpUpdate(assigned_user_id=self.other_employee.id)
        with patch.object(follow_up_service, "_record_audit"):
            follow_up_service.update_follow_up(
                self.db,
                self.follow_up_id,
                update_data,
                self.manager,
            )

        reassignment = self._notifications(self.other_employee_id)
        self.assertEqual(len(reassignment), 1)
        self.assertEqual(reassignment[0].category, "FOLLOW_UP_REASSIGNED")
        self.assertEqual(reassignment[0].related_entity_type, "FOLLOW_UP")
        self.assertEqual(reassignment[0].related_entity_id, self.follow_up_id)

        status_data = FollowUpStatusUpdate(
            follow_up_status="COMPLETED",
            outcome="Completed successfully",
        )
        with patch.object(follow_up_service, "_record_audit"):
            follow_up_service.update_follow_up_status(
                self.db,
                self.follow_up_id,
                status_data,
                self.other_employee,
            )

        categories = [
            item.category
            for item in self._notifications(self.other_employee_id)
        ]
        self.assertEqual(
            categories,
            ["FOLLOW_UP_REASSIGNED", "FOLLOW_UP_COMPLETED"],
        )

    def test_existing_notification_read_clear_operations_remain_available(self):
        notification_service.create_notification(
            self.db,
            recipient_user_id=self.assignee_id,
            title="Reminder",
            message="Due soon",
            category="FOLLOW_UP_UPCOMING",
            related_entity_type="FOLLOW_UP",
            related_entity_id=self.follow_up_id,
        )
        self.db.commit()
        notification = self._notifications(self.assignee_id)[0]

        notification_service.mark_read(
            self.db,
            notification.id,
            self.assignee_id,
        )
        self.assertTrue(notification.is_read)

        notification_service.clear(
            self.db,
            notification.id,
            self.assignee_id,
        )
        notifications, total = notification_service.list_notifications(
            self.db,
            self.assignee_id,
        )
        self.assertEqual((notifications, total), ([], 0))

    def test_follow_up_update_cannot_reassign_record_to_an_unauthorized_lead(self):
        private_lead = Lead(
            lead_name="Another employee's lead",
            institution_category="SCHOOL",
            institution_name="Another institution",
            assigned_employee_id=self.other_employee_id,
        )
        self.db.add(private_lead)
        self.db.flush()

        with self.assertRaises(HTTPException) as raised:
            follow_up_service.update_follow_up(
                self.db,
                self.follow_up_id,
                FollowUpUpdate(lead_id=private_lead.id),
                self.assignee,
            )

        self.assertEqual(raised.exception.status_code, 404)

    def test_follow_up_create_and_reschedule_persist_dates_and_assignee(self):
        create_data = FollowUpCreate(
            lead_id=self.lead.id,
            assigned_user_id=self.assignee_id,
            interaction_type="MEETING",
            interaction_date=datetime(2026, 1, 4, 9, 0),
            next_follow_up_date=datetime(2026, 1, 5, 10, 30),
            notes="Initial notes",
        )
        with patch.object(follow_up_service, "_record_audit"):
            created = follow_up_service.create_follow_up(
                self.db,
                create_data,
                self.owner,
            )

        updated_date = datetime(2026, 1, 6, 11, 0)
        with patch.object(follow_up_service, "_record_audit"):
            updated = follow_up_service.update_follow_up(
                self.db,
                created.id,
                FollowUpUpdate(
                    next_follow_up_date=updated_date,
                    notes="Rescheduled notes",
                ),
                self.manager,
            )

        self.assertEqual(updated.assigned_user_id, self.assignee_id)
        self.assertEqual(updated.next_follow_up_date, updated_date)
        self.assertEqual(updated.notes, "Rescheduled notes")

    def test_lead_create_persists_a_valid_assignee(self):
        data = LeadCreate(
            lead_name="New prospect",
            institution_name="New college",
            institution_category="COLLEGE",
            assigned_employee_id=self.assignee_id,
        )

        with patch.object(lead_service, "_record_lead_audit"):
            lead = lead_service.create_lead(self.db, data, self.manager)

        self.assertEqual(lead.assigned_employee_id, self.assignee_id)
        self.assertEqual(lead.lead_status, "NEW")

    def test_lead_create_rejects_duplicate_active_email(self):
        first = LeadCreate(
            lead_name="First prospect",
            institution_name="First institution",
            institution_category="SCHOOL",
            email="duplicate@ioftcrm.com",
        )
        duplicate = LeadCreate(
            lead_name="Second prospect",
            institution_name="Second institution",
            institution_category="SCHOOL",
            email="duplicate@ioftcrm.com",
        )

        with patch.object(lead_service, "_record_lead_audit"):
            lead_service.create_lead(self.db, first, self.manager)
            with self.assertRaises(HTTPException) as raised:
                lead_service.create_lead(self.db, duplicate, self.manager)

        self.assertEqual(raised.exception.status_code, 409)

    def test_lead_update_checks_institution_duplicates_without_email(self):
        existing = Lead(
            lead_name="Existing lead",
            institution_category="SCHOOL",
            institution_name="Duplicate institution",
            lead_status="NEW",
        )
        changing = Lead(
            lead_name="Lead to update",
            institution_category="SCHOOL",
            institution_name="Different institution",
            lead_status="NEW",
        )
        self.db.add_all([existing, changing])
        self.db.commit()

        with self.assertRaises(HTTPException) as raised:
            lead_service.update_lead(
                self.db,
                changing.id,
                LeadUpdate(institution_name="Duplicate institution"),
                self.manager,
            )

        self.assertEqual(raised.exception.status_code, 409)

    def test_lost_lead_cannot_return_to_new_while_duplicate_is_active(self):
        self.lead.lead_status = "LOST"
        duplicate = Lead(
            lead_name="Duplicate active lead",
            institution_category=self.lead.institution_category,
            institution_name=self.lead.institution_name,
            lead_status="NEW",
        )
        self.db.add(duplicate)
        self.db.commit()

        with self.assertRaises(HTTPException) as raised:
            lead_service.update_lead_status(
                self.db,
                self.lead.id,
                LeadStatusUpdate(lead_status="NEW"),
                self.manager,
            )

        self.assertEqual(raised.exception.status_code, 409)

    def test_employee_lead_listing_and_detail_are_assignment_scoped(self):
        private_lead = Lead(
            lead_name="Other employee lead",
            institution_category="SCHOOL",
            institution_name="Other institution",
            assigned_employee_id=self.other_employee_id,
        )
        self.db.add(private_lead)
        self.db.commit()

        result = lead_service.list_leads(
            self.db,
            current_user=self.owner,
        )
        self.assertEqual(
            [lead.id for lead in result["leads"]],
            [self.lead.id],
        )

        with self.assertRaises(HTTPException) as raised:
            lead_service.get_lead(self.db, private_lead.id, self.owner)
        self.assertEqual(raised.exception.status_code, 404)

    def test_lead_follow_up_date_filter_and_pagination(self):
        dated_leads = [
            Lead(
                lead_name=f"Dated lead {day}",
                institution_category="SCHOOL",
                institution_name=f"Dated institution {day}",
                next_follow_up_date=date(2026, 1, day),
            )
            for day in (4, 5, 6)
        ]
        self.db.add_all(dated_leads)
        self.db.commit()

        result = lead_service.list_leads(
            self.db,
            skip=1,
            limit=1,
            next_follow_up_from=date(2026, 1, 5),
            next_follow_up_to=date(2026, 1, 6),
            current_user=self.manager,
        )
        self.assertEqual(result["total"], 2)
        self.assertEqual(len(result["leads"]), 1)
        self.assertEqual(result["leads"][0].next_follow_up_date, date(2026, 1, 5))

    def test_school_conversion_creates_institution_contact_and_preserves_history(self):
        lead = Lead(
            lead_name="School prospect",
            institution_name="New conversion school",
            institution_category="SCHOOL",
            lead_status="PROPOSAL",
            contact_person="School contact",
            contact_number="1234567890",
            created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        )
        self.db.add(lead)
        self.db.flush()
        history = FollowUp(
            lead_id=lead.id,
            assigned_user_id=self.assignee_id,
            interaction_type="PHONE_CALL",
            interaction_date=datetime(2026, 1, 2, tzinfo=timezone.utc),
            follow_up_status="COMPLETED",
            outcome="Initial conversation",
        )
        self.db.add(history)
        self.db.commit()

        request = LeadConversionRequest(
            institution_name="New conversion school",
            institution_category="SCHOOL",
            city="Pune",
            conversion_date=date(2026, 2, 1),
            start_date=date(2026, 2, 10),
            collaboration_name="School Partnership",
            academic_year="2026-2027",
        )
        with patch.object(conversion_service.audit_service, "create_log"):
            result = conversion_service.convert_lead(
                self.db,
                lead.id,
                request,
                self.admin,
            )

        self.assertEqual(result["collaboration_type"], "SchoolPartnership")
        self.assertEqual(result["lead"].lead_status, "CONVERTED")
        self.assertEqual(result["contact_id"] is not None, True)
        self.assertEqual(
            self.db.query(SchoolPartnership)
            .filter(SchoolPartnership.institution_id == result["institution_id"])
            .count(),
            1,
        )
        self.assertEqual(
            self.db.query(FollowUp).filter(FollowUp.id == history.id).one().lead_id,
            lead.id,
        )

        with patch.object(conversion_service.audit_service, "create_log"):
            with self.assertRaises(HTTPException) as raised:
                conversion_service.convert_lead(
                    self.db,
                    lead.id,
                    request,
                    self.admin,
                )
        self.assertEqual(raised.exception.status_code, 409)

    def test_college_conversion_prevents_duplicate_engagements(self):
        institution = Institution(
            name="Existing college",
            institution_type="COLLEGE",
            city="Chennai",
            status="ACTIVE",
            is_active=True,
        )
        self.db.add(institution)
        self.db.flush()
        leads = [
            Lead(
                lead_name=f"College prospect {index}",
                institution_id=institution.id,
                institution_category="COLLEGE",
                lead_status="PROPOSAL",
                created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
            )
            for index in (1, 2)
        ]
        self.db.add_all(leads)
        self.db.commit()
        request = LeadConversionRequest(
            institution_id=institution.id,
            institution_category="COLLEGE",
            conversion_date=date(2026, 2, 1),
            start_date=date(2026, 2, 10),
            collaboration_name="College workshop",
            academic_year="2026-2027",
            engagement_type="WORKSHOP",
        )

        with patch.object(conversion_service.audit_service, "create_log"):
            result = conversion_service.convert_lead(
                self.db,
                leads[0].id,
                request,
                self.admin,
            )
        self.assertEqual(result["collaboration_type"], "CollegeEngagement")
        self.assertEqual(
            self.db.query(CollegeEngagement)
            .filter(CollegeEngagement.institution_id == institution.id)
            .count(),
            1,
        )

        with patch.object(conversion_service.audit_service, "create_log"):
            with self.assertRaises(HTTPException) as raised:
                conversion_service.convert_lead(
                    self.db,
                    leads[1].id,
                    request,
                    self.admin,
                )
        self.assertEqual(raised.exception.status_code, 409)
        self.assertEqual(
            self.db.query(Lead).filter(Lead.id == leads[1].id).one().lead_status,
            "PROPOSAL",
        )


if __name__ == "__main__":
    unittest.main()
