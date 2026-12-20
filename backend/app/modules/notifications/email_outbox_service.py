from datetime import datetime, timezone
import base64
import hashlib

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from sqlalchemy.orm import Session

from app.core.config import settings
from app.modules.notifications.email_outbox import EmailOutbox


def _get_fernet() -> Fernet:
    """Derive a dedicated encryption key from SECRET_KEY."""

    secret = settings.SECRET_KEY.encode("utf-8")

    derived_key = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=b"ioft-crm-email-outbox-v1",
        info=b"email-outbox-payload-encryption",
    ).derive(secret)

    return Fernet(base64.urlsafe_b64encode(derived_key))


def encrypt_email_body(body: str) -> str:
    """Encrypt email content before database storage."""

    return _get_fernet().encrypt(
        body.encode("utf-8")
    ).decode("utf-8")


def decrypt_email_body(encrypted_body: str) -> str:
    """Decrypt email content immediately before delivery."""

    return _get_fernet().decrypt(
        encrypted_body.encode("utf-8")
    ).decode("utf-8")


def enqueue_email(
    db: Session,
    *,
    recipient: str,
    subject: str,
    body: str,
) -> EmailOutbox:
    """
    Add an encrypted email to the current database transaction.

    This function deliberately does not commit.
    """

    now = datetime.now(timezone.utc)

    email = EmailOutbox(
        recipient=recipient,
        subject=subject,
        body=encrypt_email_body(body),
        status="PENDING",
        attempts=0,
        scheduled_at=now,
        created_at=now,
        updated_at=now,
    )

    db.add(email)
    db.flush()

    return email