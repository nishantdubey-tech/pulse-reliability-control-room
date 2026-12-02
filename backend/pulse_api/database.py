import os
from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


class Base(DeclarativeBase):
    pass


def _make_engine():
    url = os.getenv("DATABASE_URL", "sqlite:///./pulse.db")
    if url.startswith("postgres://"):
        url = "postgresql+psycopg://" + url[len("postgres://"):]
    elif url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    if os.getenv("VERCEL") and (not os.getenv("DATABASE_URL") or url.startswith("sqlite")):
        raise RuntimeError("Set DATABASE_URL to a persistent PostgreSQL connection in Vercel.")
    options = {"pool_pre_ping": True}
    if os.getenv("VERCEL"):
        # Keep warm serverless instances from reserving too many pooled connections.
        options.update(pool_size=1, max_overflow=0, pool_recycle=300)
    if url.startswith("sqlite"):
        options["connect_args"] = {"check_same_thread": False}
    return create_engine(url, **options)


engine = _make_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
