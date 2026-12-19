"""Unit & integration test untuk ingest MQTT, validasi, idempotensi, dan logika alert."""

from datetime import datetime, timedelta, timezone
import logging

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.db.models import Alert, Device, Location, Measurement, Zone
from app.services.alerts import check_offline_devices
from app.services.ingest import ingest_measurement_payload, ingest_status_message


def _make_payload(
    device_id: str = "cnms-dummy-01",
    seq: int = 1,
    ts: datetime | None = None,
    leq: float = 48.0,
    lmax: float | None = None,
    lmin: float | None = None,
    interval_s: int = 60,
    is_simulated: bool = True,
) -> dict:
    ts_val = ts or datetime.now(timezone.utc)
    return {
        "schema_version": 1,
        "device_id": device_id,
        "seq": seq,
        "ts_utc": ts_val.isoformat(),
        "interval_s": interval_s,
        "leq_dba_est": leq,
        "lmax_dba_est": lmax if lmax is not None else round(leq + 4.0, 2),
        "lmin_dba_est": lmin if lmin is not None else round(leq - 4.0, 2),
        "calibration_status": "uncalibrated",
        "rssi": -62,
        "uptime_s": 1200 + seq * 60,
        "firmware_version": "0.1.0",
        "is_simulated": is_simulated,
    }


def test_ingest_valid_and_idempotent_resend(
    db_session: Session, test_settings: Settings
) -> None:
    """Mengirim ulang (device_id, seq) yang sama tidak boleh menduplikasi baris database."""
    ts = datetime.now(timezone.utc) - timedelta(minutes=5)
    payload = _make_payload(device_id="cnms-dummy-01", seq=10, ts=ts, leq=50.5)

    first = ingest_measurement_payload(
        db_session, payload, topic_device_id="cnms-dummy-01", settings=test_settings
    )
    assert first.accepted is True
    assert first.duplicate is False

    # Kirim ulang pesan identik (simulasi recovery setelah internet putus)
    second = ingest_measurement_payload(
        db_session, payload, topic_device_id="cnms-dummy-01", settings=test_settings
    )
    assert second.accepted is True
    assert second.duplicate is True

    count = db_session.scalar(select(func.count(Measurement.id)))
    assert count == 1

    device = db_session.scalar(select(Device).where(Device.device_id == "cnms-dummy-01"))
    assert device is not None
    assert device.calibration_offset_db == 0.0
    assert device.calibration_status == "uncalibrated"
    assert device.status == "online"


def test_ingest_rejects_invalid_payload_and_logs_reason(
    db_session: Session, test_settings: Settings, caplog
) -> None:
    """Data tidak wajar (dB > 120, JSON rusak, atau device_id tidak cocok) ditolak & dicatat."""
    caplog.set_level(logging.WARNING, logger="cnms.ingest")

    # 1. dB di luar rentang masuk akal
    bad_db = _make_payload(leq=135.0, lmax=140.0, lmin=130.0)
    res_bad = ingest_measurement_payload(db_session, bad_db, settings=test_settings)
    assert res_bad.accepted is False
    assert "validation_error" in res_bad.reason
    assert "Payload ditolak validasi Pydantic" in caplog.text

    # 2. Topic device_id tidak cocok dengan payload
    mismatch = _make_payload(device_id="cnms-dummy-01", seq=2)
    res_mismatch = ingest_measurement_payload(
        db_session, mismatch, topic_device_id="cnms-other-99", settings=test_settings
    )
    assert res_mismatch.accepted is False
    assert res_mismatch.reason == "topic_device_id_mismatch"

    # 3. JSON rusak
    res_json = ingest_measurement_payload(db_session, b"{invalid-json", settings=test_settings)
    assert res_json.accepted is False
    assert res_json.reason.startswith("invalid_json")

    assert db_session.scalar(select(func.count(Measurement.id))) == 0


