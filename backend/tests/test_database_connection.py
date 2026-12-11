import pytest
from sqlalchemy import text
from app.core.config import Settings
from app.database.session import get_db, create_db_engine


def test_database_connection(test_db_url):
    """Test connecting to the database engine and executing a basic query."""
    engine = create_db_engine(database_url=test_db_url)
    with engine.connect() as conn:
        result = conn.execute(text("SELECT 1")).scalar()
        assert result == 1
    engine.dispose()


def test_sqlite_foreign_key_pragma_enabled(test_db_url):
    """Test that SQLite foreign key constraints are enabled via event listener."""
    engine = create_db_engine(database_url=test_db_url)
    with engine.connect() as conn:
        fk_status = conn.execute(text("PRAGMA foreign_keys")).scalar()
        assert fk_status == 1, "SQLite foreign keys must be active (PRAGMA foreign_keys = 1)"
    engine.dispose()


def test_get_db_dependency():
    """Test that the get_db dependency yields a valid session and closes it."""
    gen = get_db()
    session = next(gen)
    assert session is not None
    assert session.is_active is True
    # Generator termination triggers finally: db.close()
    try:
        next(gen)
    except StopIteration:
        pass


class TestDatabaseConfigurationHardening:
    """Verify strict PostgreSQL enforcement in production and SQLite preservation in dev/test."""

    VALID_PROD_JWT = "prod-super-secret-jwt-key-minimum-32-characters-long"

    @pytest.mark.parametrize(
        "pg_url",
        [
            "postgresql+psycopg://user:pass@ep-pooler.us-east-2.aws.neon.tech/neondb?sslmode=require",
            "postgresql://user:pass@ep-pooler.us-east-2.aws.neon.tech/neondb?sslmode=require",
            "postgres://user:pass@ep-pooler.us-east-2.aws.neon.tech/neondb?sslmode=require",
        ],
    )
    def test_production_postgresql_accepted_and_neon_compatible(self, monkeypatch, pg_url):
        """Production accepts PostgreSQL URLs, uses psycopg v3, and preserves sslmode=require."""
        monkeypatch.setenv("ENVIRONMENT", "production")
        monkeypatch.setenv("JWT_SECRET_KEY", self.VALID_PROD_JWT)
        monkeypatch.setenv("DATABASE_URL", pg_url)

        settings = Settings(_env_file=None)
        assert settings.is_sqlite is False

        engine = create_db_engine(database_url=settings.DATABASE_URL)
        try:
            assert engine.dialect.name == "postgresql"
            assert engine.dialect.driver == "psycopg"
            assert engine.url.query.get("sslmode") == "require"
        finally:
            engine.dispose()

    @pytest.mark.parametrize(
        "sqlite_url",
        [
            "sqlite:///./enterprise_ops.db",
            "sqlite:///:memory:",
            "SQLITE:///./enterprise_ops.db",
        ],
    )
    def test_production_sqlite_rejected(self, monkeypatch, sqlite_url):
        """Production must immediately reject any SQLite DATABASE_URL."""
        monkeypatch.setenv("ENVIRONMENT", "production")
        monkeypatch.setenv("JWT_SECRET_KEY", self.VALID_PROD_JWT)
        monkeypatch.setenv("DATABASE_URL", sqlite_url)

        with pytest.raises(ValueError, match="SQLite DATABASE_URL is not allowed"):
            Settings(_env_file=None)

    def test_production_missing_database_url_rejected(self, monkeypatch):
        """Production must reject missing DATABASE_URL rather than falling back to SQLite."""
        monkeypatch.setenv("ENVIRONMENT", "production")
        monkeypatch.setenv("JWT_SECRET_KEY", self.VALID_PROD_JWT)
        monkeypatch.delenv("DATABASE_URL", raising=False)

        with pytest.raises(ValueError, match="DATABASE_URL must be explicitly set"):
            Settings(_env_file=None)

    @pytest.mark.parametrize("empty_url", ["", "   "])
    def test_production_empty_database_url_rejected(self, monkeypatch, empty_url):
        """Production must reject blank/whitespace DATABASE_URL values."""
        monkeypatch.setenv("ENVIRONMENT", "production")
        monkeypatch.setenv("JWT_SECRET_KEY", self.VALID_PROD_JWT)
        monkeypatch.setenv("DATABASE_URL", empty_url)

        with pytest.raises(ValueError, match="DATABASE_URL must be explicitly set"):
            Settings(_env_file=None)

    def test_production_non_postgresql_scheme_rejected(self, monkeypatch):
        """Production must reject unsupported non-PostgreSQL schemes."""
        monkeypatch.setenv("ENVIRONMENT", "production")
        monkeypatch.setenv("JWT_SECRET_KEY", self.VALID_PROD_JWT)
        monkeypatch.setenv("DATABASE_URL", "mysql://user:pass@localhost:3306/app")

        with pytest.raises(ValueError, match="must use a PostgreSQL connection scheme"):
            Settings(_env_file=None)

    def test_development_sqlite_accepted(self, monkeypatch):
        """Local development and test environments preserve default and explicit SQLite support."""
        monkeypatch.setenv("ENVIRONMENT", "development")
        monkeypatch.delenv("DATABASE_URL", raising=False)

        default_dev = Settings(_env_file=None)
        assert default_dev.is_sqlite is True
        assert default_dev.DATABASE_URL == "sqlite:///./enterprise_ops.db"

        monkeypatch.setenv("DATABASE_URL", "sqlite:///./custom_dev.db")
        explicit_dev = Settings(_env_file=None)
        assert explicit_dev.is_sqlite is True
        assert explicit_dev.DATABASE_URL == "sqlite:///./custom_dev.db"

    def test_production_quoted_postgresql_url_stripped_and_normalized(self, monkeypatch):
        """Production strips accidental surrounding quotes and normalizes to psycopg v3."""
        monkeypatch.setenv("ENVIRONMENT", "production")
        monkeypatch.setenv("JWT_SECRET_KEY", self.VALID_PROD_JWT)
        monkeypatch.setenv(
            "DATABASE_URL",
            '"postgresql://user:pass@ep-pooler.us-east-2.aws.neon.tech/neondb?sslmode=require"',
        )

        settings = Settings(_env_file=None)
        assert not settings.DATABASE_URL.startswith('"')
        assert not settings.DATABASE_URL.endswith('"')

        engine = create_db_engine(database_url=settings.DATABASE_URL)
        try:
            assert engine.dialect.name == "postgresql"
            assert engine.dialect.driver == "psycopg"
            assert engine.pool.size() == 5
            assert engine.pool._max_overflow == 10
        finally:
            engine.dispose()

    def test_postgresql_sslmode_and_timeout_defaults(self, monkeypatch):
        """Remote PostgreSQL URLs default to sslmode=require and connect_timeout=10."""
        captured = {}

        def fake_create_engine(url, **kwargs):
            captured["url"] = url
            captured["kwargs"] = kwargs
            return object()

        monkeypatch.setattr("app.database.session.create_engine", fake_create_engine)

        create_db_engine("postgresql://user:pass@ep-pooler.us-east-2.aws.neon.tech/neondb")
        assert captured["url"].startswith("postgresql+psycopg://")
        assert captured["kwargs"]["connect_args"] == {"connect_timeout": 10, "sslmode": "require"}
        assert captured["kwargs"]["pool_pre_ping"] is True
        assert captured["kwargs"]["pool_size"] == 5
        assert captured["kwargs"]["max_overflow"] == 10

        create_db_engine("postgresql://user:pass@localhost:5432/neondb")
        assert captured["kwargs"]["connect_args"] == {"connect_timeout": 10}


