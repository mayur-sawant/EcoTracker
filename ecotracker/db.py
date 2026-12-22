"""Database engine and session factory."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import LargeBinary, create_engine, event, inspect, text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


class Base(DeclarativeBase):
    pass


def make_engine(database_url: str) -> Engine:
    is_local_sqlite = make_url(database_url).get_backend_name() == "sqlite"
    engine = create_engine(
        database_url,
        connect_args={"check_same_thread": False} if is_local_sqlite else {},
        pool_pre_ping=not is_local_sqlite,
    )
    if is_local_sqlite:

        @event.listens_for(engine, "connect")
        def _sqlite_pragmas(dbapi_connection, _record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.close()

    return engine


def init_db(engine: Engine) -> None:
    from ecotracker import models  # noqa: F401  (registers tables)

    Base.metadata.create_all(engine)
    # create_all creates new tables but does not add columns to existing tables.
    # Add the optional image column for existing SQLite and PostgreSQL databases.
    if "image_data" not in {column["name"] for column in inspect(engine).get_columns("sightings")}:
        sql_type = LargeBinary().compile(dialect=engine.dialect)
        if engine.dialect.name == "postgresql":
            statement = f"ALTER TABLE sightings ADD COLUMN IF NOT EXISTS image_data {sql_type}"
        else:
            statement = f"ALTER TABLE sightings ADD COLUMN image_data {sql_type}"
        with engine.begin() as connection:
            connection.execute(text(statement))


def make_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, expire_on_commit=False)


@contextmanager
def session_scope(factory: sessionmaker[Session]) -> Iterator[Session]:
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