def test_spike_vs_sustained_noise_alert_and_cooldown(
    db_session: Session, test_settings: Settings
) -> None:
    """Lonjakan sesaat tidak memicu alert; bising N menit berturut-turut memicu dengan cooldown."""
    loc = Location(name="Perpustakaan", building="Gedung L")
    db_session.add(loc)
    db_session.flush()

    zone = Zone(
        location_id=loc.id,
        name="Ruang Baca",
        noise_threshold_dba_est=55.0,
        consecutive_minutes_n=3,
        cooldown_minutes=15,
        threshold_note="TODO-VERIFY: placeholder test",
    )
    db_session.add(zone)
    db_session.flush()

    device = Device(device_id="cnms-lib-01", zone_id=zone.id, name="Node Perpus")
    db_session.add(device)
    db_session.commit()

    base_ts = datetime.now(timezone.utc) - timedelta(minutes=60)

    # 1. Lonjakan sesaat (1 menit > 55 dBA) lalu kembali normal -> tidak ada alert
    ingest_measurement_payload(
        db_session,
        _make_payload("cnms-lib-01", 1, base_ts, leq=68.0),
        settings=test_settings,
    )
    ingest_measurement_payload(
        db_session,
        _make_payload("cnms-lib-01", 2, base_ts + timedelta(minutes=1), leq=45.0),
        settings=test_settings,
    )
    assert db_session.scalar(select(func.count(Alert.id))) == 0

    # 2. Bising berkepanjangan 3 menit berturut-turut -> memicu 1 alert aktif
    for idx, offset_min in enumerate([2, 3, 4], start=3):
        ingest_measurement_payload(
            db_session,
            _make_payload("cnms-lib-01", idx, base_ts + timedelta(minutes=offset_min), leq=62.0 + idx * 0.1),
            settings=test_settings,
        )

    alerts = db_session.scalars(select(Alert).order_by(Alert.id.asc())).all()
    assert len(alerts) == 1
    assert alerts[0].alert_type == "threshold_exceeded"
    assert alerts[0].status == "active"

    # 3. Menit ke-4 tetap bising -> tidak membuat duplikat alert aktif
    ingest_measurement_payload(
        db_session,
        _make_payload("cnms-lib-01", 6, base_ts + timedelta(minutes=5), leq=64.0),
        settings=test_settings,
    )
    assert db_session.scalar(select(func.count(Alert.id))) == 1

    # 4. Kembali tenang -> alert otomatis resolved
    ingest_measurement_payload(
        db_session,
        _make_payload("cnms-lib-01", 7, base_ts + timedelta(minutes=6), leq=44.0),
        settings=test_settings,
    )
    db_session.refresh(alerts[0])
    assert alerts[0].status == "resolved"

    # 5. Bising lagi 3 menit dalam masa cooldown (< 15 menit dari menit ke-4) -> ditahan cooldown
    for idx, offset_min in enumerate([8, 9, 10], start=8):
        ingest_measurement_payload(
            db_session,
            _make_payload("cnms-lib-01", idx, base_ts + timedelta(minutes=offset_min), leq=63.0 + idx * 0.1),
            settings=test_settings,
        )
    assert db_session.scalar(select(func.count(Alert.id))) == 1

    # 6. Kembali normal lalu bising 3 menit setelah melewati cooldown (> 15 menit) -> alert ke-2
    ingest_measurement_payload(
        db_session,
        _make_payload("cnms-lib-01", 11, base_ts + timedelta(minutes=21), leq=44.0),
        settings=test_settings,
    )
    for idx, offset_min in enumerate([22, 23, 24], start=12):
        ingest_measurement_payload(
            db_session,
            _make_payload("cnms-lib-01", idx, base_ts + timedelta(minutes=offset_min), leq=66.0 + idx * 0.1),
            settings=test_settings,
        )
    assert db_session.scalar(select(func.count(Alert.id))) == 2


def test_frozen_sensor_detection_and_recovery(
    db_session: Session, test_settings: Settings
) -> None:
    """Pembacaan identik selama frozen_sensor_window memicu alert sensor_frozen."""
    base_ts = datetime.now(timezone.utc) - timedelta(minutes=20)
    for seq in range(1, 6):
        ingest_measurement_payload(
            db_session,
            _make_payload(
                "cnms-frozen-01",
                seq=seq,
                ts=base_ts + timedelta(minutes=seq),
                leq=52.3,
                lmax=54.0,
                lmin=50.0,
            ),
            settings=test_settings,
        )

    alert = db_session.scalar(
        select(Alert).where(
            Alert.device_id == "cnms-frozen-01", Alert.alert_type == "sensor_frozen"
        )
    )
    assert alert is not None
    assert alert.status == "active"

    # Nilai berubah -> sensor_frozen otomatis resolved
    ingest_measurement_payload(
        db_session,
        _make_payload(
            "cnms-frozen-01",
            seq=6,
            ts=base_ts + timedelta(minutes=6),
            leq=53.8,
            lmax=58.0,
            lmin=49.5,
        ),
        settings=test_settings,
    )
    db_session.refresh(alert)
    assert alert.status == "resolved"


def test_offline_detection_and_recovery(
    db_session: Session, test_settings: Settings
) -> None:
    """Perangkat tanpa data > X menit ditandai offline dan pulih saat online/mengirim data."""
    now = datetime.now(timezone.utc)
    device = Device(
        device_id="cnms-offline-01",
        name="Node Gerbang",
        status="online",
        last_seen_at=now - timedelta(minutes=10),
        is_active=True,
    )
    db_session.add(device)
    db_session.commit()

    created = check_offline_devices(
        db_session, offline_threshold_minutes=test_settings.offline_threshold_minutes, now_utc=now
    )
    assert len(created) == 1
    assert created[0].alert_type == "device_offline"
    db_session.refresh(device)
    assert device.status == "offline"

    # Pengecekan ulang tidak menduplikasi alert offline aktif
    created_again = check_offline_devices(
        db_session, offline_threshold_minutes=test_settings.offline_threshold_minutes, now_utc=now
    )
    assert len(created_again) == 0

    # Status LWT online memulihkan perangkat & menyelesaikan alert
    assert ingest_status_message(db_session, "cnms-offline-01", b"online") is True
    db_session.refresh(device)
    db_session.refresh(created[0])
    assert device.status == "online"
    assert created[0].status == "resolved"
