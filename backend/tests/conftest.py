"""Fixture bersama pytest untuk database uji Alembic, settings, dan klien HTTP."""

from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings, get_settings
from app.db.models import User
from app.db.session import get_db
from app.main import create_app
from app.services.auth import hash_password

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _alembic_config(db_url: str) -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


@pytest.fixture()
def test_settings(tmp_path: Path) -> Settings:
    """Menyediakan Settings terisolasi untuk pengujian (tanpa menyentuh broker MQTT nyata)."""
    db_file = tmp_path / "phase2_test.db"
    return Settings(
        app_env="test",
        database_url=f"sqlite:///{db_file.as_posix()}",
        mqtt_enabled=False,
        jwt_secret_key="pytest-only-ephemeral-secret-key-not-for-prod-1234567890",
        jwt_algorithm="HS256",
        jwt_access_token_expire_minutes=30,
        offline_threshold_minutes=5,
        frozen_sensor_window=5,
    )


@pytest.fixture()
def db_session(test_settings: Settings) -> Session:
    """Membuat database SQLite baru bermigrasi Alembic head untuk setiap test."""
    cfg = _alembic_config(test_settings.database_url)
    command.upgrade(cfg, "head")

    engine = create_engine(
        test_settings.database_url, connect_args={"check_same_thread": False}
    )
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture()
def client(db_session: Session, test_settings: Settings):
    """Menyediakan FastAPI TestClient dengan override DB dan Settings uji."""
    test_app = create_app()

    def override_get_db():
        yield db_session

    def override_get_settings():
        return test_settings

    test_app.dependency_overrides[get_db] = override_get_db
    test_app.dependency_overrides[get_settings] = override_get_settings

    with TestClient(test_app) as test_client:
        yield test_client

    test_app.dependency_overrides.clear()


@pytest.fixture()
def seed_users(db_session: Session) -> dict[str, tuple[User, str]]:
    """Menambahkan user admin dan viewer uji ke database."""
    admin_pw = "admin-test-pass-123"
    viewer_pw = "viewer-test-pass-123"

    admin = User(
        username="admin_test",
        full_name="Admin Uji",
        password_hash=hash_password(admin_pw),
        role="admin",
        is_active=True,
    )
    viewer = User(
        username="viewer_test",
        full_name="Viewer Uji",
        password_hash=hash_password(viewer_pw),
        role="viewer",
        is_active=True,
    )
    db_session.add_all([admin, viewer])
    db_session.commit()
    return {"admin": (admin, admin_pw), "viewer": (viewer, viewer_pw)}


def auth_headers(client: TestClient, username: str, password: str) -> dict[str, str]:
    """Helper login untuk mendapatkan header Authorization Bearer."""
    resp = client.post("/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
