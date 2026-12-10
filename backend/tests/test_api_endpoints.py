from app.main import root, health_check


def _resolve_coro(coro):
    """Safely execute a coroutine without requiring heavy event loop threading."""
    try:
        coro.send(None)
    except StopIteration as e:
        return e.value
    raise RuntimeError("Expected coroutine to complete immediately")


def test_root_endpoint():
    """Verify that root endpoint returns expected metadata."""
    res = _resolve_coro(root())
    assert res["status"] == "running"
    assert res["version"] == "1.0.0"
    assert res["message"] == "Enterprise AI Operations Copilot"


def test_health_endpoint():
    """Verify that health endpoint returns healthy status."""
    res = _resolve_coro(health_check())
    assert res["status"] == "healthy"
    assert res["service"] == "enterprise-ai-operations-copilot"


def test_cors_origins_parsing_strips_quotes_slashes_and_wildcard():
    """Verify ALLOWED_ORIGINS safely handles quotes, brackets, spaces, trailing slashes, and '*'."""
    from app.core.config import Settings

    settings = Settings(
        _env_file=None,
        ALLOWED_ORIGINS='["https://app.vercel.app/", "http://localhost:3000", "*"]',
        ALLOWED_ORIGIN_REGEX='"https://preview-.*\\.vercel\\.app"',
    )
    assert settings.cors_origins == ["https://app.vercel.app", "http://localhost:3000"]
    assert settings.cors_origin_regex == r"https://preview-.*\.vercel\.app"


def test_cors_preflight_allows_configured_origin_and_blocks_unknown():
    """Verify FastAPI CORSMiddleware grants preflight for allowed origins and rejects unconfigured ones."""
    from fastapi.testclient import TestClient
    from app.main import app

    client = TestClient(app)
    allowed_res = client.options(
        "/api/v1/auth/login",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert allowed_res.status_code == 200
    assert allowed_res.headers.get("access-control-allow-origin") == "http://localhost:3000"

    blocked_res = client.options(
        "/api/v1/auth/login",
        headers={
            "Origin": "https://unconfigured-frontend.vercel.app",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert blocked_res.status_code == 400
    assert "access-control-allow-origin" not in blocked_res.headers


def test_unhandled_500_preserves_cors_headers():
    """Verify HTTP 500 responses still return Access-Control-Allow-Origin headers for allowed origins."""
    from fastapi.testclient import TestClient
    from app.main import app
    from app.database.session import get_db

    def _failing_db():
        raise RuntimeError("Simulated database failure")
        yield  # pragma: no cover

    app.dependency_overrides[get_db] = _failing_db
    try:
        client = TestClient(app, raise_server_exceptions=False)
        res = client.post(
            "/api/v1/auth/login",
            headers={"Origin": "http://localhost:3000"},
            json={"email": "test@enterprise.com", "password": "Password@123"},
        )
        assert res.status_code == 500
        assert res.json() == {"detail": "Internal server error."}
        assert res.headers.get("access-control-allow-origin") == "http://localhost:3000"
    finally:
        app.dependency_overrides.clear()


def test_database_operational_error_returns_503_with_cors_headers():
    """Verify SQLAlchemy OperationalError returns sanitized 503 JSON with CORS headers."""
    from fastapi.testclient import TestClient
    from sqlalchemy.exc import OperationalError
    from app.main import app
    from app.database.session import get_db

    def _db_operational_failure():
        raise OperationalError("SELECT 1", {}, Exception("simulated secret password authentication failed"))
        yield  # pragma: no cover

    app.dependency_overrides[get_db] = _db_operational_failure
    try:
        client = TestClient(app, raise_server_exceptions=False)
        res = client.post(
            "/api/v1/auth/login",
            headers={"Origin": "http://localhost:3000"},
            json={"email": "test@enterprise.com", "password": "Password@123"},
        )
        assert res.status_code == 503
        assert res.json() == {
            "detail": "Database service is temporarily unavailable. Please try again shortly."
        }
        assert "password" not in res.text.lower()
        assert res.headers.get("access-control-allow-origin") == "http://localhost:3000"
    finally:
        app.dependency_overrides.clear()
