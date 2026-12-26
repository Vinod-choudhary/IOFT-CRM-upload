import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(PROJECT_ROOT / ".env", override=False)


def _env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _storage_default(*parts: str) -> str:
    return str(PROJECT_ROOT.joinpath(*parts))


APP_ENV = os.getenv("APP_ENV", "development").strip().lower()


class Settings:
    PROJECT_NAME: str = "IOFT CRM"
    API_VERSION: str = "1.0.0"

    APP_ENV: str = APP_ENV
    ENABLE_API_DOCS: bool = _env_bool(
        "ENABLE_API_DOCS",
        default=APP_ENV != "production",
    )

    DATABASE_URL: str = os.getenv("DATABASE_URL", "").strip()

    SECRET_KEY: str = os.getenv("SECRET_KEY", "")
    ALGORITHM: str = os.getenv("ALGORITHM", "HS256")

    CORS_ORIGINS: list[str] = [
        origin.strip().rstrip("/")
        for origin in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173",
        ).split(",")
        if origin.strip()
    ]

    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(
        os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30")
    )

    PROFILE_PHOTO_STORAGE_DIR: str = os.getenv(
        "PROFILE_PHOTO_STORAGE_DIR",
        _storage_default("backend", "private_uploads", "profile_photos"),
    )

    CRM_DOCUMENT_STORAGE_DIR: str = os.getenv(
        "CRM_DOCUMENT_STORAGE_DIR",
        _storage_default("backend", "private_uploads", "crm_documents"),
    )

    TRAINER_DOCUMENT_STORAGE_DIR: str = os.getenv(
        "TRAINER_DOCUMENT_STORAGE_DIR",
        _storage_default("backend", "private_uploads", "trainer_documents"),
    )

    PROFILE_PHOTO_MAX_SIZE_MB: int = int(
        os.getenv("PROFILE_PHOTO_MAX_SIZE_MB", "5")
    )

    SMTP_HOST: str = os.getenv("SMTP_HOST", "smtp.gmail.com")
    SMTP_PORT: int = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USERNAME: str = os.getenv("SMTP_USERNAME", "")
    SMTP_PASSWORD: str = os.getenv("SMTP_PASSWORD", "")
    SMTP_FROM_EMAIL: str = os.getenv("SMTP_FROM_EMAIL", "")
    SMTP_FROM_NAME: str = os.getenv("SMTP_FROM_NAME", "IOFT CRM")
    SMTP_USE_TLS: bool = _env_bool("SMTP_USE_TLS", True)
    SMTP_TIMEOUT: int = int(os.getenv("SMTP_TIMEOUT", "20"))
    FRONTEND_BASE_URL: str = os.getenv("FRONTEND_BASE_URL", "http://localhost:5173").strip().rstrip("/")

    # WhatsApp Business Cloud API. Keep credentials in the backend .env only.
    WHATSAPP_ENABLED: bool = _env_bool("WHATSAPP_ENABLED", False)
    WHATSAPP_API_VERSION: str = os.getenv("WHATSAPP_API_VERSION", "v27.0").strip()
    WHATSAPP_PHONE_NUMBER_ID: str = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "").strip()
    WHATSAPP_BUSINESS_ACCOUNT_ID: str = os.getenv("WHATSAPP_BUSINESS_ACCOUNT_ID", "").strip()
    WHATSAPP_ACCESS_TOKEN: str = os.getenv("WHATSAPP_ACCESS_TOKEN", "").strip()
    WHATSAPP_VERIFY_TOKEN: str = os.getenv("WHATSAPP_VERIFY_TOKEN", "").strip()
    WHATSAPP_APP_SECRET: str = os.getenv("WHATSAPP_APP_SECRET", "").strip()
    WHATSAPP_API_TIMEOUT: int = int(os.getenv("WHATSAPP_API_TIMEOUT", "20"))


settings = Settings()

if settings.APP_ENV not in {"development", "staging", "production"}:
    raise ValueError("APP_ENV must be development, staging, or production.")

if not settings.DATABASE_URL:
    raise ValueError("DATABASE_URL is missing from the root .env file.")

if not settings.SECRET_KEY:
    raise ValueError("SECRET_KEY is missing from the root .env file.")

if settings.APP_ENV == "production" and len(settings.SECRET_KEY) < 32:
    raise ValueError("Production SECRET_KEY must contain at least 32 characters.")

if settings.ACCESS_TOKEN_EXPIRE_MINUTES < 1:
    raise ValueError("ACCESS_TOKEN_EXPIRE_MINUTES must be at least 1.")

if settings.PROFILE_PHOTO_MAX_SIZE_MB < 1:
    raise ValueError("PROFILE_PHOTO_MAX_SIZE_MB must be at least 1.")

if not 1 <= settings.SMTP_PORT <= 65535:
    raise ValueError("SMTP_PORT must be between 1 and 65535.")

if settings.SMTP_TIMEOUT < 1:
    raise ValueError("SMTP_TIMEOUT must be at least 1.")

if settings.WHATSAPP_API_TIMEOUT < 1:
    raise ValueError("WHATSAPP_API_TIMEOUT must be at least 1.")
