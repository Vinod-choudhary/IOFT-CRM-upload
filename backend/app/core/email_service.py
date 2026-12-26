import smtplib
import ssl

from email.message import EmailMessage
from email.utils import formataddr

from app.core.config import settings


def send_email(
    recipient: str,
    subject: str,
    body: str,
    html_body: str | None = None,
) -> None:
    """
    Send an email using the configured SMTP provider.
    """

    sender_email = settings.SMTP_FROM_EMAIL or settings.SMTP_USERNAME
    if not settings.SMTP_HOST:
        raise RuntimeError("SMTP host is not configured.")
    if not settings.SMTP_USERNAME:
        raise RuntimeError("SMTP username is not configured.")
    if not settings.SMTP_PASSWORD:
        raise RuntimeError("SMTP password is not configured.")
    if not sender_email:
        raise RuntimeError("SMTP sender email is not configured.")

    message = EmailMessage()

    message["Subject"] = subject
    message["From"] = formataddr(
        (
            settings.SMTP_FROM_NAME,
            sender_email,
        )
    )
    message["To"] = recipient

    message.set_content(body)

    if html_body:
        message.add_alternative(html_body, subtype="html")

    context = ssl.create_default_context()

    with smtplib.SMTP(
        settings.SMTP_HOST,
        settings.SMTP_PORT,
        timeout=settings.SMTP_TIMEOUT,
    ) as server:

        if settings.SMTP_USE_TLS:
            server.starttls(context=context)

        server.login(
            settings.SMTP_USERNAME,
            settings.SMTP_PASSWORD,
        )

        server.send_message(message)


def send_trainer_email_otp(
    recipient: str,
    otp: str,
    expiry_minutes: int = 10,
) -> None:
    """
    Send an email verification OTP to a trainer.
    """

    subject = "IOFT CRM - Email Verification"

    body = f"""
Hello,

A request has been made to verify your email address
for your IOFT CRM trainer profile.

Your verification code is:

{otp}

This code expires in {expiry_minutes} minutes.

If you did not request this verification, please ignore this email.

Regards,
IOFT CRM Team
"""

    send_email(
        recipient=recipient,
        subject=subject,
        body=body,
    )