"""
Database setup.

We use MySQL through Flask-SQLAlchemy and the PyMySQL driver.
The connection details live in config.py (DATABASE_URL).
"""

from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import text

db = SQLAlchemy()


# R-06 / T-07: movements and ledger rows are append-only.
# These MySQL triggers refuse any UPDATE or DELETE on those two tables,
# so even a bug in our Python code cannot change history.
# SIGNAL SQLSTATE '45000' is how MySQL raises a custom error.
APPEND_ONLY_TRIGGERS = {
    "movement_no_update": "BEFORE UPDATE ON movement",
    "movement_no_delete": "BEFORE DELETE ON movement",
    "ledger_no_update": "BEFORE UPDATE ON ledger_entry",
    "ledger_no_delete": "BEFORE DELETE ON ledger_entry",
}


def create_triggers():
    for name, when in APPEND_ONLY_TRIGGERS.items():
        db.session.execute(text(f"DROP TRIGGER IF EXISTS {name}"))
        db.session.execute(text(
            f"CREATE TRIGGER {name} {when} FOR EACH ROW "
            f"SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'rows in this table are append-only'"
        ))
    db.session.commit()


def init_db():
    """Create all tables (if missing) and the append-only triggers."""
    db.create_all()
    create_triggers()
