import logging
from datetime import datetime
from pathlib import Path

from sqlalchemy import create_engine, event, inspect
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from . import config

log = logging.getLogger("civic")

_sqlite = config.DATABASE_URL.startswith("sqlite")
engine = create_engine(
    config.DATABASE_URL,
    connect_args={"check_same_thread": False, "timeout": 30} if _sqlite else {},
    pool_pre_ping=True,
)

if _sqlite:
    @event.listens_for(engine, "connect")
    def _pragmas(connection, _record):
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA journal_mode=WAL")

Session = sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def prepare() -> None:
    """Create the tables. A database from before authorities had an area is set aside, not deleted."""
    with engine.connect() as connection:
        found = inspect(connection)
        old = found.has_table("users") and "latitude" not in {c["name"] for c in found.get_columns("users")}
    if old:
        if not _sqlite:
            raise SystemExit("This database is from an older version. Point DATABASE_URL to a new, empty one.")
        engine.dispose()
        path = Path(engine.url.database)
        kept = path.with_name(f"{path.stem}-old-{datetime.now():%Y%m%d-%H%M%S}{path.suffix}")
        for extra in ("", "-wal", "-shm"):
            part = Path(f"{path}{extra}")
            if part.exists():
                part.rename(f"{kept}{extra}")
        log.warning("The old database was kept as %s; a new one was started.", kept.name)
    Base.metadata.create_all(engine)


def get_db():
    with Session() as db:
        yield db
