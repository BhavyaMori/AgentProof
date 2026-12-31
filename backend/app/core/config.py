"""Application settings loaded from environment variables via pydantic-settings."""

import os
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_BACKEND_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"
_ROOT_ENV_FILE = Path(__file__).resolve().parents[3] / ".env"


def _load_dotenv_into_environ(*env_files: Path) -> None:
    """Populate os.environ from .env files without overriding existing shell vars.

    pydantic-settings reads .env into Settings fields only; LLM provider adapters
    look up user-configured API keys via os.getenv(model.api_key_env_var).
    """
    for env_path in env_files:
        if not env_path.is_file():
            continue
        try:
            content = env_path.read_text(encoding="utf-8")
        except OSError:
            continue
        for raw_line in content.splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            if line.startswith("export "):
                line = line[len("export ") :].strip()
            key, _, value = line.partition("=")
            key = key.strip()
            if not key:
                continue
            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
                value = value[1:-1]
            os.environ.setdefault(key, value)


_load_dotenv_into_environ(_BACKEND_ENV_FILE, _ROOT_ENV_FILE)


class Settings(BaseSettings):
    """Typed runtime configuration for the AgentProof backend."""

    model_config = SettingsConfigDict(
        env_file=(_ROOT_ENV_FILE, _BACKEND_ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "AgentProof"
    app_version: str = "0.1.0"
    environment: str = "development"
    debug: bool = True
    api_v1_prefix: str = "/api/v1"
    log_level: str = "INFO"
    secret_key: str = "change-me-to-a-long-random-secret"

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    database_url: str = (
        "postgresql+asyncpg://agentproof:agentproof_dev_password@localhost:5432/agentproof"
    )
    sync_database_url: str | None = None
    db_echo: bool = False

    upload_dir: str = "./data/uploads"
    reports_dir: str = "./data/reports"
    max_upload_size_mb: int = 25

    @property
    def cors_origins_list(self) -> list[str]:
        """Return configured CORS origins as a trimmed list."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def max_upload_size_bytes(self) -> int:
        """Return maximum allowed upload size in bytes."""
        return self.max_upload_size_mb * 1024 * 1024


settings = Settings()
