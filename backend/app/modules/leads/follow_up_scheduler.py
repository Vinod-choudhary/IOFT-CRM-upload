import logging
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy.orm import Session, joinedload

from app.database.models import User
from app.database.session import SessionLocal
from app.modules.leads.follow_up import FollowUp
from app.modules.leads.follow_up_notifications import (
    CRM_TIMEZONE,
    _as_aware_utc,
    create_follow_up_notification,
)


logger = logging.getLogger(__name__)


def _day_start_utc(local_date: date) -> datetime:
    local_start = datetime.combine(
        local_date,
        time.min,
        tzinfo=CRM_TIMEZONE,
    )
    return local_start.astimezone(timezone.utc)


def _dedupe_timestamp(value: datetime) -> str:
    return _as_aware_utc(value).isoformat(timespec="microseconds")


def generate_follow_up_reminders(
    db: Session,
    now: datetime | None = None,
) -> int:
    now_utc = _as_aware_utc(now or datetime.now(timezone.utc))

    today = now_utc.astimezone(CRM_TIMEZONE).date()
    tomorrow = today + timedelta(days=1)
    day_after_tomorrow = tomorrow + timedelta(days=1)

    day_after_tomorrow_utc = _day_start_utc(day_after_tomorrow)

    active_users = (
        db.query(User)
        .options(joinedload(User.role))
        .filter(User.is_active.is_(True))
        .all()
    )

    users_by_id = {
        user.id: user
        for user in active_users
    }

    managers = [
        user
        for user in active_users
        if user.role is not None
        and user.role.name.strip().upper() in {"ADMIN", "MANAGEMENT"}
    ]

    follow_ups = (
        db.query(FollowUp)
        .options(
            joinedload(FollowUp.lead),
            joinedload(FollowUp.institution),
        )
        .filter(
            FollowUp.follow_up_status == "SCHEDULED",
            FollowUp.next_follow_up_date.isnot(None),
            FollowUp.next_follow_up_date < day_after_tomorrow_utc,
        )
        .yield_per(500)
    )

    created_count = 0

    for follow_up in follow_ups:
        due_at = _as_aware_utc(
            follow_up.next_follow_up_date
        )

        due_date = due_at.astimezone(
            CRM_TIMEZONE
        ).date()

        assignee = users_by_id.get(
            follow_up.assigned_user_id
        )

        timestamp_key = _dedupe_timestamp(due_at)

        # Upcoming follow-up reminder
        if assignee is not None and due_date == tomorrow:
            created_count += create_follow_up_notification(
                db,
                follow_up=follow_up,
                recipient=assignee,
                category="FOLLOW_UP_UPCOMING",
                title="Upcoming follow-up tomorrow",
                event_time=due_at,
                time_label="due on",
                dedupe_key=(
                    f"follow-up:{follow_up.id}:upcoming:"
                    f"{timestamp_key}:user:{assignee.id}"
                ),
            )

        # Follow-up due today
        if assignee is not None and due_date == today:
            created_count += create_follow_up_notification(
                db,
                follow_up=follow_up,
                recipient=assignee,
                category="FOLLOW_UP_DUE_TODAY",
                title="Follow-up due today",
                event_time=due_at,
                time_label="due on",
                dedupe_key=(
                    f"follow-up:{follow_up.id}:due-today:"
                    f"{today.isoformat()}:user:{assignee.id}"
                ),
            )

        # Overdue follow-up reminder
        if due_at < now_utc:
            recipients = list(managers)

            if assignee is not None:
                recipients.append(assignee)

            for recipient in recipients:
                created_count += create_follow_up_notification(
                    db,
                    follow_up=follow_up,
                    recipient=recipient,
                    category="FOLLOW_UP_OVERDUE",
                    title="Overdue follow-up",
                    event_time=due_at,
                    time_label="was due on",
                    dedupe_key=(
                        f"follow-up:{follow_up.id}:overdue:"
                        f"{timestamp_key}:user:{recipient.id}"
                    ),
                )

    if created_count:
        db.commit()

    return created_count


def run_follow_up_reminder_check() -> int:
    started_at = datetime.now(timezone.utc)
    db = SessionLocal()

    try:
        logger.info(
            "Starting follow-up reminder check."
        )

        created_count = generate_follow_up_reminders(db)

        duration = (
            datetime.now(timezone.utc) - started_at
        ).total_seconds()

        logger.info(
            "Follow-up reminder check completed. "
            "Notifications created: %s. "
            "Duration: %.2f seconds.",
            created_count,
            duration,
        )

        return created_count

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


async def run_follow_up_reminder_scheduler(
    interval_seconds: int = 15 * 60,
) -> None:
    import asyncio

    logger.info(
        "Follow-up reminder scheduler started. "
        "Interval: %s seconds.",
        interval_seconds,
    )

    while True:
        try:
            await asyncio.to_thread(
                run_follow_up_reminder_check
            )

        except asyncio.CancelledError:
            logger.info(
                "Follow-up reminder scheduler cancellation requested."
            )
            raise

        except Exception:
            logger.exception(
                "Follow-up reminder scheduler run failed."
            )

        await asyncio.sleep(interval_seconds)