from datetime import datetime, timezone

from sqlalchemy import (
    DateTime,
    ForeignKey,
    String,
    Index,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base


class RevokedToken(Base):
    """
    Stores revoked JWT token fingerprints.

    The original JWT is never stored in the database.

    A SHA-256 hash is used to identify revoked tokens.
    """

    __tablename__ = "revoked_tokens"

    __table_args__ = (
        Index(
            "ix_revoked_tokens_user_id",
            "user_id",
        ),
        Index(
            "ix_revoked_tokens_expires_at",
            "expires_at",
        ),
    )

    id: Mapped[int] = mapped_column(
        primary_key=True,
        index=True,
    )

    token_hash: Mapped[str] = mapped_column(
        String(64),
        unique=True,
        nullable=False,
        index=True,
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )

    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    revoked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )