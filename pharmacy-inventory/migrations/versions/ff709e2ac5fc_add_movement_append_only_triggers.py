"""Add movement append only triggers

Revision ID: ff709e2ac5fc
Revises: df835837b3dc
"""

from alembic import op

revision = 'ff709e2ac5fc'
down_revision = 'df835837b3dc'
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TRIGGER prevent_movement_update
        BEFORE UPDATE ON movement
        FOR EACH ROW
        BEGIN
            SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Movement records cannot be updated';
        END
    """)

    op.execute("""
        CREATE TRIGGER prevent_movement_delete
        BEFORE DELETE ON movement
        FOR EACH ROW
        BEGIN
            SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Movement records cannot be deleted';
        END
    """)


def downgrade():
    op.execute("DROP TRIGGER IF EXISTS prevent_movement_delete")
    op.execute("DROP TRIGGER IF EXISTS prevent_movement_update")