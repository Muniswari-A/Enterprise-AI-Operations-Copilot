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
