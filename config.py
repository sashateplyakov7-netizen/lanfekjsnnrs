from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Telegram
    bot_token: str
    admin_id: int = 0

    # PostgreSQL
    database_url: str = "postgresql://musicbot:musicbot@localhost:5432/musicbot"

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # Robokassa
    robokassa_login: str = ""
    robokassa_secret_key1: str = ""
    robokassa_secret_key2: str = ""
    robokassa_result_url: str = ""
    robokassa_is_test: str = "1"

    # External APIs
    audd_api_key: str = ""
    genius_api_key: str = ""

    # Limits
    max_file_size: int = 50 * 1024 * 1024
    download_semaphore: int = 3
    search_cache_ttl: int = 300
    track_ref_ttl: int = 3600
    promo_cache_ttl: int = 3600

    # Worker
    arq_queue_name: str = "musicbot"


@lru_cache
def get_settings() -> Settings:
    return Settings()
