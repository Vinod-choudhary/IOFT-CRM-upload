"""Minimal, secure client for the official Meta WhatsApp Cloud API.

This module intentionally does not persist messages or run automatically yet.
The outbox, webhook status handling, consent controls and CRM workflows are
introduced in subsequent integration steps.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from app.core.config import settings

logger = logging.getLogger(__name__)


class WhatsAppConfigurationError(RuntimeError):
    """Raised when required Cloud API configuration is missing or invalid."""


class WhatsAppAPIError(RuntimeError):
    """Raised when Meta rejects a Cloud API request."""


@dataclass(frozen=True)
class WhatsAppSendResult:
    message_id: str | None
    recipient: str
    response: dict[str, Any]


def normalize_whatsapp_number(value: str) -> str:
    """Return an international number containing digits only.

    Callers should store numbers in E.164 form (for example +919XXXXXXXXX).
    The API payload uses the same number without the leading plus sign.
    """
    if not isinstance(value, str):
        raise ValueError("WhatsApp phone number must be text.")
    cleaned = re.sub(r"[\s().-]", "", value.strip())
    if cleaned.startswith("00"):
        cleaned = "+" + cleaned[2:]
    if not re.fullmatch(r"\+[1-9]\d{7,14}", cleaned):
        raise ValueError("Enter a valid international phone number in E.164 format.")
    return cleaned[1:]


class WhatsAppCloudAPI:
    """Sends messages through Meta's official WhatsApp Cloud API."""

    def __init__(self) -> None:
        self._access_token = settings.WHATSAPP_ACCESS_TOKEN.strip()
        self._phone_number_id = settings.WHATSAPP_PHONE_NUMBER_ID.strip()
        self._api_version = settings.WHATSAPP_API_VERSION.strip()
        self._timeout = settings.WHATSAPP_API_TIMEOUT

    @property
    def is_configured(self) -> bool:
        return bool(self._access_token and self._phone_number_id)

    def _endpoint(self) -> str:
        if not settings.WHATSAPP_ENABLED:
            raise WhatsAppConfigurationError(
                "WhatsApp sending is disabled. Set WHATSAPP_ENABLED=true only after Meta setup and approval."
            )
        if not self.is_configured:
            raise WhatsAppConfigurationError(
                "WhatsApp Cloud API is not configured. Set the backend environment credentials first."
            )
        if not re.fullmatch(r"v\d+\.0", self._api_version):
            raise WhatsAppConfigurationError("WHATSAPP_API_VERSION must look like v27.0.")
        if not self._phone_number_id.isdigit():
            raise WhatsAppConfigurationError("WHATSAPP_PHONE_NUMBER_ID must contain digits only.")
        return (
            f"https://graph.facebook.com/{self._api_version}/"
            f"{self._phone_number_id}/messages"
        )

    def _post(self, payload: dict[str, Any], recipient: str) -> WhatsAppSendResult:
        endpoint = self._endpoint()
        request = Request(
            endpoint,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self._access_token}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            method="POST",
        )
        try:
            with urlopen(request, timeout=self._timeout) as response:
                raw = response.read().decode("utf-8")
                result = json.loads(raw) if raw else {}
        except HTTPError as exc:
            # Never log request headers or access tokens.
            error_body = exc.read().decode("utf-8", errors="replace")
            logger.warning("WhatsApp API rejected a message (HTTP %s).", exc.code)
            raise WhatsAppAPIError(
                f"Meta WhatsApp API returned HTTP {exc.code}: {error_body[:1200]}"
            ) from None
        except (URLError, TimeoutError) as exc:
            logger.warning("WhatsApp API request failed: %s", type(exc).__name__)
            raise WhatsAppAPIError("Could not connect to the WhatsApp Cloud API.") from None
        except (json.JSONDecodeError, UnicodeDecodeError):
            raise WhatsAppAPIError("WhatsApp API returned an unreadable response.") from None

        messages = result.get("messages") or []
        message_id = messages[0].get("id") if messages else None
        return WhatsAppSendResult(
            message_id=message_id,
            recipient=recipient,
            response=result,
        )

    def send_text(self, recipient: str, message: str) -> WhatsAppSendResult:
        """Send free-form text; Meta only permits this inside an open 24h window."""
        to = normalize_whatsapp_number(recipient)
        text = message.strip() if isinstance(message, str) else ""
        if not text:
            raise ValueError("WhatsApp message cannot be empty.")
        if len(text) > 4096:
            raise ValueError("WhatsApp text messages cannot exceed 4096 characters.")
        return self._post(
            {
                "messaging_product": "whatsapp",
                "recipient_type": "individual",
                "to": to,
                "type": "text",
                "text": {"preview_url": False, "body": text},
            },
            recipient=to,
        )

    def send_template(
        self,
        recipient: str,
        template_name: str,
        language_code: str = "en_US",
        components: list[dict[str, Any]] | None = None,
    ) -> WhatsAppSendResult:
        """Send an approved template, required for most business-initiated messages."""
        to = normalize_whatsapp_number(recipient)
        name = template_name.strip() if isinstance(template_name, str) else ""
        language = language_code.strip() if isinstance(language_code, str) else ""
        if not re.fullmatch(r"[a-z0-9_]{1,512}", name):
            raise ValueError("Template name contains unsupported characters.")
        if not re.fullmatch(r"[a-z]{2,3}_[A-Z]{2,3}", language):
            raise ValueError("Language code must use a format such as en_US.")
        template: dict[str, Any] = {
            "name": name,
            "language": {"code": language},
        }
        if components:
            template["components"] = components
        return self._post(
            {
                "messaging_product": "whatsapp",
                "recipient_type": "individual",
                "to": to,
                "type": "template",
                "template": template,
            },
            recipient=to,
        )


whatsapp_cloud_api = WhatsAppCloudAPI()
