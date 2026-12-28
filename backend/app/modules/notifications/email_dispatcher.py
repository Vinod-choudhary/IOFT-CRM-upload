import asyncio
import logging

from datetime import datetime, timedelta, timezone

from sqlalchemy import or_

from app.database.session import SessionLocal

from app.core.email_service import send_email

from app.modules.notifications.email_outbox import EmailOutbox
from app.modules.notifications.email_outbox_service import (
    decrypt_email_body,
    decode_email_payload,
)


logger = logging.getLogger("ioft_crm.email_dispatcher")

POLL_INTERVAL_SECONDS = 5
BATCH_SIZE = 10
MAX_ATTEMPTS = 5
LEASE_SECONDS = 120
MAX_ERROR_LOG_LENGTH = 500


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def retry_delay(attempt: int) -> int:
    """Exponential retry delay, capped at one hour."""

    return min(60 * (2 ** max(attempt - 1, 0)), 3600)


def safe_error_message(exc: Exception) -> str:
    """
    Return a limited, single-line diagnostic message.

    Never log email body content, passwords or environment variables.
    """

    message = str(exc).replace("\r", " ").replace("\n", " ").strip()

    if not message:
        message = "No additional error message provided."

    return message[:MAX_ERROR_LOG_LENGTH]


def claim_emails() -> list[int]:
    """
    Atomically claim available emails.

    SKIP LOCKED allows multiple application workers
    to process different emails safely.
    """

    db = SessionLocal()

    try:
        now = utc_now()

        emails = (
            db.query(EmailOutbox)
            .filter(
                or_(
                    (
                        (EmailOutbox.status == "PENDING")
                        & (EmailOutbox.scheduled_at <= now)
                    ),
                    (
                        (EmailOutbox.status == "PROCESSING")
                        & (EmailOutbox.scheduled_at <= now)
                    ),
                )
            )
            .order_by(
                EmailOutbox.scheduled_at.asc(),
                EmailOutbox.id.asc(),
            )
            .with_for_update(skip_locked=True)
            .limit(BATCH_SIZE)
            .all()
        )

        claimed_ids = []

        for email in emails:
            email.status = "PROCESSING"
            email.scheduled_at = now + timedelta(
                seconds=LEASE_SECONDS
            )
            email.updated_at = now

            claimed_ids.append(email.id)

        db.commit()

        return claimed_ids

    except Exception:
        db.rollback()
        logger.exception("Unable to claim queued emails.")
        return []

    finally:
        db.close()


def process_email(email_id: int) -> None:
    """Send one email and update its delivery status."""

    db = SessionLocal()

    try:
        email = (
            db.query(EmailOutbox)
            .filter(
                EmailOutbox.id == email_id,
                EmailOutbox.status == "PROCESSING",
            )
            .with_for_update()
            .first()
        )

        if email is None:
            return

        recipient = email.recipient
        subject = email.subject
        encrypted_body = email.body

        db.commit()

    except Exception:
        db.rollback()
        logger.exception(
            "Unable to load email outbox record %s.",
            email_id,
        )
        return

    finally:
        db.close()

    # SMTP must not run while holding a database transaction.
    try:
        decrypted_payload = decrypt_email_body(encrypted_body)
        body, html_body = decode_email_payload(decrypted_payload)

        send_email(
            recipient=recipient,
            subject=subject,
            body=body,
            html_body=html_body,
        )

    except Exception as exc:
        error_type = type(exc).__name__
        error_message = safe_error_message(exc)

        logger.error(
            "Email delivery exception. "
            "Outbox ID: %s | Error type: %s | Details: %s",
            email_id,
            error_type,
            error_message,
        )

        db = SessionLocal()

        try:
            email = (
                db.query(EmailOutbox)
                .filter(EmailOutbox.id == email_id)
                .with_for_update()
                .first()
            )

            if email is None or email.status != "PROCESSING":
                return

            email.attempts += 1
            email.last_error = error_type
            email.updated_at = utc_now()

            if email.attempts >= MAX_ATTEMPTS:
                email.status = "FAILED"

                logger.error(
                    "Email delivery permanently failed. "
                    "Outbox ID: %s | Attempts: %s | Error type: %s",
                    email_id,
                    email.attempts,
                    error_type,
                )

            else:
                email.status = "PENDING"
                email.scheduled_at = utc_now() + timedelta(
                    seconds=retry_delay(email.attempts)
                )

                logger.warning(
                    "Email retry scheduled. "
                    "Outbox ID: %s | Attempt: %s | Error type: %s",
                    email_id,
                    email.attempts,
                    error_type,
                )

            db.commit()

        except Exception:
            db.rollback()
            logger.exception(
                "Unable to update failed email %s.",
                email_id,
            )

        finally:
            db.close()

        return

    # SMTP delivery succeeded.
    db = SessionLocal()

    try:
        email = (
            db.query(EmailOutbox)
            .filter(EmailOutbox.id == email_id)
            .with_for_update()
            .first()
        )

        if email is not None and email.status == "PROCESSING":
            email.status = "SENT"
            email.sent_at = utc_now()
            email.updated_at = utc_now()
            email.last_error = None

            db.commit()

    except Exception:
        db.rollback()

        logger.exception(
            "Email was delivered but its database status "
            "could not be updated. Outbox ID: %s",
            email_id,
        )

    finally:
        db.close()


async def run_email_dispatcher():
    """Continuously process queued outgoing emails."""

    logger.info("Email dispatcher started.")

    try:
        while True:

            email_ids = await asyncio.to_thread(claim_emails)

            for email_id in email_ids:
                await asyncio.to_thread(
                    process_email,
                    email_id,
                )

            await asyncio.sleep(POLL_INTERVAL_SECONDS)

    except asyncio.CancelledError:
        logger.info("Email dispatcher stopped.")
        raise

    except Exception:
        logger.exception("Email dispatcher encountered an error.")
        raise