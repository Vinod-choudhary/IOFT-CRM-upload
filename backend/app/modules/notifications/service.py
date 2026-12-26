from datetime import datetime, timezone
from html import escape

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.notifications.models import Notification
from app.modules.notifications.preferences import NotificationPreference
from app.modules.notifications.email_outbox_service import enqueue_email
from app.modules.users.user import User


PREFERENCE_CATEGORIES = ("FOLLOW_UP", "TRAINING", "ASSIGNMENT", "ACCOUNT")


def _preference_category(notification_category: str) -> str | None:
    normalized = (notification_category or "").strip().upper()
    if normalized.startswith("FOLLOW_UP"):
        return "FOLLOW_UP"
    if normalized.startswith(("TRAINING", "SESSION", "PROGRAM")):
        return "TRAINING"
    if normalized.startswith(("ASSIGNMENT", "TRAINER_ASSIGNMENT")):
        return "ASSIGNMENT"
    if normalized.startswith(("TRAINER_IDENTITY", "ACCOUNT")):
        return "ACCOUNT"
    # Unclassified/system notifications remain enabled and cannot be disabled
    # through personal category preferences.
    return None


class NotificationService:
    @staticmethod
    def _category_enabled(db: Session, recipient_user_id: int, category: str) -> bool:
        preference_category = _preference_category(category)
        if preference_category is None:
            return True
        preference = db.query(NotificationPreference).filter(
            NotificationPreference.user_id == recipient_user_id,
            NotificationPreference.category == preference_category,
        ).first()
        return preference is None or preference.in_app_enabled

    @staticmethod
    def get_preferences(db: Session, user_id: int) -> list[dict]:
        stored = {
            item.category: item
            for item in db.query(NotificationPreference).filter(
                NotificationPreference.user_id == user_id
            ).all()
        }
        return [
            {
                "category": category,
                "in_app_enabled": stored[category].in_app_enabled if category in stored else True,
                "updated_at": stored[category].updated_at if category in stored else None,
            }
            for category in PREFERENCE_CATEGORIES
        ]

    @staticmethod
    def update_preferences(db: Session, user_id: int, items: list) -> list[dict]:
        supplied = {item.category: item.in_app_enabled for item in items}
        if len(supplied) != len(items):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Each notification category may be provided only once.",
            )
        invalid = set(supplied) - set(PREFERENCE_CATEGORIES)
        if invalid:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="One or more notification categories are not configurable.",
            )
        try:
            existing = {
                item.category: item
                for item in db.query(NotificationPreference).filter(
                    NotificationPreference.user_id == user_id
                ).all()
            }
            now = datetime.now(timezone.utc)
            for category, enabled in supplied.items():
                preference = existing.get(category)
                if preference is None:
                    db.add(NotificationPreference(
                        user_id=user_id,
                        category=category,
                        in_app_enabled=enabled,
                        updated_at=now,
                    ))
                else:
                    preference.in_app_enabled = enabled
                    preference.updated_at = now
            db.commit()
        except Exception:
            db.rollback()
            raise
        return NotificationService.get_preferences(db, user_id)

    @staticmethod
    def _email_content(
        *, recipient_name: str, title: str, message: str,
        category: str, details: dict | None = None,
    ) -> tuple[str, str]:
        safe_name = recipient_name or "there"
        detail_items = []
        text_lines = [f"Hello {safe_name},", "", title, "", message]
        for label, value in (details or {}).items():
            if value is None or str(value).strip() == "":
                continue
            clean_label = str(label).replace("_", " ").strip().title()
            clean_value = str(value).strip()
            text_lines.append(f"{clean_label}: {clean_value}")
            detail_items.append(
                '<tr>'
                f'<td style="padding:10px 12px;border-bottom:1px solid #e8edf3;color:#64748b;font-size:13px;width:34%;">{escape(clean_label)}</td>'
                f'<td style="padding:10px 12px;border-bottom:1px solid #e8edf3;color:#172033;font-size:14px;">{escape(clean_value)}</td>'
                '</tr>'
            )
        text_lines.extend(["", "Please sign in to IOFT CRM to review the record and take any required action.", "", "Regards,", "IOFT CRM Team"])
        details_html = "".join(detail_items)
        category_label = escape(category.replace("_", " ").title())
        html_body = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"></head>
