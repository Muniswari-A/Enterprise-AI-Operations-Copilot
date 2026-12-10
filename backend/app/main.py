
import logging
import os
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
        orig_name = type(exc.orig).__name__ if getattr(exc, "orig", None) is not None else "Unknown"
        logger.error(
            "Database operational error during %s %s (%s: %s)",
            request.method,
            request.url.path,
            type(exc).__name__,
            orig_name,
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
