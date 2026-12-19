"""Integration test REST API, RBAC JWT (admin/viewer), kalibrasi, dan agregasi Leq."""

from datetime import datetime, timedelta, timezone
import math

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.db.models import Device, Location, MaintenanceLog, Zone
from app.services.ingest import ingest_measurement_payload
from tests.conftest import auth_headers


def test_auth_rbac_and_calibration_threshold_updates(
    client: TestClient,
    db_session: Session,
    seed_users: dict,
) -> None:
    """Memastikan JWT auth, pembatasan viewer (403), dan update admin (200) + log."""
    loc = Location(name="Gedung Kuliah A", building="Blok A")
    db_session.add(loc)
    db_session.flush()
    zone = Zone(
        location_id=loc.id,
        name="Ruang Kelas 101",
        noise_threshold_dba_est=58.0,
        threshold_note="TODO-VERIFY: acuan standar belum diverifikasi",
    )
    db_session.add(zone)
    db_session.flush()
    device = Device(
        device_id="cnms-class-01",
        zone_id=zone.id,
        name="Node Kelas 101",
        calibration_offset_db=0.0,
        calibration_status="uncalibrated",
    )
    db_session.add(device)
    db_session.commit()

    # Tanpa token ditolak 401
    assert client.get("/devices").status_code == 401

    # Password salah ditolak 401
    assert (
        client.post(
            "/auth/login", json={"username": "admin_test", "password": "wrong-password"}
        ).status_code
        == 401
    )

    _, admin_pw = seed_users["admin"]
    _, viewer_pw = seed_users["viewer"]
    admin_hdr = auth_headers(client, "admin_test", admin_pw)
    viewer_hdr = auth_headers(client, "viewer_test", viewer_pw)

    # Viewer bisa baca
    me_resp = client.get("/auth/me", headers=viewer_hdr)
    assert me_resp.status_code == 200
    assert me_resp.json()["role"] == "viewer"
    assert client.get("/devices", headers=viewer_hdr).status_code == 200
    assert client.get("/zones", headers=viewer_hdr).status_code == 200

    # Viewer ditolak saat ubah kalibrasi atau ambang zona (403)
    cal_payload = {
        "calibration_offset_db": -2.5,
        "calibration_status": "single_point",
        "notes": "Uji coba viewer",
    }
    assert (
        client.patch(
            "/devices/cnms-class-01/calibration", json=cal_payload, headers=viewer_hdr
        ).status_code
        == 403
    )
    thresh_payload = {
        "noise_threshold_dba_est": 55.0,
        "consecutive_minutes_n": 4,
        "cooldown_minutes": 10,
        "threshold_note": "TODO-VERIFY: uji threshold baru",
    }
    assert (
        client.put(
            f"/zones/{zone.id}/threshold", json=thresh_payload, headers=viewer_hdr
        ).status_code
        == 403
    )

    # Admin berhasil ubah kalibrasi dan tercatat di maintenance_logs
    cal_resp = client.patch(
        "/devices/cnms-class-01/calibration", json=cal_payload, headers=admin_hdr
    )
    assert cal_resp.status_code == 200
    assert cal_resp.json()["calibration_offset_db"] == -2.5
    assert cal_resp.json()["calibration_status"] == "single_point"

    log_row = db_session.scalar(
        select(MaintenanceLog).where(MaintenanceLog.device_id == "cnms-class-01")
    )
    assert log_row is not None
    assert log_row.old_offset_db == 0.0
    assert log_row.new_offset_db == -2.5

    # Admin berhasil ubah threshold zona
    thresh_resp = client.put(
        f"/zones/{zone.id}/threshold", json=thresh_payload, headers=admin_hdr
    )
    assert thresh_resp.status_code == 200
    assert thresh_resp.json()["noise_threshold_dba_est"] == 55.0
    assert thresh_resp.json()["consecutive_minutes_n"] == 4