<body style="margin:0;padding:24px;background:#f3f6fa;font-family:Arial,Helvetica,sans-serif;color:#172033;">
<table role="presentation" cellpadding="0" cellspacing="0" border="0" width="100%" style="max-width:640px;margin:0 auto;background:#ffffff;border:1px solid #e5eaf1;border-radius:12px;overflow:hidden;">
<tr><td style="padding:22px 28px;background:#111827;color:#ffffff;font-size:18px;font-weight:700;">IOFT CRM <span style="font-size:12px;font-weight:400;color:#cbd5e1;">NOTIFICATION</span></td></tr>
<tr><td style="padding:28px;"><p style="margin:0 0 16px;font-size:14px;">Hello {escape(safe_name)},</p>
<div style="display:inline-block;margin-bottom:12px;padding:5px 9px;border-radius:20px;background:#eef2ff;color:#3730a3;font-size:11px;font-weight:700;letter-spacing:.04em;">{category_label}</div>
<h1 style="margin:0 0 12px;font-size:22px;line-height:1.35;color:#111827;">{escape(title)}</h1>
<p style="margin:0 0 20px;font-size:14px;line-height:1.65;color:#475569;">{escape(message)}</p>
{('<table role="presentation" cellpadding="0" cellspacing="0" border="0" width="100%" style="border:1px solid #e8edf3;border-radius:8px;border-collapse:separate;border-spacing:0;overflow:hidden;">' + details_html + '</table>') if details_html else ''}
<p style="margin:22px 0 0;font-size:13px;line-height:1.6;color:#64748b;">Please sign in to IOFT CRM to review the record and take any required action.</p></td></tr>
<tr><td style="padding:16px 28px;background:#f8fafc;border-top:1px solid #e8edf3;color:#64748b;font-size:12px;">This is an automated notification from IOFT CRM. Please do not reply to this email.</td></tr>
</table></body></html>"""
        return "\n".join(text_lines), html_body

    @staticmethod
    def queue_direct_email(
        db: Session,
        *,
        recipient_email: str,
        recipient_name: str,
        title: str,
        message: str,
        category: str,
        details: dict | None = None,
    ) -> None:
        """Queue a notification email for a contact without a CRM login."""
        if not recipient_email:
            return
        text_body, html_body = NotificationService._email_content(
            recipient_name=recipient_name,
            title=title,
            message=message,
            category=category,
            details=details,
        )
        enqueue_email(
            db,
            recipient=recipient_email,
            subject=f"IOFT CRM | {title}",
            body=text_body,
            html_body=html_body,
        )

    @staticmethod
    def create_notification(
        db: Session, *, recipient_user_id: int, title: str, message: str,
        category: str, related_entity_type: str | None = None,
        related_entity_id: int | None = None, dedupe_key: str | None = None,
        email_details: dict | None = None, email_subject: str | None = None,
        send_email_notification: bool = True,
    ) -> bool:
        """Create the in-app item and encrypted email in the same transaction.

        Personal preferences affect only in-app notifications; email remains
        enabled by default and is delivered asynchronously by the outbox.
        """
        in_app_enabled = NotificationService._category_enabled(db, recipient_user_id, category)
        notification_created = False
        if in_app_enabled:
            values = {
                "recipient_user_id": recipient_user_id, "title": title,
                "message": message, "category": category,
                "related_entity_type": related_entity_type,
                "related_entity_id": related_entity_id, "dedupe_key": dedupe_key,
            }
            if dedupe_key is None:
                db.add(Notification(**values))
                db.flush()
                notification_created = True
            else:
                dialect = db.get_bind().dialect.name
                if dialect == "postgresql":
                    from sqlalchemy.dialects.postgresql import insert
                elif dialect == "sqlite":
                    from sqlalchemy.dialects.sqlite import insert
                else:
                    exists = db.execute(select(Notification.id).where(Notification.dedupe_key == dedupe_key)).first()
                    if not exists:
                        db.add(Notification(**values))
                        db.flush()
                        notification_created = True
                if dialect in {"postgresql", "sqlite"}:
                    statement = insert(Notification).values(**values).on_conflict_do_nothing(
                        index_elements=[Notification.dedupe_key]
                    ).returning(Notification.id)
                    notification_created = db.execute(statement).scalar_one_or_none() is not None

        # Duplicate in-app events do not create duplicate emails. If in-app is
        # disabled, email remains independent and is still queued.
        if send_email_notification and (notification_created or not in_app_enabled):
            recipient = db.query(User).filter(
                User.id == recipient_user_id, User.is_active.is_(True)
            ).first()
            if recipient is not None and recipient.email:
                text_body, html_body = NotificationService._email_content(
                    recipient_name=recipient.full_name, title=title,
                    message=message, category=category, details=email_details,
                )
                enqueue_email(
                    db, recipient=recipient.email,
                    subject=email_subject or f"IOFT CRM | {title}",
                    body=text_body, html_body=html_body,
                )
        return notification_created

    @staticmethod
    def list_notifications(db: Session, recipient_user_id: int, *, skip: int = 0, limit: int = 20):
        query = db.query(Notification).filter(
            Notification.recipient_user_id == recipient_user_id,
            Notification.status == "ACTIVE",
        )
        total = query.count()
        notifications = query.order_by(
            Notification.created_at.desc(), Notification.id.desc()
        ).offset(skip).limit(limit).all()
        return notifications, total

    @staticmethod
    def unread_count(db: Session, recipient_user_id: int) -> int:
        return db.query(Notification).filter(
            Notification.recipient_user_id == recipient_user_id,
            Notification.status == "ACTIVE",
            Notification.is_read.is_(False),
        ).count()

    @staticmethod
    def _get_active_notification(db: Session, notification_id: int, recipient_user_id: int) -> Notification:
        notification = db.query(Notification).filter(
            Notification.id == notification_id,
            Notification.recipient_user_id == recipient_user_id,
            Notification.status == "ACTIVE",
        ).first()
        if notification is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")
        return notification

    @classmethod
    def mark_read(cls, db: Session, notification_id: int, recipient_user_id: int) -> Notification:
        notification = cls._get_active_notification(db, notification_id, recipient_user_id)
        if not notification.is_read:
            notification.is_read = True
            notification.read_at = datetime.now(timezone.utc)
            db.commit()
            db.refresh(notification)
        return notification

    @classmethod
    def mark_unread(cls, db: Session, notification_id: int, recipient_user_id: int) -> Notification:
        notification = cls._get_active_notification(db, notification_id, recipient_user_id)
        if notification.is_read:
            notification.is_read = False
            notification.read_at = None
            db.commit()
            db.refresh(notification)
        return notification

    @staticmethod
    def mark_all_read(db: Session, recipient_user_id: int) -> int:
        updated_count = db.query(Notification).filter(
            Notification.recipient_user_id == recipient_user_id,
            Notification.status == "ACTIVE",
            Notification.is_read.is_(False),
        ).update(
            {Notification.is_read: True, Notification.read_at: datetime.now(timezone.utc)},
            synchronize_session=False,
        )
        db.commit()
        return updated_count

    @classmethod
    def clear(cls, db: Session, notification_id: int, recipient_user_id: int) -> None:
        notification = cls._get_active_notification(db, notification_id, recipient_user_id)
        notification.status = "CLEARED"
        db.commit()


notification_service = NotificationService()
