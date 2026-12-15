
"""allow zero quantity for administration

Revision ID: d93d4d89af01
Revises: ed0031bc4fa0
"""

from alembic import op

revision = 'd93d4d89af01'
down_revision = 'ed0031bc4fa0'
branch_labels = None
depends_on = None


def upgrade():
    # Remove the old constraint that rejected all zero quantities.
    op.execute(
        "ALTER TABLE movement DROP CHECK movement_chk_2"
    )

    # Allow zero quantity only for administration movements.
    op.execute(
        """
        ALTER TABLE movement
        ADD CONSTRAINT movement_chk_2
        CHECK (type = 'administer' OR quantity <> 0)
        """
    )


def downgrade():
    # Restore the original non-zero quantity constraint.
    op.execute(
        "ALTER TABLE movement DROP CHECK movement_chk_2"
    )

    op.execute(
        """
        ALTER TABLE movement
        ADD CONSTRAINT movement_chk_2
        CHECK (quantity <> 0)
        """
    )
