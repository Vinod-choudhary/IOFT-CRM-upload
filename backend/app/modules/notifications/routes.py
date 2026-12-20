from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, require_roles
from app.database.models import User
from app.modules.notifications.schemas import (
    MarkAllNotificationsReadResponse,
    NotificationListResponse,
    NotificationResponse,
    UnreadNotificationCountResponse,
)
from app.modules.notifications.service import notification_service
from app.modules.notifications.preferences_schemas import (
    NotificationPreferencesResponse,
    NotificationPreferencesUpdate,
)


router = APIRouter(
    prefix="/notifications",
    tags=["Notifications"],
)

NOTIFICATION_ROLES = (
    "ADMIN",
    "MANAGEMENT",
    "REGIONAL_MANAGER",
    "EMPLOYEE",
    "TRAINER_COORDINATOR",
    "TRAINER",
)


@router.get(
    "/",
    response_model=NotificationListResponse,
    summary="Get current user's notifications",
)
def get_notifications(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(*NOTIFICATION_ROLES)
    ),
):
    notifications, total = notification_service.list_notifications(
        db,
        current_user.id,
        skip=skip,
        limit=limit,
    )
    return {
        "total": total,
        "skip": skip,
        "limit": limit,
        "notifications": notifications,
    }


@router.get(
    "/unread-count",
    response_model=UnreadNotificationCountResponse,
    summary="Get current user's unread notification count",
)
def get_unread_notification_count(
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(*NOTIFICATION_ROLES)
    ),
):
    return {
        "unread_count": notification_service.unread_count(
            db,
            current_user.id,
        )
    }


@router.get(
    "/preferences",
    response_model=NotificationPreferencesResponse,
    summary="Get current user's notification preferences",
)
def get_notification_preferences(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*NOTIFICATION_ROLES)),
):
    return {"preferences": notification_service.get_preferences(db, current_user.id)}


@router.put(
    "/preferences",
    response_model=NotificationPreferencesResponse,
    summary="Update current user's in-app notification preferences",
)
def update_notification_preferences(
    payload: NotificationPreferencesUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*NOTIFICATION_ROLES)),
):
    return {
        "preferences": notification_service.update_preferences(
            db, current_user.id, payload.preferences
        )
    }


@router.patch(
    "/read-all",
    response_model=MarkAllNotificationsReadResponse,
    summary="Mark all current user's notifications as read",
)
def mark_all_notifications_read(
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(*NOTIFICATION_ROLES)
    ),
):
    return {
        "updated_count": notification_service.mark_all_read(
            db,
            current_user.id,
        )
    }


@router.patch(
    "/{notification_id}/read",
    response_model=NotificationResponse,
    summary="Mark a notification as read",
)
def mark_notification_read(
    notification_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(*NOTIFICATION_ROLES)
    ),
):
    return notification_service.mark_read(
        db,
        notification_id,
        current_user.id,
    )


@router.patch(
    "/{notification_id}/unread",
    response_model=NotificationResponse,
    summary="Mark a notification as unread",
)
def mark_notification_unread(
    notification_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(*NOTIFICATION_ROLES)
    ),
):
    return notification_service.mark_unread(
        db,
        notification_id,
        current_user.id,
    )


@router.delete(
    "/{notification_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Clear a notification from the current user's view",
)
def clear_notification(
    notification_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(*NOTIFICATION_ROLES)
    ),
):
    notification_service.clear(
        db,
        notification_id,
        current_user.id,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
