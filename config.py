"""App settings, read from environment variables and .env (see .env.example)."""

import os
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Settings used so far; more are added as the phases need them."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    data_dir: Path = Path("data")
    db_path: Path = Path("data/invoices.db")
    upload_dir: Path = Path("data/uploads")
    max_upload_mb: int = 20
    cors_origins: list[str] = ["http://localhost:5173"]  # the Vite dev server
    max_image_side_px: int = 1600
    max_retries: int = 2  # extra extraction attempts when validation fails

    llm_provider: str = "gemini"
    llm_max_requests_per_minute: int = 10
    gemini_api_key: SecretStr = SecretStr("")
    gemini_model: str = ""

    langsmith_tracing: bool = False  # off by default: traces leave this machine
    langsmith_api_key: SecretStr = SecretStr("")
    langsmith_project: str = "invoiceflow"

    eval_fatura_count: int = 100
    eval_sroie_count: int = 50
    eval_own_count: int = 20


def enable_langsmith(s: "Settings") -> bool:
    """Copy LangSmith settings into the environment, where the langsmith client reads them."""
    if not (s.langsmith_tracing and s.langsmith_api_key.get_secret_value()):
        os.environ["LANGSMITH_TRACING"] = "false"  # also overrides a stray shell variable
        return False
    os.environ["LANGSMITH_TRACING"] = "true"
    os.environ["LANGSMITH_API_KEY"] = s.langsmith_api_key.get_secret_value()
    os.environ["LANGSMITH_PROJECT"] = s.langsmith_project
    return True


settings = Settings()
enable_langsmith(settings)
