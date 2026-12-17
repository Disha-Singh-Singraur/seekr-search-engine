import logging
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_prefix="SEEKR_",
        env_file=".env",
        extra="ignore",
    )

    db_path: str = "data/seekr.db"
    log_level: str = "INFO"
    cache_size: int = 256
    enable_stopwords: bool = True
    enable_stemming: bool = False
    bm25_k1: float = 1.5
    bm25_b: float = 0.75
    tombstone_compaction_ratio: float = 0.20
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://localhost:3000",
        "http://127.0.0.1:5173",
    ]
    api_prefix: str = "/api/v1"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()


def configure_logging(level: str = "INFO") -> None:
    """Configure root logging format and level."""
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    logging.basicConfig(
        level=numeric_level,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    )
