from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.notifications.models import Notification
from app.modules.notifications.preferences import NotificationPreference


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
    def create_notification(
        db: Session,
        *,
        recipient_user_id: int,
        title: str,
        message: str,
        category: str,
        related_entity_type: str | None = None,
        related_entity_id: int | None = None,
        dedupe_key: str | None = None,
    ) -> bool:
        if not NotificationService._category_enabled(db, recipient_user_id, category):
            return False

        values = {
            "recipient_user_id": recipient_user_id,
            "title": title,
            "message": message,
            "category": category,
            "related_entity_type": related_entity_type,
            "related_entity_id": related_entity_id,
            "dedupe_key": dedupe_key,
        }

        if dedupe_key is None:
            db.add(Notification(**values))
            db.flush()
            return True

        dialect = db.get_bind().dialect.name
        if dialect == "postgresql":
            from sqlalchemy.dialects.postgresql import insert
        elif dialect == "sqlite":
            from sqlalchemy.dialects.sqlite import insert
        else:
            exists = db.execute(
                select(Notification.id).where(Notification.dedupe_key == dedupe_key)
            ).first()
            if exists:
                return False
            db.add(Notification(**values))
            db.flush()
            return True

        statement = (
            insert(Notification)
            .values(**values)
            .on_conflict_do_nothing(index_elements=[Notification.dedupe_key])
            .returning(Notification.id)
        )
        return db.execute(statement).scalar_one_or_none() is not None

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
