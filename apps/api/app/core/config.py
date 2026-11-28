from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: Literal["development", "staging", "production", "test"] = "development"
    app_name: str = "NailScan-AI"
    app_version: str = "1.0.0"

    secret_key: str = Field(
        default="dev-only-change-me-nailscan-secret-key-64chars-0000000000000000"
    )
    access_token_expire_minutes: int = 60
    refresh_token_expire_days: int = 14
    cookie_secure: bool = False
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000,http://localhost:8080"

    database_url: str = "sqlite+aiosqlite:///./data/nailscan.db"

    storage_backend: Literal["local", "s3"] = "local"
    local_storage_path: str = "./data/storage"
    s3_endpoint_url: str = "http://minio:9000"
    s3_access_key: str = "minioadmin"
    s3_secret_key: str = "minioadmin"
    s3_bucket: str = "nailscan-private"
    s3_region: str = "us-east-1"

    artifacts_dir: str = "../../artifacts"
    inference_device: Literal["auto", "cpu", "cuda"] = "auto"
    inference_max_concurrency: int = 2
    gradcam_max_concurrency: int = 1
    inference_timeout_seconds: int = 60

    max_upload_size_bytes: int = 10 * 1024 * 1024  # 10 MB
    enable_guest_screening: bool = True
    guest_retention_hours: int = 24

    # Quality assessment thresholds (configurable)
    quality_min_width: int = 160
    quality_min_height: int = 160
    quality_warn_width: int = 224
    quality_warn_height: int = 224
    quality_min_blur_var: float = 20.0
    quality_warn_blur_var: float = 65.0
    quality_min_brightness: float = 25.0
    quality_max_brightness: float = 240.0
    quality_warn_min_brightness: float = 45.0
    quality_warn_max_brightness: float = 220.0
    quality_min_contrast: float = 12.0
    quality_warn_contrast: float = 22.0

    # Initial bootstrap accounts (dev/initial setup)
    initial_admin_email: str = "admin@nailscan.ai"
    initial_admin_password: str = "ChangeMeAdmin123!"
    initial_reviewer_email: str = "reviewer@nailscan.ai"
    initial_reviewer_password: str = "ChangeMeReviewer123!"

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def resolved_artifacts_dir(self) -> Path:
        p = Path(self.artifacts_dir)
        if not p.is_absolute():
            p = (Path(__file__).resolve().parents[2] / p).resolve()
        return p

    @property
    def resolved_storage_dir(self) -> Path:
        p = Path(self.local_storage_path)
        if not p.is_absolute():
            p = (Path(__file__).resolve().parents[2] / p).resolve()
        p.mkdir(parents=True, exist_ok=True)
        return p


@lru_cache
def get_settings() -> Settings:
    return Settings()
