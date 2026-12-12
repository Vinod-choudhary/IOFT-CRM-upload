import re
from datetime import date, datetime, time, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session

from app.modules.audit.models import AuditLog


# ============================================================
# AUDIT CONFIGURATION
# ============================================================

SENSITIVE_FIELDS = {
    "password",
    "passwordhash",
    "hashedpassword",
    "currentpassword",
    "newpassword",
    "confirmpassword",
    "accesstoken",
    "refreshtoken",
    "token",
    "secret",
    "secretkey",
    "apikey",
    "authorization",
    "credentials",
    "clientsecret",
}

MAX_DEPTH = 8


def _normalized_key(key: Any) -> str:
    """Normalize snake_case, camelCase and kebab-case keys."""
    return re.sub(r"[^a-z0-9]", "", str(key).lower())


def _is_sensitive_key(key: Any) -> bool:
    normalized = _normalized_key(key)

    if normalized in SENSITIVE_FIELDS:
        return True

    # Also catch variants such as password_hash, apiKeyValue,
    # authorization_header and refresh_token_expiry.
    sensitive_fragments = (
        "password",
        "passwd",
        "token",
        "secret",
        "apikey",
        "authorization",
        "credential",
    )
    return any(fragment in normalized for fragment in sensitive_fragments)


# ============================================================
# VALUE SANITIZATION
# ============================================================

def sanitize_audit_values(values: Any, depth: int = 0) -> Any:
    """
    Convert values into JSON-compatible data and redact secrets.
    Supports nested dictionaries, lists, tuples, dates and decimals.
    """

    if depth > MAX_DEPTH:
        return "[MAX_DEPTH_REACHED]"

    if isinstance(values, dict):
        sanitized = {}
        for key, value in values.items():
            key_string = str(key)
            sanitized[key_string] = (
                "[REDACTED]"
                if _is_sensitive_key(key)
                else sanitize_audit_values(value, depth + 1)
            )
        return sanitized

    if isinstance(values, (list, tuple, set)):
        return [
            sanitize_audit_values(item, depth + 1)
            for item in values
        ]

    if isinstance(values, datetime):
        return values.isoformat()

    if isinstance(values, (date, time)):
        return values.isoformat()

    if isinstance(values, Decimal):
        return float(values)

    if isinstance(values, (str, int, float, bool)) or values is None:
        return values

    return str(values)


# ============================================================
# AUDIT SERVICE
# ============================================================

class AuditService:
    """Centralized service for recording and retrieving audit activity."""

    @staticmethod
    def create_log(
        db: Session,
        *,
        action: str,
        module_name: str,
        entity_type: str,
        entity_id: int | str | None = None,
        actor_id: int | None = None,
        description: str | None = None,
        old_values: dict | None = None,
        new_values: dict | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
        commit: bool = True,
    ) -> AuditLog:
        if not action or not module_name or not entity_type:
            raise ValueError(
                "Action, module name and entity type are required."
            )

        audit_record = AuditLog(
            actor_id=actor_id,
            action=action.strip().upper(),
            module_name=module_name.strip(),
            entity_type=entity_type.strip(),
            entity_id=str(entity_id) if entity_id is not None else None,
            description=description,
            old_values=sanitize_audit_values(old_values),
            new_values=sanitize_audit_values(new_values),
            ip_address=ip_address,
            user_agent=user_agent[:500] if user_agent else None,
            created_at=datetime.now(timezone.utc),
        )

        db.add(audit_record)

        if commit:
            try:
                # This commits the whole current SQLAlchemy transaction.
                # Use commit=False inside business workflows so the audit
                # entry is committed atomically with the business change.
                db.commit()
                db.refresh(audit_record)
            except Exception:
                db.rollback()
                raise
        else:
            # Flush assigns generated IDs without committing the transaction.
            db.flush()

        return audit_record

    @staticmethod
    def get_log(db: Session, audit_id: int) -> AuditLog | None:
        return (
            db.query(AuditLog)
            .filter(AuditLog.id == audit_id)
            .first()
        )

    @staticmethod
    def list_logs(
        db: Session,
        *,
        skip: int = 0,
        limit: int = 50,
        actor_id: int | None = None,
        action: str | None = None,
        module_name: str | None = None,
        entity_type: str | None = None,
        entity_id: int | str | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
    ) -> tuple[list[AuditLog], int]:
        if skip < 0:
            raise ValueError("skip cannot be negative.")
        if limit < 1 or limit > 500:
            raise ValueError("limit must be between 1 and 500.")
        if start_date and end_date and start_date > end_date:
            raise ValueError("start_date cannot be later than end_date.")

        query = db.query(AuditLog)

        if actor_id is not None:
            query = query.filter(AuditLog.actor_id == actor_id)

        if action:
            query = query.filter(AuditLog.action == action.strip().upper())

        if module_name:
            query = query.filter(
                AuditLog.module_name.ilike(f"%{module_name.strip()}%")
            )

        if entity_type:
            query = query.filter(
                AuditLog.entity_type.ilike(f"%{entity_type.strip()}%")
            )

        if entity_id is not None:
            query = query.filter(AuditLog.entity_id == str(entity_id))

        if start_date:
            query = query.filter(AuditLog.created_at >= start_date)

        if end_date:
            query = query.filter(AuditLog.created_at <= end_date)

        total = query.count()
        records = (
            query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )
        return records, total

    @staticmethod
    def get_user_activity(
        db: Session,
        user_id: int,
        *,
        skip: int = 0,
        limit: int = 50,
    ) -> tuple[list[AuditLog], int]:
        return AuditService.list_logs(
            db,
            actor_id=user_id,
            skip=skip,
            limit=limit,
        )

    @staticmethod
    def get_entity_history(
        db: Session,
        entity_type: str,
        entity_id: int | str,
        *,
        skip: int = 0,
        limit: int = 50,
    ) -> tuple[list[AuditLog], int]:
        return AuditService.list_logs(
            db,
            entity_type=entity_type,
            entity_id=entity_id,
            skip=skip,
            limit=limit,
        )


audit_service = AuditService()
