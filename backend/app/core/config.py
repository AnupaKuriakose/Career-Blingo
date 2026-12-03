"""Application configuration module.

Reads environment variables (and `.env` files) into a typed Python object
using `pydantic-settings`, so secrets and URLs are never hardcoded in code.
"""

from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed application settings loaded from environment variables or a `.env` file."""

    # Basic API metadata shown in Swagger docs (/docs)
    app_name: str = "Career Blingo API"
    app_version: str = "0.1.0"
    api_prefix: str = "/api"

    # Default to a local SQLite file if DATABASE_URL is not set in `.env`.
    # In Docker/production, DATABASE_URL points to PostgreSQL.
    database_url: str = "sqlite:///./career_blingo.db"

    # AI extraction settings: "auto" uses an LLM if an API key is set, else local rules.
    ai_provider: str = "auto"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"

    # Controls whether forensics performs live DNS/RDAP lookups over the internet.
    enable_network_checks: bool = True
    network_timeout_seconds: float = 3.0

    # Comma-separated list of frontend origins allowed to call this API from a browser.
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Tell Pydantic where to look for the `.env` file and to ignore unknown env vars.
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # `@property` lets us access `settings.cors_origin_list` like an attribute instead of a method call.
    @property
    def cors_origin_list(self) -> list[str]:
        # Split on commas and strip spaces, skipping any empty entries.
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


# `@lru_cache` caches the return value after the first call so `.env` is only read once.
@lru_cache
def get_settings() -> Settings:
    return Settings()
