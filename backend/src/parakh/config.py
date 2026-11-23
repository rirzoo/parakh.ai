from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[3]
# Repo-root .env, so `uv run` works from backend/ and docker compose reads the same file.
ENV_FILE = ROOT / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    database_url: str
    data_dir: Path = ROOT / "data"
    gemini_api_key: str | None = None  # from aistudio.google.com; embeddings are skipped without it


def get_settings() -> Settings:
    return Settings()
