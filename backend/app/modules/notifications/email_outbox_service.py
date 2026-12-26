from datetime import datetime, timezone
import base64
import json

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from sqlalchemy.orm import Session

from app.core.config import settings
from app.modules.notifications.email_outbox import EmailOutbox


_PAYLOAD_PREFIX = "IOFT-CRM-EMAIL-V1\n"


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
    return _get_fernet().encrypt(body.encode("utf-8")).decode("utf-8")


def decrypt_email_body(encrypted_body: str) -> str:
    """Decrypt email content immediately before delivery."""
    return _get_fernet().decrypt(encrypted_body.encode("utf-8")).decode("utf-8")


def encode_email_payload(*, text_body: str, html_body: str | None = None) -> str:
    """Encode a versioned MIME payload; legacy encrypted text remains readable."""
    payload = json.dumps(
        {"text": text_body, "html": html_body},
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return _PAYLOAD_PREFIX + payload


def decode_email_payload(payload: str) -> tuple[str, str | None]:
    """Decode current MIME payloads and support old plain-text outbox rows."""
    if not payload.startswith(_PAYLOAD_PREFIX):
        return payload, None
    data = json.loads(payload[len(_PAYLOAD_PREFIX):])
    text_body = data.get("text")
    html_body = data.get("html")
    if not isinstance(text_body, str) or (html_body is not None and not isinstance(html_body, str)):
        raise ValueError("Invalid email outbox payload.")
    return text_body, html_body


def enqueue_email(
    db: Session,
    *,
    recipient: str,
    subject: str,
    body: str,
    html_body: str | None = None,
) -> EmailOutbox:
    """Add encrypted email content to the current transaction; does not commit."""
    now = datetime.now(timezone.utc)
    payload = encode_email_payload(text_body=body, html_body=html_body)
    email = EmailOutbox(
        recipient=recipient,
        subject=subject[:255],
        body=encrypt_email_body(payload),
        status="PENDING",
        attempts=0,
        scheduled_at=now,
        created_at=now,
        updated_at=now,
    )
    db.add(email)
    db.flush()
    return email
