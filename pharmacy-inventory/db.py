"""SQLAlchemy database connection and session management."""

import os
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker


HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DB_URL = f"sqlite:///{os.path.join(HERE, 'pharmacy_inventory.db')}"


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""


class DatabaseManager:
    """Manages SQLAlchemy engine, schema initialization, and sessions."""

    def __init__(self, database_url=None):
        self.database_url = database_url or os.environ.get("DATABASE_URL") or DEFAULT_DB_URL
        self.engine = create_engine(self.database_url, future=True)
        self.SessionLocal = sessionmaker(
            bind=self.engine,
            autoflush=False,
            autocommit=False,
            expire_on_commit=False,
        )

    def init_db(self):
        """Create all tables defined on Base.metadata."""
        import models  # noqa: F401
        Base.metadata.create_all(bind=self.engine)

    def get_session(self):
        """Return a new SQLAlchemy Session."""
        return self.SessionLocal()
