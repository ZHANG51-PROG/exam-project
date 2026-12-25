from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Recording Service"
    database_url: str = (
        "mysql+aiomysql://root:123456@127.0.0.1:3306/exam_project?charset=utf8mb4"
    )
    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-chat"

    upload_dir: Path = BASE_DIR / "storage" / "recordings"
    max_upload_size: int = 50 * 1024 * 1024
    allowed_extensions: set[str] = {"wav", "mp3", "m4a", "aac"}


settings = Settings()

