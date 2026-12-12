"""expand institution management

Revision ID: f16f2122501c
Revises: c088e919ccef
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f16f2122501c"
down_revision: Union[str, Sequence[str], None] = "c088e919ccef"
branch_labels = None
depends_on = None


def upgrade() -> None:

    # 1. Create college details
    op.create_table(
        "college_details",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("institution_id", sa.Integer(), nullable=False),
        sa.Column("college_type", sa.String(100)),
        sa.Column("affiliated_university", sa.String(255)),
        sa.Column("accreditation", sa.String(150)),
        sa.Column("departments", sa.JSON()),
        sa.Column("courses", sa.JSON()),
        sa.Column("student_strength", sa.Integer()),
        sa.Column("notes", sa.String(2000)),
        sa.CheckConstraint(
            "student_strength IS NULL OR student_strength >= 0",
            name="check_college_student_strength",
        ),
        sa.ForeignKeyConstraint(
            ["institution_id"],
            ["institutions.id"],
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint(
            "institution_id",
            name="uq_college_details_institution",
        ),
    )

    op.create_index(
        "ix_college_details_id",
        "college_details",
        ["id"],
    )
    op.create_index(
        "ix_college_details_institution_id",
        "college_details",
        ["institution_id"],
    )

    # 2. Create school details
    op.create_table(
        "school_details",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("institution_id", sa.Integer(), nullable=False),
        sa.Column("school_type", sa.String(100)),
        sa.Column("education_board", sa.String(150)),
        sa.Column("medium_of_instruction", sa.String(100)),
        sa.Column("grades", sa.JSON()),
        sa.Column("student_strength", sa.Integer()),
        sa.Column("academic_year", sa.String(30)),
        sa.Column("facilities", sa.JSON()),
        sa.Column("notes", sa.String(2000)),
        sa.CheckConstraint(
            "student_strength IS NULL OR student_strength >= 0",
            name="check_school_student_strength",
        ),
        sa.ForeignKeyConstraint(
            ["institution_id"],
            ["institutions.id"],
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint(
            "institution_id",
            name="uq_school_details_institution",
        ),
    )

    op.create_index(
        "ix_school_details_id",
        "school_details",
        ["id"],
    )
    op.create_index(
        "ix_school_details_institution_id",
        "school_details",
        ["institution_id"],
    )

    # 3. Add common institution fields
    op.add_column(
        "institutions",
        sa.Column("official_name", sa.String(255)),
    )
    op.add_column(
        "institutions",
        sa.Column("website", sa.String(255)),
    )
    op.add_column(
        "institutions",
        sa.Column("official_email", sa.String(255)),
    )
    op.add_column(
        "institutions",
        sa.Column("phone", sa.String(20)),
    )
    op.add_column(
        "institutions",
        sa.Column("alternate_phone", sa.String(20)),
    )
    op.add_column(
        "institutions",
        sa.Column("country", sa.String(100)),
    )
    op.add_column(
        "institutions",
        sa.Column("district", sa.String(100)),
    )
    op.add_column(
        "institutions",
        sa.Column("locality", sa.String(150)),
    )
    op.add_column(
        "institutions",
        sa.Column("source", sa.String(100)),
    )
    op.add_column(
        "institutions",
        sa.Column("assigned_employee_id", sa.Integer()),
    )

    # Add status as nullable initially
    op.add_column(
        "institutions",
        sa.Column("status", sa.String(20), nullable=True),
    )

    op.add_column(
        "institutions",
        sa.Column("notes", sa.Text()),
    )
    op.add_column(
        "institutions",
        sa.Column("archived_at", sa.DateTime(timezone=True)),
    )
    op.add_column(
        "institutions",
        sa.Column("created_by_id", sa.Integer()),
    )
    op.add_column(
        "institutions",
        sa.Column("updated_by_id", sa.Integer()),
    )

    # 4. Preserve existing institution data
    op.execute("""
        UPDATE institutions
        SET status = CASE
            WHEN is_active = TRUE THEN 'ACTIVE'
            ELSE 'INACTIVE'
        END
        WHERE status IS NULL
    """)

    op.execute("""
        UPDATE institutions
        SET country = 'India'
        WHERE country IS NULL
    """)

    # Status is now safe to make mandatory
    op.alter_column(
        "institutions",
        "status",
        existing_type=sa.String(20),
        nullable=False,
    )

    # 5. Expand address length
    op.alter_column(
        "institutions",
        "address",
        existing_type=sa.VARCHAR(500),
        type_=sa.String(1000),
        existing_nullable=True,
    )

    # 6. Add indexes
    op.create_index(
        "ix_institutions_assigned_employee_id",
        "institutions",
        ["assigned_employee_id"],
    )
    op.create_index(
        "ix_institutions_city",
        "institutions",
        ["city"],
    )
    op.create_index(
        "ix_institutions_district",
        "institutions",
        ["district"],
    )
    op.create_index(
        "ix_institutions_is_active",
        "institutions",
        ["is_active"],
    )
    op.create_index(
        "ix_institutions_official_email",
        "institutions",
        ["official_email"],
    )
    op.create_index(
        "ix_institutions_state",
        "institutions",
        ["state"],
    )
    op.create_index(
        "ix_institutions_status",
        "institutions",
        ["status"],
    )

    # 7. Add named foreign keys
    op.create_foreign_key(
        "fk_institutions_assigned_employee_id_users",
        "institutions",
        "users",
        ["assigned_employee_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.create_foreign_key(
        "fk_institutions_created_by_id_users",
        "institutions",
        "users",
        ["created_by_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.create_foreign_key(
        "fk_institutions_updated_by_id_users",
        "institutions",
        "users",
        ["updated_by_id"],
        ["id"],
        ondelete="SET NULL",
    )

    # 8. Validate institution status
    op.create_check_constraint(
        "check_institution_status",
        "institutions",
        "status IN ('ACTIVE', 'INACTIVE', 'PROSPECT', 'ARCHIVED')",
    )


def downgrade() -> None:

    op.drop_constraint(
        "check_institution_status",
        "institutions",
        type_="check",
    )

    op.drop_constraint(
        "fk_institutions_updated_by_id_users",
        "institutions",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_institutions_created_by_id_users",
        "institutions",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_institutions_assigned_employee_id_users",
        "institutions",
        type_="foreignkey",
    )

    for index in [
        "ix_institutions_status",
        "ix_institutions_state",
        "ix_institutions_official_email",
        "ix_institutions_is_active",
        "ix_institutions_district",
        "ix_institutions_city",
        "ix_institutions_assigned_employee_id",
    ]:
        op.drop_index(index, table_name="institutions")

    op.alter_column(
        "institutions",
        "address",
        existing_type=sa.String(1000),
        type_=sa.VARCHAR(500),
        existing_nullable=True,
    )

    for column in [
        "updated_by_id",
        "created_by_id",
        "archived_at",
        "notes",
        "status",
        "assigned_employee_id",
        "source",
        "locality",
        "district",
        "country",
        "alternate_phone",
        "phone",
        "official_email",
        "website",
        "official_name",
    ]:
        op.drop_column("institutions", column)

    op.drop_index(
        "ix_school_details_institution_id",
        table_name="school_details",
    )
    op.drop_index(
        "ix_school_details_id",
        table_name="school_details",
    )
    op.drop_table("school_details")

    op.drop_index(
        "ix_college_details_institution_id",
        table_name="college_details",
    )
    op.drop_index(
        "ix_college_details_id",
        table_name="college_details",
    )
    op.drop_table("college_details")