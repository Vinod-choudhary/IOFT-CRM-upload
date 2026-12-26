"""Add persistent self-service personal profile fields to users.

Revision ID: usr00120261223
Revises: 8adeee7b3dff, 9f4a2d7c1e60, agr00120261219, b3e7a91c5d20
"""
from alembic import op
import sqlalchemy as sa

revision = "usr00120261223"
down_revision = (
    "8adeee7b3dff",
    "9f4a2d7c1e60",
    "agr00120261219",
    "b3e7a91c5d20",
)
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("phone", sa.String(length=30), nullable=True))
    op.add_column("users", sa.Column("alternate_phone", sa.String(length=30), nullable=True))
    op.add_column("users", sa.Column("city", sa.String(length=100), nullable=True))
    op.add_column("users", sa.Column("state", sa.String(length=100), nullable=True))
    op.add_column("users", sa.Column("country", sa.String(length=100), nullable=True))
    op.add_column("users", sa.Column("address", sa.String(length=5000), nullable=True))

    # Preserve existing linked trainer contact details when moving the
    # shared personal profile to the users table.
    op.execute(sa.text("""
        UPDATE users AS u
        SET phone = COALESCE(u.phone, t.phone),
            alternate_phone = COALESCE(u.alternate_phone, t.alternate_phone),
            city = COALESCE(u.city, t.city),
            state = COALESCE(u.state, t.state),
            country = COALESCE(u.country, t.country),
            address = COALESCE(u.address, t.address)
        FROM trainers AS t
        WHERE t.user_id = u.id
    """))


def downgrade() -> None:
    op.drop_column("users", "address")
    op.drop_column("users", "country")
    op.drop_column("users", "state")
    op.drop_column("users", "city")
    op.drop_column("users", "alternate_phone")
    op.drop_column("users", "phone")
