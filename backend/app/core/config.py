import re
from functools import lru_cache
from typing import Optional
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    PROJECT_NAME: str = "Enterprise AI Operations Copilot"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"
    ENVIRONMENT: str = "development"
    
    # Database Configuration
    DATABASE_URL: str = "sqlite:///./enterprise_ops.db"
    SQL_ECHO: bool = False

    # Server & Port Configuration
    PORT: int = 8000
    HOST: str = "0.0.0.0"

    # CORS & Frontend Origins Configuration
    # Comma-separated list of allowed frontend origins (e.g. "http://localhost:3000,https://app.vercel.app")
    ALLOWED_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000,http://localhost:5173,http://127.0.0.1:5173"
    # Optional regex for dynamic deployment preview origins (e.g. "https://my-app-[a-z0-9-]+\\.vercel\\.app")
    ALLOWED_ORIGIN_REGEX: Optional[str] = None

    # Security & JWT Configuration
    JWT_SECRET_KEY: str = "insecure-dev-secret-key-change-in-production-min-32-chars-long"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # HR Operations & Compliance Configuration
    COMPANY_TIMEZONE: str = "UTC"
    LEAVE_EXCLUDE_WEEKENDS: bool = False
    LEAVE_EXCLUDE_HOLIDAYS: bool = False

    # SMTP & Communication Configuration
    SMTP_HOST: str = "localhost"
    SMTP_PORT: int = 587
    SMTP_USER: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None
    SMTP_TLS: bool = True
    SMTP_SSL: bool = False
    EMAILS_FROM_EMAIL: str = "noreply@enterprise-copilot.local"
    EMAILS_FROM_NAME: str = "Enterprise AI Operations Copilot"
    SMTP_TEST_MODE: bool = True  # Development mode: simulates delivery, prevents network calls
    
    # AI & LLM Operations Configuration
    AI_PROVIDER: str = "mock"  # "ollama", "openai", "mock"
    AI_MODEL_NAME: str = "llama3.2"
    AI_TEMPERATURE: float = 0.3
    AI_MAX_TOKENS: int = 1024
    AI_TIMEOUT_SECONDS: float = 30.0

    # Ollama Local Configuration
    OLLAMA_BASE_URL: str = "http://localhost:11434"

    # OpenAI-Compatible Configuration (OpenAI, Groq, vLLM, DeepSeek, LocalAI)
    OPENAI_API_KEY: Optional[str] = None
    OPENAI_BASE_URL: str = "https://api.openai.com/v1"

    # Optional PostgreSQL connection parameters for production readiness
    POSTGRES_SERVER: Optional[str] = None
    POSTGRES_PORT: Optional[int] = 5432
    POSTGRES_USER: Optional[str] = None
    POSTGRES_PASSWORD: Optional[str] = None
    POSTGRES_DB: Optional[str] = None

    @property
    def cors_origins(self) -> list[str]:
        """
        Parses ALLOWED_ORIGINS into a clean list of allowed CORS origins.
        Strips whitespace, accidental quotes/brackets, trailing slashes, and excludes
        unrestricted '*' wildcards to ensure compliance with allow_credentials=True.
        """
        if not self.ALLOWED_ORIGINS:
            return ["http://localhost:3000", "http://127.0.0.1:3000"]
        if isinstance(self.ALLOWED_ORIGINS, list):
            raw = self.ALLOWED_ORIGINS
        else:
            raw_str = self.ALLOWED_ORIGINS.strip().lstrip("[").rstrip("]")
            raw = [o.strip() for o in raw_str.split(",") if o.strip()]
        # Disallow '*' wildcard when credentials are enabled
        cleaned = []
        for origin in raw:
            normalized = str(origin).strip().strip("\"'").rstrip("/")
            if normalized and normalized != "*":
                cleaned.append(normalized)
        return cleaned or ["http://localhost:3000", "http://127.0.0.1:3000"]

    @property
    def cors_origin_regex(self) -> Optional[str]:
        """Optional regex for dynamic frontend origins (e.g. Vercel preview URLs)."""
        if not self.ALLOWED_ORIGIN_REGEX:
            return None
        cleaned = self.ALLOWED_ORIGIN_REGEX.strip().strip("\"'")
        return cleaned or None

    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.strip().lower().startswith("sqlite")

    @property
    def async_database_url(self) -> str:
        """Helper to get async driver URL for future async needs."""
        if self.DATABASE_URL.startswith("sqlite:///"):
            return self.DATABASE_URL.replace("sqlite:///", "sqlite+aiosqlite:///")
        if self.DATABASE_URL.startswith("postgresql://"):
            return self.DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://")
        return self.DATABASE_URL

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        if self.ENVIRONMENT.strip().lower() == "production":
            if len(self.JWT_SECRET_KEY) < 32 or "insecure-dev-secret-key" in self.JWT_SECRET_KEY:
                raise ValueError(
                    "Production security failure: JWT_SECRET_KEY must be a secure random key of at least 32 characters."
                )

            db_url = (self.DATABASE_URL or "").strip().strip("\"'").strip()
            if "DATABASE_URL" not in self.model_fields_set or not db_url:
                raise ValueError(
                    "Production configuration failure: DATABASE_URL must be explicitly set and non-empty when ENVIRONMENT=production."
                )
            if db_url.lower().startswith("sqlite"):
                raise ValueError(
                    "Production configuration failure: SQLite DATABASE_URL is not allowed when ENVIRONMENT=production."
                )
            if not re.match(r"^(postgres|postgresql)(\+[a-z0-9_]+)?://", db_url.lower()):
                raise ValueError(
                    "Production configuration failure: DATABASE_URL must use a PostgreSQL connection scheme in production."
                )
            self.DATABASE_URL = db_url
        return self

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=True
    )


@lru_cache()
def get_settings() -> Settings:
    return Settings()
