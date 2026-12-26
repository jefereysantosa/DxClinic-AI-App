"""create case tables

Revision ID: 0001
Revises:
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "cases",
        sa.Column("case_id", sa.Uuid(), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "intake",
                "review",
                "analysis",
                "question",
                "done",
                "abstained",
                "safety_exit",
                name="case_status",
            ),
            nullable=False,
        ),
        sa.Column("age", sa.Integer(), nullable=True),
        sa.Column("sex", sa.Enum("male", "female", name="sex"), nullable=True),
        sa.Column("story", sa.Text(), nullable=True),
        sa.Column("medical_history", sa.Text(), nullable=True),
        sa.Column("medications", sa.Text(), nullable=True),
        sa.Column("exam_results", sa.Text(), nullable=True),
        sa.Column("initial_diagnosis", sa.String(length=150), nullable=True),
        sa.Column("initial_diagnosis_when", sa.String(length=100), nullable=True),
        sa.Column(
            "red_flags", postgresql.JSONB(none_as_null=True, astext_type=sa.Text()), nullable=True
        ),
        sa.Column(
            "consent_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("case_id", name=op.f("pk_cases")),
    )
    op.create_table(
        "findings",
        sa.Column("finding_id", sa.Uuid(), nullable=False),
        sa.Column("case_id", sa.Uuid(), nullable=False),
        sa.Column("feature_code", sa.String(length=20), nullable=False),
        sa.Column("label", sa.String(length=150), nullable=False),
        sa.Column("value", sa.String(length=50), nullable=False),
        sa.Column("duration", sa.String(length=100), nullable=True),
        sa.Column(
            "source",
            sa.Enum("story", "checklist", "question", name="finding_source"),
            nullable=False,
        ),
        sa.Column("is_confirmed", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["case_id"],
            ["cases.case_id"],
            name=op.f("fk_findings_case_id_cases"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("finding_id", name=op.f("pk_findings")),
        sa.UniqueConstraint(
            "case_id", "feature_code", name=op.f("uq_findings_case_id_feature_code")
        ),
    )
    op.create_table(
        "questions",
        sa.Column("question_id", sa.Uuid(), nullable=False),
        sa.Column("case_id", sa.Uuid(), nullable=False),
        sa.Column("feature_code", sa.String(length=20), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("order_no", sa.Integer(), nullable=False),
        sa.Column("answer", sa.String(length=50), nullable=True),
        sa.Column("acquisition_score", sa.Numeric(precision=8, scale=5), nullable=True),
        sa.Column("answered_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["case_id"],
            ["cases.case_id"],
            name=op.f("fk_questions_case_id_cases"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("question_id", name=op.f("pk_questions")),
        sa.UniqueConstraint("case_id", "order_no", name=op.f("uq_questions_case_id_order_no")),
    )


def downgrade() -> None:
    op.drop_table("questions")
    op.drop_table("findings")
    op.drop_table("cases")
    # Tipe ENUM PostgreSQL tidak ikut terhapus bersama tabel.
    for name in ("finding_source", "sex", "case_status"):
        sa.Enum(name=name).drop(op.get_bind())
