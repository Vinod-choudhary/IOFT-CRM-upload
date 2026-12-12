import os
from pathlib import Path

from dotenv import load_dotenv


# Load environment variables from the project root
PROJECT_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(PROJECT_ROOT / ".env")


class Settings:
    PROJECT_NAME: str = "IOFT CRM"
    API_VERSION: str = "1.0.0"

    SECRET_KEY: str = os.getenv("SECRET_KEY", "")
    ALGORITHM: str = os.getenv("ALGORITHM", "HS256")
    CORS_ORIGINS: list[str] = [
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173",
        ).split(",")
        if origin.strip()
    ]

    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(
        os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30")
    )


settings = Settings()


if not settings.SECRET_KEY:
    raise ValueError(
        "SECRET_KEY is missing. Add SECRET_KEY to the root .env file."
    )

if not settings.CORS_ORIGINS:
    raise ValueError(
        "CORS_ORIGINS must contain at least one allowed origin."
    )