"""Add Phase 5 collaboration relationships and aggregate batch counts.

Revision ID: 9f4a2d7c1e60
Revises: e300db7556af
"""
from alembic import op
import sqlalchemy as sa

revision = "9f4a2d7c1e60"
down_revision = "e300db7556af"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "school_partnership_academic_years",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("school_partnership_id", sa.Integer(), nullable=False),
        sa.Column("academic_year", sa.String(length=20), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_by_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("end_date IS NULL OR end_date >= start_date", name="check_partnership_academic_year_dates"),
        sa.ForeignKeyConstraint(["school_partnership_id"], ["school_partnerships.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.UniqueConstraint("school_partnership_id", "academic_year", name="uq_school_partnership_academic_year"),
    )
    op.create_index("ix_school_partnership_academic_years_id", "school_partnership_academic_years", ["id"], unique=False)
    op.create_index("ix_school_partnership_academic_years_school_partnership_id", "school_partnership_academic_years", ["school_partnership_id"], unique=False)

    # Preserve existing academic-year information by migrating each legacy value.
    op.execute(sa.text("""
        INSERT INTO school_partnership_academic_years
            (school_partnership_id, academic_year, start_date, end_date, is_active, created_by_id, created_at, updated_at)
        SELECT id, academic_year, start_date, end_date, is_active, created_by_id, created_at, updated_at
        FROM school_partnerships
        WHERE academic_year IS NOT NULL AND btrim(academic_year) <> ''
        ON CONFLICT (school_partnership_id, academic_year) DO NOTHING
    """))

    op.add_column("training_programs", sa.Column("school_partnership_academic_year_id", sa.Integer(), nullable=True))
    op.add_column("training_programs", sa.Column("college_engagement_id", sa.Integer(), nullable=True))
    op.create_index("ix_training_programs_school_partnership_academic_year_id", "training_programs", ["school_partnership_academic_year_id"], unique=False)
    op.create_index("ix_training_programs_college_engagement_id", "training_programs", ["college_engagement_id"], unique=False)
    op.create_foreign_key("fk_training_programs_school_partnership_academic_year", "training_programs", "school_partnership_academic_years", ["school_partnership_academic_year_id"], ["id"], ondelete="RESTRICT")
    op.create_foreign_key("fk_training_programs_college_engagement", "training_programs", "college_engagements", ["college_engagement_id"], ["id"], ondelete="RESTRICT")

    op.add_column("batches", sa.Column("expected_student_count", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("batches", sa.Column("actual_student_count", sa.Integer(), nullable=False, server_default="0"))
    op.create_check_constraint("check_batch_expected_students", "batches", "expected_student_count >= 0")
    op.create_check_constraint("check_batch_actual_students", "batches", "actual_student_count >= 0")


def downgrade() -> None:
    op.drop_constraint("check_batch_actual_students", "batches", type_="check")
    op.drop_constraint("check_batch_expected_students", "batches", type_="check")
    op.drop_column("batches", "actual_student_count")
    op.drop_column("batches", "expected_student_count")
    op.drop_constraint("fk_training_programs_college_engagement", "training_programs", type_="foreignkey")
    op.drop_constraint("fk_training_programs_school_partnership_academic_year", "training_programs", type_="foreignkey")
    op.drop_index("ix_training_programs_college_engagement_id", table_name="training_programs")
    op.drop_index("ix_training_programs_school_partnership_academic_year_id", table_name="training_programs")
    op.drop_column("training_programs", "college_engagement_id")
    op.drop_column("training_programs", "school_partnership_academic_year_id")
    op.drop_index("ix_school_partnership_academic_years_school_partnership_id", table_name="school_partnership_academic_years")
    op.drop_index("ix_school_partnership_academic_years_id", table_name="school_partnership_academic_years")
    op.drop_table("school_partnership_academic_years")
