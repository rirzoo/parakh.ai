from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[3]
# Repo-root .env, so `uv run` works from backend/ and docker compose reads the same file.
ENV_FILE = ROOT / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    database_url: str
    data_dir: Path = ROOT / "data"
    # Embedding model exported to OpenVINO (see backend/README.md), and where it runs:
    # GPU on the laptop (Arc iGPU), CPU on a server without one.
    embedding_model_dir: Path = ROOT / "data" / "models" / "mxbai-embed-large-v1-int8"
    embedding_device: str = "GPU"
    # Gemini answers questions (`parakh ask`, `parakh eval`). The key comes from Google AI Studio.
    gemini_api_key: str | None = None
    answer_model: str = "gemini-3.5-flash-lite"
    # Signs the API's login tokens (JWT): 32+ random characters. The API won't start without it.
    jwt_secret: str | None = None


def get_settings() -> Settings:
    return Settings()
