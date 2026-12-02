"""create cycle and journal tables"""

import sqlalchemy as sa

from alembic import op

revision = "20260810_0003"
down_revision = "20260810_0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "cycles",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_cycles_user_id", "cycles", ["user_id"])
    op.create_table(
        "daily_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("log_date", sa.Date(), nullable=False),
        sa.Column("flow", sa.String(length=16)),
        sa.Column("mood", sa.String(length=32)),
        sa.Column("water_ml", sa.Integer()),
        sa.Column("sleep_minutes", sa.Integer()),
        sa.Column("exercise_minutes", sa.Integer()),
        sa.Column("note", sa.Text()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "log_date", name="uq_daily_logs_user_date"),
    )
    op.create_index("ix_daily_logs_user_id", "daily_logs", ["user_id"])
    op.create_table(
        "symptom_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("daily_log_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("severity", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["daily_log_id"], ["daily_logs.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_symptom_logs_daily_log_id", "symptom_logs", ["daily_log_id"])


def downgrade() -> None:
    op.drop_table("symptom_logs")
    op.drop_table("daily_logs")
    op.drop_table("cycles")