def test_measurements_filter_and_logarithmic_aggregation(
    client: TestClient,
    db_session: Session,
    test_settings: Settings,
    seed_users: dict,
) -> None:
    """Memastikan filter lokasi/waktu dan agregasi Leq menggunakan energi logaritmik."""
    loc1 = Location(name="Perpustakaan", building="Gedung L")
    loc2 = Location(name="Kantin", building="Gedung K")
    db_session.add_all([loc1, loc2])
    db_session.flush()

    z1 = Zone(location_id=loc1.id, name="Baca", noise_threshold_dba_est=50.0)
    z2 = Zone(location_id=loc2.id, name="Makan", noise_threshold_dba_est=70.0)
    db_session.add_all([z1, z2])
    db_session.flush()

    d1 = Device(device_id="cnms-loc1-01", zone_id=z1.id, name="Node Perpus")
    d2 = Device(device_id="cnms-loc2-01", zone_id=z2.id, name="Node Kantin")
    db_session.add_all([d1, d2])
    db_session.commit()

    hour_start = (datetime.now(timezone.utc) - timedelta(hours=2)).replace(
        minute=0, second=0, microsecond=0
    )

    samples = [
        ("cnms-loc1-01", 1, hour_start + timedelta(minutes=5), 50.0, True),
        ("cnms-loc1-01", 2, hour_start + timedelta(minutes=15), 60.0, True),
        ("cnms-loc2-01", 1, hour_start + timedelta(minutes=10), 72.0, False),
    ]
    for dev_id, seq, ts, leq, sim in samples:
        res = ingest_measurement_payload(
            db_session,
            {
                "schema_version": 1,
                "device_id": dev_id,
                "seq": seq,
                "ts_utc": ts.isoformat(),
                "interval_s": 60,
                "leq_dba_est": leq,
                "lmax_dba_est": leq + 3.0,
                "lmin_dba_est": leq - 3.0,
                "calibration_status": "uncalibrated",
                "rssi": -60,
                "uptime_s": 500,
                "firmware_version": "0.1.0",
                "is_simulated": sim,
            },
            settings=test_settings,
        )
        assert res.accepted is True

    _, viewer_pw = seed_users["viewer"]
    hdr = auth_headers(client, "viewer_test", viewer_pw)

    # Filter berdasarkan location_id = loc1
    raw_resp = client.get(
        "/measurements", params={"location_id": loc1.id, "agg": "raw"}, headers=hdr
    )
    assert raw_resp.status_code == 200
    raw_items = raw_resp.json()
    assert len(raw_items) == 2
    assert all(item["value_label"] == "estimasi" for item in raw_items)
    assert all(item["is_simulated"] is True for item in raw_items)

    # Agregasi per jam untuk cnms-loc1-01: harus 10*log10((10^5 + 10^6)/2) = 57.40 dBA
    agg_resp = client.get(
        "/measurements",
        params={
            "device_id": "cnms-loc1-01",
            "agg": "hour",
            "start": (hour_start - timedelta(minutes=1)).isoformat(),
            "end": (hour_start + timedelta(hours=1)).isoformat(),
        },
        headers=hdr,
    )
    assert agg_resp.status_code == 200
    buckets = agg_resp.json()
    assert len(buckets) == 1
    expected_leq = round(10.0 * math.log10((10.0**5.0 + 10.0**6.0) / 2.0), 2)
    assert buckets[0]["leq_dba_est"] == expected_leq
    assert buckets[0]["lmax_dba_est"] == 63.0
    assert buckets[0]["lmin_dba_est"] == 47.0
    assert buckets[0]["sample_count"] == 2
    assert buckets[0]["value_label"] == "estimasi"


def test_device_lookup_and_alerts_endpoint(
    client: TestClient,
    db_session: Session,
    test_settings: Settings,
    seed_users: dict,
) -> None:
    """Memastikan GET /devices/{id} mendukung device_id maupun PK, serta GET /alerts."""
    ingest_measurement_payload(
        db_session,
        {
            "schema_version": 1,
            "device_id": "cnms-api-01",
            "seq": 1,
            "ts_utc": (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat(),
            "interval_s": 60,
            "leq_dba_est": 47.0,
            "lmax_dba_est": 52.0,
            "lmin_dba_est": 43.0,
            "calibration_status": "uncalibrated",
            "rssi": -58,
            "uptime_s": 100,
            "firmware_version": "0.1.0",
            "is_simulated": True,
        },
        settings=test_settings,
    )

    _, viewer_pw = seed_users["viewer"]
    hdr = auth_headers(client, "viewer_test", viewer_pw)

    by_code = client.get("/devices/cnms-api-01", headers=hdr)
    assert by_code.status_code == 200
    pk_id = by_code.json()["id"]

    by_pk = client.get(f"/devices/{pk_id}", headers=hdr)
    assert by_pk.status_code == 200
    assert by_pk.json()["device_id"] == "cnms-api-01"

    assert client.get("/devices/tidak-ada", headers=hdr).status_code == 404
    assert client.get("/alerts", headers=hdr).status_code == 200
    assert client.get("/health").status_code == 200
