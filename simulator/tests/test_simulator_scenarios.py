"""Uji unit dan integrasi otomatis untuk simulator skenario CNMS terhadap backend."""

from datetime import datetime, timezone
from pathlib import Path
import sys

from alembic import command
from alembic.config import Config
from pydantic import ValidationError
import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import Settings  # noqa: E402
from app.db.models import Alert, Device, Location, Measurement, Zone  # noqa: E402
from app.schemas.payload import MeasurementPayloadV1  # noqa: E402
from app.services.ingest import (  # noqa: E402
    ingest_measurement_payload,
    ingest_status_message,
)
from simulator import cli  # noqa: E402
from simulator.scenarios import VIRTUAL_DEVICES, build_scenarios  # noqa: E402


def _create_migrated_session(tmp_path: Path):
    db_file = tmp_path / "sim_integration.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")

    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    Session = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = Session()
    settings = Settings(
        app_env="test",
        database_url=db_url,
        mqtt_enabled=False,
        jwt_secret_key="pytest-simulator-integration-key-1234567890",
        offline_threshold_minutes=5,
        frozen_sensor_window=5,
    )
    return engine, session, settings


def _seed_virtual_devices_and_zones(session) -> None:
    for dev in VIRTUAL_DEVICES:
        loc = Location(name=dev["location_name"], building=dev["location_name"])
        session.add(loc)
        session.flush()

        zone = Zone(
            location_id=loc.id,
            name=dev["zone_name"],
            noise_threshold_dba_est=dev["placeholder_threshold_dba_est"],
            consecutive_minutes_n=3,
            cooldown_minutes=15,
            threshold_note="TODO-VERIFY: acuan standar belum diverifikasi",
        )
        session.add(zone)
        session.flush()

        session.add(
            Device(
                device_id=dev["device_id"],
                zone_id=zone.id,
                name=f"Virtual {dev['device_id']}",
                calibration_offset_db=0.0,
                calibration_status="uncalibrated",
                status="unknown",
            )
        )
    session.commit()


def test_seed_determinism() -> None:
    """Seed yang sama harus menghasilkan urutan event dan angka yang identik."""
    fixed_now = datetime(2026, 6, 1, 10, 0, 0, tzinfo=timezone.utc)
    first = build_scenarios("all", seed=123, reference_now_utc=fixed_now)
    second = build_scenarios("all", seed=123, reference_now_utc=fixed_now)
    assert first == second

    third = build_scenarios("all", seed=999, reference_now_utc=fixed_now)
    assert first != third


def test_all_messages_marked_simulated_and_match_contract() -> None:
    """Seluruh pesan measurement wajib is_simulated=True dan mematuhi Payload v1."""
    bundles = build_scenarios("all", seed=42)
    measurement_events = [
        ev for bundle in bundles for ev in bundle.events if ev.kind == "measurement"
    ]
    assert len(measurement_events) == 27

    for ev in measurement_events:
        assert isinstance(ev.payload, dict)
        assert ev.payload["is_simulated"] is True
        if ev.is_valid_expected:
            MeasurementPayloadV1.model_validate(ev.payload)
        else:
            with pytest.raises(ValidationError):
                MeasurementPayloadV1.model_validate(ev.payload)


def test_cli_dry_run(capsys) -> None:
    """Mode --dry-run dapat dijalankan tanpa broker dan mencantumkan is_simulated: true."""
    exit_code = cli.main(["--scenario", "all", "--seed", "42", "--dry-run", "--delay", "0"])
    assert exit_code == 0
    out = capsys.readouterr().out
    assert "[DRY-RUN]" in out
    assert '"is_simulated": true' in out


@pytest.mark.parametrize(
    "scenario_name",
    ["normal", "spike", "sustained", "outage_recovery", "frozen_invalid"],
)
def test_individual_scenario_against_backend_expectations(
    tmp_path: Path, scenario_name: str
) -> None:
    """Setiap skenario memenuhi ekspektasi jumlah baris DB dan alert di backend."""
    engine, session, settings = _create_migrated_session(tmp_path)
    try:
        _seed_virtual_devices_and_zones(session)
        bundle = build_scenarios(scenario_name, seed=42)[0]

        accepted_new = 0
        duplicates = 0
        rejected = 0

        for ev in bundle.events:
            topic_device = ev.topic.split("/")[-2]
            if ev.kind == "measurement":
                res = ingest_measurement_payload(
                    session, ev.payload, topic_device_id=topic_device, settings=settings
                )
                if not res.accepted:
                    rejected += 1
                elif res.duplicate:
                    duplicates += 1
                else:
                    accepted_new += 1
            elif ev.kind == "status":
                assert ingest_status_message(session, topic_device, str(ev.payload)) is True

        exp = bundle.expectation
        assert accepted_new == exp.expected_measurement_rows
        assert rejected == exp.expected_rejected_count
        assert duplicates == exp.expected_duplicate_count

        db_rows = session.scalar(
            select(func.count(Measurement.id)).where(Measurement.device_id == exp.device_id)
        )
        assert db_rows == exp.expected_measurement_rows

        alerts = session.scalars(
            select(Alert).where(Alert.device_id == exp.device_id)
        ).all()
        assert {a.alert_type for a in alerts} == set(exp.expected_triggered_alert_types)
        assert all(a.is_simulated is True for a in alerts)

        active_count = sum(1 for a in alerts if a.status == "active")
        assert active_count == exp.expected_active_alerts_at_end

        device = session.scalar(select(Device).where(Device.device_id == exp.device_id))
        assert device is not None
        assert device.status == exp.expected_final_device_status
    finally:
        session.close()
        engine.dispose()


def test_all_scenarios_combined_no_duplication(tmp_path: Path) -> None:
    """Menjalankan seluruh skenario gabungan menghasilkan 25 baris unik tanpa duplikasi."""
    engine, session, settings = _create_migrated_session(tmp_path)
    try:
        _seed_virtual_devices_and_zones(session)
        bundles = build_scenarios("all", seed=42)

        for bundle in bundles:
            for ev in bundle.events:
                topic_device = ev.topic.split("/")[-2]
                if ev.kind == "measurement":
                    ingest_measurement_payload(
                        session, ev.payload, topic_device_id=topic_device, settings=settings
                    )
                elif ev.kind == "status":
                    ingest_status_message(session, topic_device, str(ev.payload))

        total_rows = session.scalar(select(func.count(Measurement.id)))
        assert total_rows == 25

        non_sim_count = session.scalar(
            select(func.count(Measurement.id)).where(Measurement.is_simulated.is_(False))
        )
        assert non_sim_count == 0

        # Semua 3 tipe alert (threshold_exceeded, device_offline, sensor_frozen) terpicu & pulih
        all_alerts = session.scalars(select(Alert)).all()
        assert {a.alert_type for a in all_alerts} == {
            "threshold_exceeded",
            "device_offline",
            "sensor_frozen",
        }
        assert all(a.status == "resolved" for a in all_alerts)
    finally:
        session.close()
        engine.dispose()
