"""
Application settings, loaded from environment variables.
Mirrors the original src/main/resources/application.properties (Spring Boot).
"""
import os
from urllib.parse import urlparse, quote_plus

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Server
    port: int = int(os.getenv("PORT", "8080"))

    # Database (same env var names as the Java app)
    database_url: str = os.getenv("DATABASE_URL", "postgresql://localhost:5432/flashcard")
    database_username: str = os.getenv("DATABASE_USERNAME", "postgres")
    database_password: str = os.getenv("DATABASE_PASSWORD", "postgres")
    # "require" for hosted providers (Supabase, Neon, Railway...), "disable" for local Postgres.
    # Auto-detected below if left unset.
    database_sslmode: str = os.getenv("DATABASE_SSLMODE", "")

    # JWT
    jwt_secret: str = os.getenv("JWT_SECRET", "")
    jwt_access_expiry_ms: int = int(os.getenv("JWT_ACCESS_EXPIRY_MS", "900000"))
    jwt_refresh_expiry_ms: int = int(os.getenv("JWT_REFRESH_EXPIRY_MS", "604800000"))

    # CORS
    cors_allowed_origins: str = os.getenv("CORS_ALLOWED_ORIGINS", "http://localhost:5173")

    # AI provider (Gemini)
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

    # Logging
    log_level: str = os.getenv("LOG_LEVEL", "INFO")


settings = Settings()


def build_sqlalchemy_url() -> str:
    """
    The Java app accepted a JDBC-style DATABASE_URL (jdbc:postgresql://host:port/db)
    plus separate DATABASE_USERNAME / DATABASE_PASSWORD. We accept the same three
    env vars here and assemble a SQLAlchemy connection string.
    """
    raw = settings.database_url
    if raw.startswith("jdbc:"):
        raw = raw[len("jdbc:"):]

    parsed = urlparse(raw)
    host = parsed.hostname or "localhost"
    port = parsed.port or 5432
    path = parsed.path or "/flashcard"

    user = quote_plus(settings.database_username)
    pwd = quote_plus(settings.database_password)

    sslmode = settings.database_sslmode
    if not sslmode:
        sslmode = "disable" if host in ("localhost", "127.0.0.1") else "require"

    return f"postgresql+psycopg://{user}:{pwd}@{host}:{port}{path}?sslmode={sslmode}"
