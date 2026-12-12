import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.models import FollowUp, Lead, Notification, Role, User
from app.modules.leads.follow_up_schemas import (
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
        id INTEGER PRIMARY KEY, full_name VARCHAR(150) NOT NULL,
        email VARCHAR(255) NOT NULL, hashed_password VARCHAR(255) NOT NULL,
        role_id INTEGER NOT NULL, is_active BOOLEAN NOT NULL,
        token_version INTEGER NOT NULL, created_at DATETIME NOT NULL,
        updated_at DATETIME NOT NULL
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


if __name__ == "__main__":
    unittest.main()
