"""SQLAlchemy database connection and session management."""

import os
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker


HERE = os.path.dirname(os.path.abspath(__file__))
ENV_FILE = os.path.join(HERE, ".env")
DEFAULT_DB_URL = f"sqlite:///{os.path.join(HERE, 'pharmacy_inventory.db')}"


def _load_env_file(path=ENV_FILE):
    """Load key=value pairs from .env into os.environ if not already set."""
    if not os.path.exists(path):
        return
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""


class DatabaseManager:
    """Manages SQLAlchemy engine, schema initialization, and sessions."""

    def __init__(self, database_url=None):
        _load_env_file()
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
