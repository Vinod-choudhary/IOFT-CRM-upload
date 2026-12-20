"""Daily agreement expiry and renewal reminder processing."""
import asyncio
import logging
from datetime import datetime, timedelta, timezone

from app.database.session import SessionLocal
from app.database.models import User
from app.modules.agreements.models import Agreement, AgreementEvent
from app.modules.notifications.service import notification_service

logger = logging.getLogger(__name__)


def process_agreement_expiry(db, now=None) -> int:
    now = now or datetime.now(timezone.utc)
    cutoff = now + timedelta(days=30)
    created = 0
    agreements = db.query(Agreement).filter(
        Agreement.status.in_(["ACCEPTED", "RENEWAL_PENDING"]),
        Agreement.expiry_date.isnot(None),
        Agreement.expiry_date <= cutoff,
    ).all()
    for agreement in agreements:
        expiry = agreement.expiry_date
        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=timezone.utc)
        days_left = (expiry.date() - now.date()).days
        if days_left < 0 and agreement.status != "EXPIRED":
            agreement.status = "EXPIRED"
            db.add(AgreementEvent(agreement_id=agreement.id, event_type="EXPIRED", details={"expiry_date": expiry.isoformat()}))
        recipients = {agreement.created_by_id}
        if agreement.institution_id:
            from app.modules.institutions.institution import Institution
            institution = db.query(Institution).filter(Institution.id == agreement.institution_id).first()
            if institution and institution.assigned_employee_id:
                recipients.add(institution.assigned_employee_id)
        for recipient_id in recipients:
            created += int(notification_service.create_notification(
                db, recipient_user_id=recipient_id,
                title="Agreement expired" if days_left < 0 else "Agreement expiry approaching",
                message=f"Agreement {agreement.agreement_uid} ({agreement.title}) {'has expired' if days_left < 0 else f'expires in {days_left} day(s)' }.",
                category="AGREEMENT_EXPIRED" if days_left < 0 else "AGREEMENT_EXPIRY",
                related_entity_type="AGREEMENT", related_entity_id=agreement.id,
                dedupe_key=f"agreement:{agreement.id}:expiry:{expiry.date().isoformat()}:user:{recipient_id}",
            ))
    db.commit()
    return created


async def run_agreement_expiry_scheduler():
    while True:
        db = SessionLocal()
        try:
            count = process_agreement_expiry(db)
            if count:
                logger.info("Created %s agreement expiry notifications", count)
        except Exception:
            db.rollback()
            logger.exception("Agreement expiry scheduler failed")
        finally:
            db.close()
        await asyncio.sleep(24 * 60 * 60)
