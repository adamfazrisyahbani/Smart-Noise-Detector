"""Konfigurasi aplikasi backend CNMS dari environment variable."""

from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Pengaturan global aplikasi tanpa nilai rahasia hardcoded."""

    app_env: str = "development"
    log_level: str = "INFO"

    # Default SQLite lokal hanya untuk kemudahan pengujian tanpa server DB.
    # Di Docker/produksi, wajib diisi lewat environment variable DATABASE_URL.
    database_url: str = "sqlite:///./cnms_dev.db"

    mqtt_host: str = "mosquitto"
    mqtt_port: int = 1883
    mqtt_topic_prefix: str = "cnms/v1"
    mqtt_username: str = ""
    mqtt_password: str = ""
    mqtt_enabled: bool = True

    # Secret JWT harus berasal dari environment variable (.env)
    jwt_secret_key: str = ""
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 60

    # TODO-VERIFY: Batas awal deteksi offline, interval pemeriksaan, dan window sensor beku.
    offline_threshold_minutes: int = 5
    offline_check_interval_seconds: int = 60
    frozen_sensor_window: int = 5

    cors_origins: str = "http://localhost:3000,http://localhost:5173,http://127.0.0.1:5173"

    # Kredensial seed opsional (dipakai hanya oleh CLI python -m app.seed)
    seed_admin_username: str = ""
    seed_admin_password: str = ""
    seed_viewer_username: str = ""
    seed_viewer_password: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Mengembalikan instance Settings yang di-cache."""
    return Settings()
