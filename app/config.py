from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./dev.db"
    turso_auth_token: str | None = None
    app_password: str = "change-me"
    secret_key: str = "dev-secret-change-me"
    token_max_age_days: int = 30
    # Comma-separated list of web origins allowed to call the API (mobile apps ignore CORS).
    allowed_origins: str = "http://localhost:5173"
    mcp_api_key: str = "my-api-key"

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
