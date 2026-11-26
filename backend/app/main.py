
import os
import builtins
import typing
builtins.Optional = typing.Optional

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.v1 import api_v1_router
from app.core.config import get_settings

settings = get_settings()

app = FastAPI(
    title="Enterprise AI Operations Copilot",
    description="Enterprise AI-powered operations and employee management platform",
    version="1.0.0"
)

# Configure Cross-Origin Resource Sharing (CORS)
# Strictly uses explicit origins from ALLOWED_ORIGINS (no wildcard '*' with credentials)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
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
