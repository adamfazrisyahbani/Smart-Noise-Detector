"""Layanan ingest pesan MQTT: validasi ketat, pencatatan penolakan, dan simpan idempoten."""

from dataclasses import dataclass
from datetime import datetime, timezone
import json
import logging
from typing import Any

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db.models import Device, Measurement
from app.schemas.payload import MeasurementPayloadV1
from app.services.alerts import (
    create_offline_alert_if_needed,
    evaluate_frozen_sensor_alert,
    evaluate_threshold_alert,
    resolve_active_alerts,
)

logger = logging.getLogger("cnms.ingest")


@dataclass
class IngestResult:
    """Hasil pemrosesan satu pesan measurement."""

    accepted: bool
    duplicate: bool = False
    reason: str = ""
    device_id: str | None = None
    seq: int | None = None


def ingest_measurement_payload(
    db: Session,
    raw_payload: bytes | str | dict[str, Any],
    topic_device_id: str | None = None,
    settings: Settings | None = None,
) -> IngestResult:
    """Memvalidasi payload v1, mencatat jika ditolak, dan menyimpan secara idempoten."""
    cfg = settings or get_settings()

    if isinstance(raw_payload, (bytes, bytearray)):
        try:
            data = json.loads(raw_payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            logger.warning("Payload MQTT ditolak (JSON tidak valid): %s", exc)
            return IngestResult(accepted=False, reason=f"invalid_json: {exc}")
    elif isinstance(raw_payload, str):
        try:
            data = json.loads(raw_payload)
        except json.JSONDecodeError as exc:
            logger.warning("Payload MQTT ditolak (JSON tidak valid): %s", exc)
            return IngestResult(accepted=False, reason=f"invalid_json: {exc}")
    elif isinstance(raw_payload, dict):
        data = raw_payload
    else:
        logger.warning("Payload MQTT ditolak (tipe data tidak didukung: %s)", type(raw_payload))
        return IngestResult(accepted=False, reason="unsupported_payload_type")

    if not isinstance(data, dict):
        logger.warning("Payload MQTT ditolak: root JSON harus berupa objek.")
        return IngestResult(accepted=False, reason="payload_must_be_object")

    candidate_device = data.get("device_id")
    try:
        payload = MeasurementPayloadV1.model_validate(data)
    except ValidationError as exc:
        logger.warning(
            "Payload ditolak validasi Pydantic (device_id=%s): %s",
            candidate_device,
            exc.errors(include_url=False),
        )
        return IngestResult(
            accepted=False,
            device_id=str(candidate_device) if candidate_device is not None else None,
            reason=f"validation_error: {exc}",
        )

    if topic_device_id is not None and topic_device_id != payload.device_id:
        logger.warning(
            "Payload ditolak: device_id topik (%s) != payload.device_id (%s).",
            topic_device_id,
            payload.device_id,
        )
        return IngestResult(
            accepted=False,
            device_id=payload.device_id,
            seq=payload.seq,
            reason="topic_device_id_mismatch",
        )

    # Idempotensi cepat: abaikan bila (device_id, seq) sudah tersimpan
    existing = db.scalar(
        select(Measurement.id).where(
            Measurement.device_id == payload.device_id,
            Measurement.seq == payload.seq,
        )
    )
    if existing is not None:
        logger.info(
            "Pesan duplikat diabaikan secara idempoten (device_id=%s, seq=%d).",
            payload.device_id,
            payload.seq,
        )
        return IngestResult(
            accepted=True,
            duplicate=True,
            device_id=payload.device_id,
            seq=payload.seq,
            reason="duplicate_seq",
        )

    # Otomatis daftarkan perangkat baru agar ramah pemula dan simulator Fase 3
    device = db.scalar(select(Device).where(Device.device_id == payload.device_id))
    now_utc = datetime.now(timezone.utc)
    if device is None:
        device = Device(
            device_id=payload.device_id,
            name=payload.device_id,
            calibration_offset_db=0.0,
            calibration_status=payload.calibration_status,
            firmware_version=payload.firmware_version,
            last_seen_at=now_utc,
            status="online",
            is_active=True,
        )
        db.add(device)
        db.flush()
        logger.info("Perangkat baru terdaftar otomatis: %s", payload.device_id)
    else:
        device.last_seen_at = now_utc
        device.status = "online"
        device.firmware_version = payload.firmware_version
        device.calibration_status = payload.calibration_status

    measurement = Measurement(
        device_id=payload.device_id,
        seq=payload.seq,
        ts_utc=payload.ts_utc,
        interval_s=payload.interval_s,
        leq_dba_est=payload.leq_dba_est,
        lmax_dba_est=payload.lmax_dba_est,
        lmin_dba_est=payload.lmin_dba_est,
        calibration_status=payload.calibration_status,
        rssi=payload.rssi,
        uptime_s=payload.uptime_s,
        firmware_version=payload.firmware_version,
        is_simulated=payload.is_simulated,
        received_at=now_utc,
    )
    db.add(measurement)

    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        logger.info(
            "Konflik unik (device_id=%s, seq=%d) ditangani idempoten.",
            payload.device_id,
            payload.seq,
        )
        return IngestResult(
            accepted=True,
            duplicate=True,
            device_id=payload.device_id,
            seq=payload.seq,
            reason="duplicate_seq_race",
        )

    # Perangkat mengirim data -> selesaikan alert offline jika ada
    resolve_active_alerts(db, device.device_id, "device_offline", resolved_at=now_utc)

    # Evaluasi alert ambang zona dan sensor beku
    evaluate_threshold_alert(db, device, measurement)
    evaluate_frozen_sensor_alert(
        db, device, measurement, frozen_window=cfg.frozen_sensor_window
    )

    db.commit()
    return IngestResult(
        accepted=True,
        duplicate=False,
        device_id=payload.device_id,
        seq=payload.seq,
    )


def ingest_status_message(
    db: Session,
    device_id: str,
    raw_payload: bytes | str,
) -> bool:
    """Memproses pesan status / Last-Will (online/offline) pada topik cnms/v1/{id}/status."""
    text = (
        raw_payload.decode("utf-8", errors="ignore")
        if isinstance(raw_payload, (bytes, bytearray))
        else str(raw_payload)
    ).strip()

    status_value = text.lower()
    if text.startswith("{"):
        try:
            obj = json.loads(text)
            status_value = str(obj.get("status", "")).strip().lower()
        except json.JSONDecodeError:
            logger.warning("Status LWT tidak valid untuk %s: %s", device_id, text)
            return False

    if status_value not in {"online", "offline"}:
        logger.warning("Nilai status tidak dikenal untuk %s: %s", device_id, status_value)
        return False

    device = db.scalar(select(Device).where(Device.device_id == device_id))
    if device is None:
        logger.info("Pesan status untuk perangkat belum terdaftar diabaikan: %s", device_id)
        return False

    now_utc = datetime.now(timezone.utc)
    device.status = status_value
    if status_value == "online":
        device.last_seen_at = now_utc
        resolve_active_alerts(db, device_id, "device_offline", resolved_at=now_utc)
    else:
        create_offline_alert_if_needed(
            db, device, now_utc=now_utc, reason="sinyal Last-Will MQTT offline diterima."
        )

    db.commit()
    return True
