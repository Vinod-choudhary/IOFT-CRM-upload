from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.notifications.models import Notification


class NotificationService:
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
                select(Notification.id).where(
                    Notification.dedupe_key == dedupe_key
                )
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
    def list_notifications(
        db: Session,
        recipient_user_id: int,
        *,
        skip: int = 0,
        limit: int = 20,
    ) -> tuple[list[Notification], int]:
        query = db.query(Notification).filter(
            Notification.recipient_user_id == recipient_user_id,
            Notification.status == "ACTIVE",
        )
        total = query.count()
        notifications = (
            query.order_by(
                Notification.created_at.desc(),
                Notification.id.desc(),
            )
            .offset(skip)
            .limit(limit)
            .all()
        )
        return notifications, total

    @staticmethod
    def unread_count(db: Session, recipient_user_id: int) -> int:
        return (
            db.query(Notification)
            .filter(
                Notification.recipient_user_id == recipient_user_id,
                Notification.status == "ACTIVE",
                Notification.is_read.is_(False),
            )
            .count()
        )

    @staticmethod
    def _get_active_notification(
        db: Session,
        notification_id: int,
        recipient_user_id: int,
    ) -> Notification:
        notification = (
            db.query(Notification)
            .filter(
                Notification.id == notification_id,
                Notification.recipient_user_id == recipient_user_id,
                Notification.status == "ACTIVE",
            )
            .first()
        )
        if notification is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Notification not found.",
            )
        return notification

    @classmethod
    def mark_read(
        cls,
        db: Session,
        notification_id: int,
        recipient_user_id: int,
    ) -> Notification:
        notification = cls._get_active_notification(
            db,
            notification_id,
            recipient_user_id,
        )
        if not notification.is_read:
            notification.is_read = True
            notification.read_at = datetime.now(timezone.utc)
            db.commit()
            db.refresh(notification)
        return notification

    @classmethod
    def mark_unread(
        cls,
        db: Session,
        notification_id: int,
        recipient_user_id: int,
    ) -> Notification:
        notification = cls._get_active_notification(
            db,
            notification_id,
            recipient_user_id,
        )
        if notification.is_read:
            notification.is_read = False
            notification.read_at = None
            db.commit()
            db.refresh(notification)
        return notification

    @staticmethod
    def mark_all_read(db: Session, recipient_user_id: int) -> int:
        updated_count = (
            db.query(Notification)
            .filter(
                Notification.recipient_user_id == recipient_user_id,
                Notification.status == "ACTIVE",
                Notification.is_read.is_(False),
            )
            .update(
                {
                    Notification.is_read: True,
                    Notification.read_at: datetime.now(timezone.utc),
                },
                synchronize_session=False,
            )
        )
        db.commit()
        return updated_count

    @classmethod
    def clear(
        cls,
        db: Session,
        notification_id: int,
        recipient_user_id: int,
    ) -> None:
        notification = cls._get_active_notification(
            db,
            notification_id,
            recipient_user_id,
        )
        notification.status = "CLEARED"
        db.commit()


notification_service = NotificationService()
