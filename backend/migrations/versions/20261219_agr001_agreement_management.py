"""Add agreement templates, lifecycle, acceptance evidence and event history."""
from alembic import op
import sqlalchemy as sa

revision = "agr00120261219"
down_revision = "f16f2122501c"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "agreement_templates",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(180), nullable=False),
        sa.Column("agreement_type", sa.String(60), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_agreement_templates_name", "agreement_templates", ["name"])
    op.create_index("ix_agreement_templates_agreement_type", "agreement_templates", ["agreement_type"])
    op.create_table(
        "agreements",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("agreement_uid", sa.String(40), nullable=False, unique=True),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("agreement_type", sa.String(60), nullable=False),
        sa.Column("template_id", sa.Integer(), sa.ForeignKey("agreement_templates.id", ondelete="SET NULL")),
        sa.Column("template_version", sa.Integer()),
        sa.Column("institution_id", sa.Integer(), sa.ForeignKey("institutions.id", ondelete="SET NULL")),
        sa.Column("collaboration_type", sa.String(40)),
        sa.Column("collaboration_id", sa.Integer()),
        sa.Column("status", sa.String(30), nullable=False, server_default="DRAFT"),
        sa.Column("content_snapshot", sa.Text(), nullable=False),
        sa.Column("start_date", sa.DateTime(timezone=True)),
        sa.Column("expiry_date", sa.DateTime(timezone=True)),
        sa.Column("created_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_agreements_agreement_uid", "agreements", ["agreement_uid"])
    op.create_index("ix_agreements_agreement_type", "agreements", ["agreement_type"])
    op.create_index("ix_agreements_institution_id", "agreements", ["institution_id"])
    op.create_index("ix_agreements_status", "agreements", ["status"])
    op.create_index("ix_agreements_expiry_date", "agreements", ["expiry_date"])
    op.create_index("ix_agreements_institution_status", "agreements", ["institution_id", "status"])
    op.create_table(
        "agreement_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("agreement_id", sa.Integer(), sa.ForeignKey("agreements.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("event_type", sa.String(40), nullable=False),
        sa.Column("actor_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("details", sa.JSON()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_agreement_events_agreement_id", "agreement_events", ["agreement_id"])
    op.create_table(
        "agreement_acceptances",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("agreement_id", sa.Integer(), sa.ForeignKey("agreements.id", ondelete="RESTRICT"), nullable=False, unique=True),
        sa.Column("representative_name", sa.String(180), nullable=False),
        sa.Column("representative_email", sa.String(255), nullable=False),
        sa.Column("acceptance_method", sa.String(40), nullable=False),
        sa.Column("accepted_version", sa.String(64), nullable=False),
        sa.Column("evidence_reference", sa.String(500)),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("recorded_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
    )


def downgrade():
    op.drop_table("agreement_acceptances")
    op.drop_index("ix_agreement_events_agreement_id", table_name="agreement_events")
    op.drop_table("agreement_events")
    for name in ("ix_agreements_institution_status", "ix_agreements_expiry_date", "ix_agreements_status", "ix_agreements_institution_id", "ix_agreements_agreement_type", "ix_agreements_agreement_uid"):
        op.drop_index(name, table_name="agreements")
    op.drop_table("agreements")
    op.drop_index("ix_agreement_templates_agreement_type", table_name="agreement_templates")
    op.drop_index("ix_agreement_templates_name", table_name="agreement_templates")
    op.drop_table("agreement_templates")
