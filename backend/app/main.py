
import logging
import os
import re
import builtins
import typing
builtins.Optional = typing.Optional

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError
from app.api.v1 import api_v1_router
from app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

_DB_URL_PATTERN = re.compile(
    r"(?:postgres(?:ql)?(?:\+[a-z0-9_]+)?|sqlite|mysql)://[^\s'\",;)]+",
    re.IGNORECASE,
)
_USERINFO_PATTERN = re.compile(r"[A-Za-z0-9._%+-]+:[^\s@]+@[^\s'\",;)]+")
_FOR_USER_PATTERN = re.compile(
    r'(\bfor user\s+)(["\']?)[^"\'\s,;)]+\2',
    re.IGNORECASE,
)
_ROLE_PATTERN = re.compile(
    r'(\brole\s+)(["\']?)[^"\'\s,;)]+\2',
    re.IGNORECASE,
)
_KV_SECRET_PATTERN = re.compile(
    r'\b(password|passwd|pass|pwd|secret|token|api_key|apikey|dsn|user|username)\s*=\s*(?:"[^"]*"|\'[^\']*\'|\S+)',
    re.IGNORECASE,
)
_BEARER_PATTERN = re.compile(r"\bBearer\s+[A-Za-z0-9._~+/=-]+", re.IGNORECASE)


def _sanitize_db_error_message(raw_message: str) -> str:
    """Redact URLs, credentials, usernames, and tokens from database driver errors."""
    collapsed = " ".join((raw_message or "").split())
    if not collapsed:
        return "No driver error details available."
    sanitized = _DB_URL_PATTERN.sub("[REDACTED_DB_URL]", collapsed)
    sanitized = _USERINFO_PATTERN.sub("[REDACTED_CREDENTIALS]", sanitized)
    sanitized = _KV_SECRET_PATTERN.sub(r"\1=[REDACTED]", sanitized)
    sanitized = _FOR_USER_PATTERN.sub(r'\1"[REDACTED]"', sanitized)
    sanitized = _ROLE_PATTERN.sub(r'\1"[REDACTED]"', sanitized)
    sanitized = _BEARER_PATTERN.sub("Bearer [REDACTED]", sanitized)
    return sanitized[:300]


def _classify_db_operational_error(sqlstate: str | None, raw_message: str) -> str:
    """Classify an OperationalError into an actionable failure category."""
    code = (sqlstate or "").upper()
    msg = (raw_message or "").lower()

    if (
        code in {"28P01", "28000"}
        or "password authentication failed" in msg
        or "authentication failed" in msg
        or "no pg_hba.conf entry" in msg
        or ("role " in msg and "does not exist" in msg)
    ):
        return "authentication_failure"

    if any(term in msg for term in ("ssl", "tls", "certificate", "handshake", "channel_binding")):
        return "ssl_failure"

    if code == "57014" or "timeout" in msg or "timed out" in msg:
        return "timeout"

    if any(
        term in msg
        for term in (
            "getaddrinfo",
            "could not translate host name",
            "failed to resolve host",
            "name or service not known",
            "nodename nor servname",
            "network is unreachable",
            "connection refused",
            "could not connect to server",
            "connection to server",
            "connection failed",
        )
    ):
        return "dns_or_network_failure"

    if (
        code.startswith(("08", "57P", "53", "3D"))
        or any(
            term in msg
            for term in (
                "quota",
                "suspended",
                "compute",
                "endpoint",
                "too many connections",
                "server closed the connection",
                "does not exist",
                "starting up",
            )
        )
    ):
        return "database_unavailable"

    return "database_unavailable"


def _extract_db_error_diagnostics(exc: OperationalError) -> dict[str, str]:
    """Extract sanitized driver class, cause, SQLSTATE, category, and message."""
    orig = getattr(exc, "orig", None)
    cause = getattr(orig, "__cause__", None) or getattr(exc, "__cause__", None)

    orig_class = (
        f"{type(orig).__module__}.{type(orig).__name__}"
        if orig is not None
        else "Unknown"
    )
    cause_class = (
        f"{type(cause).__module__}.{type(cause).__name__}"
        if cause is not None
        else "none"
    )
    sqlstate = (
        getattr(orig, "sqlstate", None)
        or getattr(orig, "pgcode", None)
        or (getattr(cause, "sqlstate", None) if cause is not None else None)
        or (getattr(cause, "pgcode", None) if cause is not None else None)
    )

    parts = []
    if orig is not None and str(orig):
        parts.append(str(orig))
    if cause is not None and str(cause) and str(cause) not in parts:
        parts.append(str(cause))
    raw_message = " | ".join(parts)

    return {
        "category": _classify_db_operational_error(sqlstate, raw_message),
        "orig_class": orig_class,
        "cause_class": cause_class,
        "sqlstate": str(sqlstate) if sqlstate else "none",
        "detail": _sanitize_db_error_message(raw_message),
    }


app = FastAPI(
    title="Enterprise AI Operations Copilot",
    description="Enterprise AI-powered operations and employee management platform",
    version="1.0.0"
)

# Inner exception-to-JSON middleware registered BEFORE CORSMiddleware so CORSMiddleware
# wraps it on the outside and attaches Access-Control-Allow-Origin headers even on HTTP 500/503.
@app.middleware("http")
async def catch_unhandled_exceptions_middleware(request: Request, call_next):
    try:
        return await call_next(request)
    except OperationalError as exc:
        diag = _extract_db_error_diagnostics(exc)
        logger.error(
            "Database operational error during %s %s | category=%s | orig_class=%s | cause_class=%s | sqlstate=%s | detail=%s",
            request.method,
            request.url.path,
            diag["category"],
            diag["orig_class"],
            diag["cause_class"],
            diag["sqlstate"],
            diag["detail"],
        )
        return JSONResponse(
            status_code=503,
            content={"detail": "Database service is temporarily unavailable. Please try again shortly."},
        )
    except Exception:
        logger.exception("Unhandled error during %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error."},
        )


# Configure Cross-Origin Resource Sharing (CORS)
# Strictly uses explicit origins from ALLOWED_ORIGINS (no wildcard '*' with credentials)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_origin_regex=settings.cors_origin_regex,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["*"],
)

# Register API routers
app.include_router(api_v1_router)


@app.get("/")
async def root():
    return {
        "message": "Enterprise AI Operations Copilot",
        "status": "running",
        "version": "1.0.0"
    }


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "enterprise-ai-operations-copilot"
    }


if __name__ == "__main__":
    import uvicorn
    # Dynamically bind to hosting platform's PORT environment variable (e.g. Render / Railway)
    port = int(os.environ.get("PORT", settings.PORT))
    uvicorn.run("app.main:app", host=settings.HOST, port=port, reload=settings.ENVIRONMENT == "development")
