"""profile defaults, token versioning, mood intensity, chat sources, cycle constraints"""

import sqlalchemy as sa

from alembic import op

revision = "20260812_0005"
down_revision = "20260811_0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("cycle_length_default", sa.Integer(), nullable=False, server_default="28"),
    )
    op.add_column(
        "users",
        sa.Column("period_length_default", sa.Integer(), nullable=False, server_default="5"),
    )
    op.add_column(
        "users",
        sa.Column("personalize_chat", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.add_column(
        "users", sa.Column("token_version", sa.Integer(), nullable=False, server_default="0")
    )
    op.add_column("daily_logs", sa.Column("mood_intensity", sa.SmallInteger(), nullable=True))
    op.add_column("messages", sa.Column("sources", sa.JSON(), nullable=True))
    # Titles are now encrypted at rest; a Fernet token is longer than 160 characters.
    op.alter_column(
        "conversations",
        "title",
        existing_type=sa.String(length=160),
        type_=sa.Text(),
        existing_nullable=False,
    )
    op.create_unique_constraint("uq_cycles_user_start", "cycles", ["user_id", "start_date"])
    op.create_check_constraint(
        "ck_cycles_end_after_start", "cycles", "end_date IS NULL OR end_date >= start_date"
    )


def downgrade() -> None:
    op.drop_constraint("ck_cycles_end_after_start", "cycles", type_="check")
    op.drop_constraint("uq_cycles_user_start", "cycles", type_="unique")
    op.alter_column(
        "conversations",
        "title",
        existing_type=sa.Text(),
        type_=sa.String(length=160),
        existing_nullable=False,
    )
    op.drop_column("messages", "sources")
    op.drop_column("daily_logs", "mood_intensity")
    op.drop_column("users", "token_version")
    op.drop_column("users", "personalize_chat")
    op.drop_column("users", "period_length_default")
    op.drop_column("users", "cycle_length_default")
