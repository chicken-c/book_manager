from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/.env：无论从哪个目录启动，都能定位到
ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


class Settings(BaseSettings):
    """从 backend/.env 读取配置（DATABASE_URL → database_url）。"""

    model_config = SettingsConfigDict(env_file=ENV_FILE, env_file_encoding="utf-8")

    database_url: str


settings = Settings()
