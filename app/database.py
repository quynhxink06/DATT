"""
Cấu hình kết nối Database bền vững (SQLite WAL mode mặc định, hỗ trợ đổi sang PostgreSQL qua DATABASE_URL).
"""

from __future__ import annotations

import os
from collections.abc import Generator
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


def _default_database_url() -> str:
    if Path("/data").exists() and os.access("/data", os.W_OK):
        db_dir = Path("/data/app_db")
    else:
        db_dir = Path(__file__).resolve().parent.parent / "rag" / "app_db"
    db_dir.mkdir(parents=True, exist_ok=True)
    db_file = (db_dir / "rag_app.db").resolve()
    return f"sqlite:///{db_file}"


def resolve_database_url() -> str:
    raw = os.getenv("DATABASE_URL", "").strip()
    if not raw:
        return _default_database_url()
    if raw.startswith("postgres://"):
        raw = "postgresql+psycopg2://" + raw[len("postgres://") :]
    elif raw.startswith("postgresql://") and "+" not in raw.split("://", 1)[0]:
        raw = "postgresql+psycopg2://" + raw[len("postgresql://") :]
    elif raw.startswith("mysql://"):
        raw = "mysql+pymysql://" + raw[len("mysql://") :]

    if raw.startswith("mysql"):
        parsed = urlsplit(raw)
        query = parse_qsl(parsed.query, keep_blank_values=True)
        if not any(key.lower() == "charset" for key, _ in query):
            query.append(("charset", "utf8mb4"))
            raw = urlunsplit(parsed._replace(query=urlencode(query)))

    if raw.startswith("sqlite:///"):
        sqlite_path_str = raw[len("sqlite:///") :].split("?", 1)[0]
        if sqlite_path_str and sqlite_path_str != ":memory:":
            p = Path(sqlite_path_str)
            try:
                p.parent.mkdir(parents=True, exist_ok=True)
            except OSError:
                # Fallback về thư mục local nếu chạy ngoài container mà DATABASE_URL trỏ /data/...
                return _default_database_url()
    return raw


DATABASE_URL = resolve_database_url()
IS_SQLITE = DATABASE_URL.startswith("sqlite")
IS_MYSQL = DATABASE_URL.startswith("mysql")


def get_database_engine_name(url: str = DATABASE_URL) -> str:
    """Return the backend family represented by a SQLAlchemy database URL."""
    scheme = urlsplit(url).scheme.lower()
    if scheme.startswith("sqlite"):
        return "sqlite"
    if scheme.startswith("mysql"):
        return "mysql"
    if scheme.startswith("postgres"):
        return "postgresql"
    return scheme

_engine_kwargs: dict = {"pool_pre_ping": True}
if IS_SQLITE:
    _engine_kwargs["connect_args"] = {"check_same_thread": False, "timeout": 30}
if IS_MYSQL:
    _engine_kwargs["pool_recycle"] = 1800

engine = create_engine(DATABASE_URL, **_engine_kwargs)

if IS_SQLITE:

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL;")
        cursor.execute("PRAGMA synchronous=NORMAL;")
        cursor.execute("PRAGMA foreign_keys=ON;")
        cursor.execute("PRAGMA busy_timeout=5000;")
        cursor.close()


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    from app import models as _models  # noqa: F401

    Base.metadata.create_all(bind=engine)
