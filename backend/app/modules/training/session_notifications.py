"""Scheduled in-app reminders for upcoming assigned training sessions."""

import asyncio
import logging
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session, joinedload

from app.database.session import SessionLocal
from app.modules.notifications.service import notification_service
from app.modules.training.batch import Batch
from app.modules.training.trainer_assignment import TrainerAssignment
from app.modules.training.training_session import TrainingSession
from app.modules.trainers.trainer import Trainer

logger = logging.getLogger(__name__)
CRM_TIMEZONE = ZoneInfo("Asia/Kolkata")


def _session_recipients(db: Session, session: TrainingSession):
    batch = db.query(Batch).filter(Batch.id == session.batch_id).first()
    if batch is None:
        return []

    assignments = (
        db.query(TrainerAssignment)
        .join(Trainer, Trainer.id == TrainerAssignment.trainer_id)
        .options(joinedload(TrainerAssignment.trainer).joinedload(Trainer.user))
        .filter(
            TrainerAssignment.assignment_status.in_(("ASSIGNED", "IN_PROGRESS")),
            Trainer.lifecycle_status == "ACTIVE",
            (
                (TrainerAssignment.training_session_id == session.id)
                | (TrainerAssignment.batch_id == session.batch_id)
                | (
                    TrainerAssignment.batch_id.is_(None)
                    & TrainerAssignment.training_session_id.is_(None)
                    & (TrainerAssignment.training_program_id == batch.training_program_id)
                )
            ),
        )
        .all()
    )

    recipients = {}
    for assignment in assignments:
        trainer = assignment.trainer
        user = trainer.user if trainer is not None else None
        if user is not None and user.is_active:
            recipients[user.id] = user
    return list(recipients.values())


def generate_training_session_reminders(
    db: Session,
    now: datetime | None = None,
) -> int:
    now_utc = now or datetime.now(timezone.utc)
    if now_utc.tzinfo is None:
        now_utc = now_utc.replace(tzinfo=timezone.utc)
    local_today = now_utc.astimezone(CRM_TIMEZONE).date()
    tomorrow = local_today + timedelta(days=1)

    sessions = (
        db.query(TrainingSession)
        .options(joinedload(TrainingSession.batch))
        .filter(
            TrainingSession.session_status == "SCHEDULED",
            TrainingSession.session_date.in_((local_today, tomorrow)),
        )
        .all()
    )

    created = 0
    for session in sessions:
        is_today = session.session_date == local_today
        category = "TRAINING_SESSION_TODAY" if is_today else "TRAINING_SESSION_UPCOMING"
        title = "Training session today" if is_today else "Upcoming training session tomorrow"
        stamp = (
            session.updated_at.isoformat(timespec="microseconds")
            if session.updated_at
            else f"{session.session_date.isoformat()}:{session.start_time.isoformat()}"
        )
        for recipient in _session_recipients(db, session):
            created += int(notification_service.create_notification(
                db,
                recipient_user_id=recipient.id,
                title=title,
                message=(
                    f"'{session.session_title}' is scheduled for "
                    f"{session.session_date:%d %b %Y} at "
                    f"{session.start_time:%I:%M %p}."
                ),
                category=category,
                related_entity_type="TRAINING_SESSION",
                related_entity_id=session.id,
                dedupe_key=(
                    f"training-session:{session.id}:{category.lower()}:"
                    f"{stamp}:user:{recipient.id}"
                ),
                email_details={
                    "Session": session.session_title,
                    "Topic": session.topic,
                    "Description": session.description,
                    "Training Program": session.batch.training_program.program_name if session.batch and session.batch.training_program else None,
                    "Batch": session.batch.batch_name if session.batch else None,
                    "Batch Code": session.batch.batch_code if session.batch else None,
                    "Date": session.session_date.strftime("%A, %d %B %Y"),
                    "Time": f"{session.start_time:%I:%M %p} - {session.end_time:%I:%M %p}",
                    "Duration": f"{session.duration_minutes} minutes",
                    "Location": session.location or (session.batch.location if session.batch else None),
                    "Session Status": session.session_status.replace("_", " ").title(),
                },
            ))

    if created:
        db.commit()
    return created


def run_training_session_reminder_check() -> int:
    db = SessionLocal()
    try:
        created = generate_training_session_reminders(db)
        logger.info("Training session reminder check created %s notifications.", created)
        return created
    except Exception:
        db.rollback()
        logger.exception("Training session reminder check failed.")
        raise
    finally:
        db.close()


async def run_training_session_reminder_scheduler(
    interval_seconds: int = 15 * 60,
) -> None:
    logger.info("Training session reminder scheduler started.")
    while True:
        try:
            await asyncio.to_thread(run_training_session_reminder_check)
        except asyncio.CancelledError:
            logger.info("Training session reminder scheduler stopped.")
            raise
        except Exception:
            logger.exception("Training session reminder scheduler run failed.")
        await asyncio.sleep(interval_seconds)
