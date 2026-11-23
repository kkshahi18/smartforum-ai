"""Add rich-text format marker and persistent AI request budgets."""

from alembic import op
import sqlalchemy as sa

revision = "0002_phase2"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "posts",
        sa.Column(
            "content_format", sa.String(10), nullable=False, server_default="plain"
        ),
    )
    op.create_table(
        "ai_usage",
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), primary_key=True),
        sa.Column("day", sa.String(10), nullable=False),
        sa.Column("minute", sa.String(20), nullable=False),
        sa.Column("daily_requests", sa.Integer(), nullable=False),
        sa.Column("minute_requests", sa.Integer(), nullable=False),
        sa.Column("daily_characters", sa.Integer(), nullable=False),
    )


def downgrade():
    raise RuntimeError(
        "Destructive downgrade disabled. Use a reviewed recovery plan and database backup."
    )
