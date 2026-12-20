"""Scheduled expiry reminders for central CRM documents."""

import asyncio
import logging
from datetime import date, datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.database.session import SessionLocal
from app.modules.audit.service import audit_service
from app.modules.documents.model import CRMDocument
from app.modules.notifications.service import notification_service
from app.modules.users.role import Role
from app.modules.users.user import User

logger = logging.getLogger(__name__)
REMINDER_DAYS = (30, 7, 1)
MANAGEMENT_ROLES = ("ADMIN", "MANAGEMENT")


def _recipients(db: Session, document: CRMDocument) -> list[User]:
    """Notify the uploader and active admin/management users."""
    users = {}
    uploader = db.query(User).filter(User.id == document.uploaded_by_id, User.is_active.is_(True)).first()
    if uploader is not None:
        users[uploader.id] = uploader
    managers = (
        db.query(User)
        .join(Role, User.role_id == Role.id)
        .filter(User.is_active.is_(True), Role.name.in_(MANAGEMENT_ROLES))
        .all()
    )
    for user in managers:
        users[user.id] = user
    return list(users.values())


def generate_document_expiry_notifications(db: Session, today: date | None = None) -> int:
    """Create deduplicated 30/7/1-day and expired notifications."""
    current_day = today or datetime.now(timezone.utc).date()
    documents = (
        db.query(CRMDocument)
        .filter(CRMDocument.expiry_date.is_not(None), CRMDocument.status.notin_(("ARCHIVED", "SUPERSEDED")))
        .all()
    )
    created = 0
    for document in documents:
        expiry = document.expiry_date
        days_remaining = (expiry - current_day).days
        if days_remaining in REMINDER_DAYS:
            reminder_code = f"D{days_remaining}"
            title = "Document expiry approaching"
            message = f"'{document.document_name}' expires in {days_remaining} day(s), on {expiry:%d %b %Y}. Please review or upload a renewed version."
        elif days_remaining <= 0:
            reminder_code = "EXPIRED"
            title = "CRM document expired"
            message = f"'{document.document_name}' expired on {expiry:%d %b %Y}. Please review its status and upload a renewed version if required."
            if document.status != "EXPIRED":
                previous_status = document.status
                document.status = "EXPIRED"
                audit_service.create_log(
                    db,
                    actor_id=None,
                    action="DOCUMENT_EXPIRED",
                    module_name="Document Management",
                    entity_type="CRMDocument",
                    entity_id=document.id,
                    description=f"Document automatically marked expired on {current_day.isoformat()}.",
                    old_values={"status": previous_status},
                    new_values={"status": "EXPIRED", "expiry_date": expiry.isoformat()},
                    commit=False,
                )
        else:
            continue

        for recipient in _recipients(db, document):
            created += int(notification_service.create_notification(
                db,
                recipient_user_id=recipient.id,
                title=title,
                message=message,
                category="DOCUMENT_EXPIRY",
                related_entity_type="CRM_DOCUMENT",
                related_entity_id=document.id,
                dedupe_key=f"crm-document:{document.id}:expiry:{expiry.isoformat()}:{reminder_code}:user:{recipient.id}",
            ))

    if created or any(doc.status == "EXPIRED" for doc in documents):
        db.commit()
    return created


def run_document_expiry_check() -> int:
    db = SessionLocal()
    try:
        count = generate_document_expiry_notifications(db)
        logger.info("Document expiry check created %s notifications.", count)
        return count
    except Exception:
        db.rollback()
        logger.exception("Document expiry check failed.")
        raise
    finally:
        db.close()


async def run_document_expiry_scheduler(interval_seconds: int = 60 * 60 * 24) -> None:
    logger.info("Document expiry scheduler started.")
    while True:
        try:
            await asyncio.to_thread(run_document_expiry_check)
        except asyncio.CancelledError:
            logger.info("Document expiry scheduler stopped.")
            raise
        except Exception:
            logger.exception("Document expiry scheduler run failed.")
        await asyncio.sleep(interval_seconds)
