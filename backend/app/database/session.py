import ipaddress
import socket
import sqlite3
from typing import Generator
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker, Session

from app.core.config import get_settings


def _is_remote_neon_host(host: str | None) -> bool:
    """Return True only for non-IP remote Neon PostgreSQL hostnames."""
    if not host or not isinstance(host, str):
        return False
    normalized = host.strip().rstrip(".").lower()
    if not normalized or normalized in {"localhost", "127.0.0.1", "::1"}:
        return False
    try:
        ipaddress.ip_address(normalized)
        return False
    except ValueError:
        pass
    return normalized.endswith(".neon.tech")


def _resolve_ipv4_hostaddr(host: str, port: int | str = 5432) -> str:
    """Resolve a remote hostname dynamically to an IPv4 address via AF_INET lookup."""
    try:
        port_int = int(port) if port is not None else 5432
    except (TypeError, ValueError):
        port_int = 5432

    try:
        addr_info = socket.getaddrinfo(
            host,
            port_int,
            family=socket.AF_INET,
            type=socket.SOCK_STREAM,
        )
    except OSError as exc:
        raise OperationalError(
            statement=None,
            params=None,
            orig=OSError(f"getaddrinfo failed to resolve IPv4 address for Neon host ({type(exc).__name__})."),
        ) from None

    for _, _, _, _, sockaddr in addr_info:
        if not sockaddr or not sockaddr[0]:
            continue
        candidate = sockaddr[0]
        try:
            return str(ipaddress.IPv4Address(candidate))
        except ValueError:
            continue

    raise OperationalError(
        statement=None,
        params=None,
        orig=OSError("getaddrinfo failed to find an IPv4 A-record for Neon host."),
    )


@event.listens_for(Engine, "do_connect")
def resolve_neon_ipv4_hostaddr(dialect, conn_rec, cargs, cparams):
    """Force IPv4 TCP routing via psycopg hostaddr while keeping Neon host for TLS/SNI."""
    if getattr(dialect, "name", None) != "postgresql":
        return
    host = cparams.get("host")
    if not _is_remote_neon_host(host) or cparams.get("hostaddr"):
        return
    cparams["hostaddr"] = _resolve_ipv4_hostaddr(host, cparams.get("port", 5432))


@event.listens_for(Engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    """Enable SQLite foreign key constraints on every new connection."""
    if isinstance(dbapi_connection, sqlite3.Connection):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


def create_db_engine(database_url: str | None = None, echo: bool | None = None) -> Engine:
    """Create a SQLAlchemy engine configured for SQLite or PostgreSQL."""
    settings = get_settings()
    url = (database_url or settings.DATABASE_URL).strip().strip("\"'").strip()
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql+psycopg://", 1)
    elif url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg://", 1)
    echo_setting = echo if echo is not None else settings.SQL_ECHO

    connect_args = {}
    engine_kwargs = {
        "echo": echo_setting,
    }

    if url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
        engine_kwargs["connect_args"] = connect_args
    else:
        # PostgreSQL / Neon serverless pool and SSL configurations
        parsed_url = make_url(url)
        connect_args["connect_timeout"] = 10
        if "sslmode" not in parsed_url.query and parsed_url.host not in ("localhost", "127.0.0.1", "::1", None):
            connect_args["sslmode"] = "require"
        engine_kwargs["connect_args"] = connect_args
        engine_kwargs["pool_pre_ping"] = True
        engine_kwargs["pool_recycle"] = 300
        engine_kwargs["pool_timeout"] = 30
        engine_kwargs["pool_size"] = 5
        engine_kwargs["max_overflow"] = 10

    return create_engine(url, **engine_kwargs)


# Centralized engine and session factory
engine = create_db_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    """Dependency-based database session generator for FastAPI and services."""
    db: Session = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
