"""rename schedule times to remind_at_times

Revision ID: a1c7e4b92d10
Revises: f236e8529811
Create Date: 2026-12-01 20:08:00.000000

"""
from typing import Sequence, Union

from alembic import op


revision: str = "a1c7e4b92d10"
down_revision: Union[str, Sequence[str], None] = "f236e8529811"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


CHECK = """
(
    mode = 'at_times'
    AND remind_at_times IS NOT NULL
    AND cardinality(remind_at_times) > 0
    AND interval_minutes IS NULL
    AND window_start IS NULL
    AND window_end IS NULL
)
OR
(
    mode = 'interval'
    AND interval_minutes IS NOT NULL
    AND interval_minutes >= 15
    AND window_start IS NOT NULL
    AND window_end IS NOT NULL
    AND remind_at_times IS NULL
)
"""

OLD_CHECK = """
(
    mode = 'at_times'
    AND times IS NOT NULL
    AND cardinality(times) > 0
    AND interval_minutes IS NULL
    AND window_start IS NULL
    AND window_end IS NULL
)
OR
(
    mode = 'interval'
    AND interval_minutes IS NOT NULL
    AND interval_minutes >= 15
    AND window_start IS NOT NULL
    AND window_end IS NOT NULL
    AND times IS NULL
)
"""


def upgrade() -> None:
    op.drop_constraint("ck_schedule_mode_fields", "schedules", type_="check")
    op.alter_column("schedules", "times", new_column_name="remind_at_times")
    op.create_check_constraint("ck_schedule_mode_fields", "schedules", CHECK)


def downgrade() -> None:
    op.drop_constraint("ck_schedule_mode_fields", "schedules", type_="check")
    op.alter_column("schedules", "remind_at_times", new_column_name="times")
    op.create_check_constraint("ck_schedule_mode_fields", "schedules", OLD_CHECK)
