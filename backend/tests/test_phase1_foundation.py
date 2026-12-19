"""Pengujian fondasi Fase 1: migrasi Alembic, constraint unik, kontrak payload, dan infra."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import yaml
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import create_engine, inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.db.models import Device, Location, Measurement, Zone
from app.db.session import get_db
from app.main import app
from app.schemas.payload import MeasurementPayloadV1

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent


def _alembic_config(db_url: str) -> Config:
    """Membuat objek konfigurasi Alembic yang diarahkan ke URL database uji."""
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


def test_alembic_upgrade_and_downgrade(tmp_path: Path) -> None:
    """Memastikan migrasi awal Alembic membuat dan menghapus seluruh 7 tabel inti."""
    db_file = tmp_path / "test_migration.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    cfg = _alembic_config(db_url)

    command.upgrade(cfg, "head")
    engine = create_engine(db_url)
    tables = set(inspect(engine).get_table_names())
    expected_tables = {
        "locations",
        "zones",
        "devices",
        "measurements",
        "alerts",
        "users",
        "maintenance_logs",
        "alembic_version",
    }
    assert expected_tables.issubset(tables)

    engine.dispose()
    command.downgrade(cfg, "base")

    engine_after = create_engine(db_url)
    tables_after = set(inspect(engine_after).get_table_names())
    assert "measurements" not in tables_after
    assert "devices" not in tables_after
    engine_after.dispose()


def test_measurement_unique_device_seq_constraint(tmp_path: Path) -> None:
    """Memastikan duplikasi (device_id, seq) ditolak oleh constraint database."""
    db_file = tmp_path / "test_unique.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    cfg = _alembic_config(db_url)
    command.upgrade(cfg, "head")

    engine = create_engine(db_url)
    Session = sessionmaker(bind=engine)
    with Session() as session:
        loc = Location(name="Perpustakaan Pusat", building="Gedung L")
        session.add(loc)
        session.flush()

        zone = Zone(location_id=loc.id, name="Ruang Baca Tenang")
        session.add(zone)
        session.flush()
        assert "TODO-VERIFY" in zone.threshold_note

        device = Device(
            device_id="cnms-dummy-01",
            zone_id=zone.id,
            name="Node Ruang Baca 01",
        )
        session.add(device)
        session.commit()

        ts = datetime(2026, 1, 1, 3, 0, 0, tzinfo=timezone.utc)
        first = Measurement(
            device_id="cnms-dummy-01",
            seq=1042,
            ts_utc=ts,
            interval_s=60,
            leq_dba_est=48.2,
            lmax_dba_est=61.0,
            lmin_dba_est=41.5,
            calibration_status="uncalibrated",
            rssi=-61,
            uptime_s=86400,
            firmware_version="0.1.0",
            is_simulated=True,
        )
        session.add(first)
        session.commit()

        duplicate = Measurement(
            device_id="cnms-dummy-01",
            seq=1042,
            ts_utc=ts,
            interval_s=60,
            leq_dba_est=48.2,
            lmax_dba_est=61.0,
            lmin_dba_est=41.5,
            calibration_status="uncalibrated",
            rssi=-61,
            uptime_s=86400,
            firmware_version="0.1.0",
            is_simulated=True,
        )
        session.add(duplicate)
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()

    engine.dispose()


def test_payload_v1_valid_dummy_example() -> None:
    """Memastikan contoh payload simulasi pada docs/PAYLOAD.md lolos validasi."""
    payload = MeasurementPayloadV1(
        schema_version=1,
        device_id="cnms-dummy-01",
        seq=1042,
        ts_utc="2026-01-01T03:00:00Z",
        interval_s=60,
        leq_dba_est=48.2,
        lmax_dba_est=61.0,
        lmin_dba_est=41.5,
        calibration_status="uncalibrated",
        rssi=-61,
        uptime_s=86400,
        firmware_version="0.1.0",
        is_simulated=True,
    )
    assert payload.is_simulated is True
    assert payload.device_id == "cnms-dummy-01"


def test_payload_v1_rejects_unreasonable_values() -> None:
    """Memastikan dB di luar rentang, statistik terbalik, dan waktu masa depan ditolak."""
    base = {
        "schema_version": 1,
        "device_id": "cnms-dummy-01",
        "seq": 1,
        "ts_utc": "2026-01-01T03:00:00Z",
        "interval_s": 60,
        "leq_dba_est": 50.0,
        "lmax_dba_est": 60.0,
        "lmin_dba_est": 40.0,
        "calibration_status": "uncalibrated",
        "rssi": -65,
        "uptime_s": 120,
        "firmware_version": "0.1.0",
        "is_simulated": True,
    }

    # Di luar rentang dB wajar (>120)
    with pytest.raises(ValidationError):
        MeasurementPayloadV1(**{**base, "lmax_dba_est": 150.0})

    # lmin > leq
    with pytest.raises(ValidationError):
        MeasurementPayloadV1(**{**base, "lmin_dba_est": 55.0})

    # Timestamp tanpa timezone
    with pytest.raises(ValidationError):
        MeasurementPayloadV1(**{**base, "ts_utc": "2026-01-01T03:00:00"})

    # Timestamp jauh di masa depan
    future_ts = (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat()
    with pytest.raises(ValidationError):
        MeasurementPayloadV1(**{**base, "ts_utc": future_ts})


def test_health_endpoint(tmp_path: Path) -> None:
    """Memastikan endpoint GET /health merespons status ok saat DB terhubung."""
    db_file = tmp_path / "test_health.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        client = TestClient(app)
        resp = client.get("/health")
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "ok"
        assert body["service"] == "cnms-backend"
        assert body["db"] == "connected"
        assert body["mqtt"] in {"connected", "disconnected", "disabled"}
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def test_docker_compose_and_mosquitto_config() -> None:
    """Memastikan konfigurasi docker-compose dan mosquitto valid serta bebas secret hardcoded."""
    compose_path = REPO_ROOT / "infra" / "docker-compose.yml"
    mosquitto_path = REPO_ROOT / "infra" / "mosquitto" / "mosquitto.conf"

    assert compose_path.exists()
    assert mosquitto_path.exists()

    compose_data = yaml.safe_load(compose_path.read_text(encoding="utf-8"))
    services = compose_data.get("services", {})
    assert {"mosquitto", "db", "backend", "dashboard"}.issubset(services.keys())

    # Pastikan secret password/JWT memakai substitusi env, bukan nilai literal
    db_env = services["db"]["environment"]
    backend_env = services["backend"]["environment"]
    assert "${POSTGRES_PASSWORD" in str(db_env["POSTGRES_PASSWORD"])
    assert "${JWT_SECRET_KEY" in str(backend_env["JWT_SECRET_KEY"])
