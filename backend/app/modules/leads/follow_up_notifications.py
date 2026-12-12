from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.database.models import User
from app.modules.leads.follow_up import FollowUp
from app.modules.notifications.service import notification_service


CRM_TIMEZONE = ZoneInfo("Asia/Kolkata")


def _as_aware_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _display_time(value: datetime) -> str:
    return _as_aware_utc(value).astimezone(CRM_TIMEZONE).strftime(
        "%d %b %Y, %I:%M %p %Z"
    )


def _event_key(follow_up: FollowUp) -> str:
    return follow_up.updated_at.isoformat(timespec="microseconds")


def _authorized_record_reference(
    follow_up: FollowUp,
    recipient: User,
) -> str | None:
    role = recipient.role.name.strip().upper() if recipient.role else ""

    if role in {"ADMIN", "MANAGEMENT"}:
        if follow_up.lead is not None:
            return f"lead {follow_up.lead.lead_name}"
        if follow_up.institution is not None:
            return f"institution {follow_up.institution.name}"

    if role == "EMPLOYEE":
        if (
            follow_up.lead is not None
            and follow_up.lead.assigned_employee_id == recipient.id
        ):
            return f"lead {follow_up.lead.lead_name}"
        if (
            follow_up.institution is not None
            and follow_up.institution.assigned_employee_id == recipient.id
        ):
            return f"institution {follow_up.institution.name}"

    return None


def create_follow_up_notification(
    db: Session,
    *,
    follow_up: FollowUp,
    recipient: User,
    category: str,
    title: str,
    event_time: datetime,
    time_label: str,
    dedupe_key: str,
) -> bool:
    reference = _authorized_record_reference(follow_up, recipient)
    reference_text = f" for {reference}" if reference else ""
    return notification_service.create_notification(
        db,
        recipient_user_id=recipient.id,
        title=title,
        message=(
            f"{follow_up.interaction_type.replace('_', ' ').title()} "
            f"follow-up #{follow_up.id}{reference_text}; "
            f"{time_label} {_display_time(event_time)}."
        ),
        category=category,
        related_entity_type="FOLLOW_UP",
        related_entity_id=follow_up.id,
        dedupe_key=dedupe_key,
    )


def create_reassignment_notification(
    db: Session,
    *,
    follow_up: FollowUp,
    recipient: User | None,
) -> bool:
    if recipient is None:
        return False

    return create_follow_up_notification(
        db,
        follow_up=follow_up,
        recipient=recipient,
        category="FOLLOW_UP_REASSIGNED",
        title="Follow-up assigned to you",
        event_time=follow_up.next_follow_up_date or follow_up.interaction_date,
        time_label=(
            "due on"
            if follow_up.next_follow_up_date is not None
            else "activity date"
        ),
        dedupe_key=(
            f"follow-up:{follow_up.id}:reassigned:"
            f"{_event_key(follow_up)}:user:{recipient.id}"
        ),
    )


def create_completion_notification(
    db: Session,
    *,
    follow_up: FollowUp,
    recipient: User | None,
) -> bool:
    if recipient is None:
        return False

    return create_follow_up_notification(
        db,
        follow_up=follow_up,
        recipient=recipient,
        category="FOLLOW_UP_COMPLETED",
        title="Follow-up completed",
        event_time=datetime.now(timezone.utc),
        time_label="completed on",
        dedupe_key=(
            f"follow-up:{follow_up.id}:completed:"
            f"{_event_key(follow_up)}:user:{recipient.id}"
        ),
    )