def test_get_db_rolls_back_on_exception(monkeypatch):
    """Ensure get_db rolls back uncommitted work and still closes the session on exception."""
    events = []

    class DummySession:
        def rollback(self):
            events.append("rollback")

        def close(self):
            events.append("close")

    monkeypatch.setattr("app.database.session.SessionLocal", lambda: DummySession())
    gen = get_db()
    next(gen)
    with pytest.raises(RuntimeError, match="boom"):
        gen.throw(RuntimeError("boom"))

    assert events == ["rollback", "close"]


class TestNeonDynamicIPv4Resolution:
    """Verify dynamic AF_INET hostaddr injection for remote Neon hosts without pinning IPs."""

    def test_neon_do_connect_injects_dynamic_ipv4_and_preserves_host_and_params(self, monkeypatch):
        """Each new physical connection resolves AF_INET dynamically while retaining host for TLS/SNI."""
        import socket
        from sqlalchemy.engine import make_url
        from sqlalchemy.dialects.postgresql.psycopg import PGDialect_psycopg

        resolved_ips = iter(["198.51.100.10", "198.51.100.20"])
        captured_cparams = []

        def fake_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
            assert family == socket.AF_INET
            assert type == socket.SOCK_STREAM
            assert port == 5432
            assert host == "ep-example-pooler.c-8.us-east-2.aws.neon.tech"
            ip = next(resolved_ips)
            return [(socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", (ip, port))]

        def fake_dialect_connect(*cargs, **cparams):
            captured_cparams.append(dict(cparams))
            raise RuntimeError("stop-before-network")

        monkeypatch.setattr("app.database.session.socket.getaddrinfo", fake_getaddrinfo)

        url = (
            "postgresql+psycopg://neon_user:neon_pass@ep-example-pooler.c-8.us-east-2.aws.neon.tech:5432/"
            "neondb?sslmode=require&channel_binding=require"
        )
        engine = create_db_engine(database_url=url)
        monkeypatch.setattr(engine.dialect, "connect", fake_dialect_connect)
        try:
            for expected_ip in ("198.51.100.10", "198.51.100.20"):
                with pytest.raises(RuntimeError, match="stop-before-network"):
                    engine.connect()
                latest = captured_cparams[-1]
                assert latest["hostaddr"] == expected_ip
                assert latest["host"] == "ep-example-pooler.c-8.us-east-2.aws.neon.tech"
                assert latest["port"] == 5432
                assert latest["dbname"] == "neondb"
                assert latest["user"] == "neon_user"
                assert latest["password"] == "neon_pass"
                assert latest["sslmode"] == "require"
                assert latest["channel_binding"] == "require"
                assert latest["connect_timeout"] == 10
        finally:
            engine.dispose()

        # Confirm connect_args passed at engine creation does not pin a static hostaddr
        ca, cp = PGDialect_psycopg().create_connect_args(make_url(url))
        assert "hostaddr" not in cp

    def test_session_module_contains_no_hardcoded_remote_ipv4(self):
        """Verify session.py does not hardcode any non-loopback IPv4 address literals."""
        import pathlib
        import re
        import app.database.session as session_mod

        source = pathlib.Path(session_mod.__file__).read_text(encoding="utf-8")
        ip_literals = re.findall(r"\b\d{1,3}(?:\.\d{1,3}){3}\b", source)
        assert set(ip_literals) <= {"127.0.0.1"}

    def test_neon_dns_resolution_failure_raises_safe_operational_error(self, monkeypatch):
        """DNS resolution failures raise sanitized OperationalError without exposing credentials."""
        import socket
        from sqlalchemy.exc import OperationalError
        from app.main import _extract_db_error_diagnostics

        def failing_getaddrinfo(*args, **kwargs):
            raise socket.gaierror(-2, "secret_user postgresql://u:SecretPass99@ep-bad.neon.tech/neondb failed")

        monkeypatch.setattr("app.database.session.socket.getaddrinfo", failing_getaddrinfo)

        engine = create_db_engine(
            database_url="postgresql+psycopg://secret_user:SecretPass99@ep-example.us-east-2.aws.neon.tech/neondb?sslmode=require"
        )
        try:
            with pytest.raises(OperationalError) as exc_info:
                engine.connect()
            diag = _extract_db_error_diagnostics(exc_info.value)
            assert diag["category"] == "dns_or_network_failure"
            assert "secret_user" not in diag["detail"]
            assert "SecretPass99" not in diag["detail"]
            assert "ep-bad.neon.tech" not in diag["detail"]
        finally:
            engine.dispose()

        monkeypatch.setattr("app.database.session.socket.getaddrinfo", lambda *a, **kw: [])
        engine2 = create_db_engine(
            database_url="postgresql+psycopg://u:p@ep-example.us-east-2.aws.neon.tech/neondb?sslmode=require"
        )
        try:
            with pytest.raises(OperationalError) as exc_info2:
                engine2.connect()
            diag2 = _extract_db_error_diagnostics(exc_info2.value)
            assert diag2["category"] == "dns_or_network_failure"
        finally:
            engine2.dispose()

    @pytest.mark.parametrize(
        "non_neon_host",
        [None, "", "localhost", "127.0.0.1", "::1", "10.0.0.5", "postgres.internal.example.com"],
    )
    def test_sqlite_localhost_and_non_neon_hosts_unaffected(self, monkeypatch, non_neon_host, test_db_url):
        """SQLite, localhost, IP literals, and non-Neon hosts must bypass IPv4 hostaddr injection."""
        from types import SimpleNamespace
        from app.database.session import resolve_neon_ipv4_hostaddr

        called = False

        def fail_if_called(*args, **kwargs):
            nonlocal called
            called = True
            raise AssertionError("socket.getaddrinfo should not run for non-Neon hosts")

        monkeypatch.setattr("app.database.session.socket.getaddrinfo", fail_if_called)

        # Direct listener check for non-Neon PostgreSQL hosts
        cparams = {"host": non_neon_host, "port": 5432} if non_neon_host is not None else {"port": 5432}
        resolve_neon_ipv4_hostaddr(SimpleNamespace(name="postgresql"), None, [], cparams)
        assert "hostaddr" not in cparams
        assert called is False

        # SQLite listener + live connection check
        sqlite_params = {"database": "test.db"}
        resolve_neon_ipv4_hostaddr(SimpleNamespace(name="sqlite"), None, [], sqlite_params)
        assert "hostaddr" not in sqlite_params

        sqlite_engine = create_db_engine(database_url=test_db_url)
        try:
            with sqlite_engine.connect() as conn:
                assert conn.execute(text("SELECT 1")).scalar() == 1
        finally:
            sqlite_engine.dispose()
