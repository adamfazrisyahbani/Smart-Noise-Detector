"""Logika evaluasi alert: ambang zona berturut-turut, cooldown, offline, dan sensor beku."""

from datetime import datetime, timedelta, timezone
import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Alert, Device, Measurement, Zone

logger = logging.getLogger("cnms.alerts")


def ensure_utc(dt: datetime | None) -> datetime | None:
    """Menormalisasi objek datetime agar selalu bertipe UTC aware."""
    if dt is None:
        return None
    if dt.tzinfo is None or dt.utcoffset() is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _get_active_alert(db: Session, device_id: str, alert_type: str) -> Alert | None:
    """Mengambil alert aktif terbaru untuk kombinasi device dan tipe alert."""
    return db.scalar(
        select(Alert)
        .where(
            Alert.device_id == device_id,
            Alert.alert_type == alert_type,
            Alert.status == "active",
        )
        .order_by(Alert.triggered_at.desc())
        .limit(1)
    )


def resolve_active_alerts(
    db: Session, device_id: str, alert_type: str, resolved_at: datetime | None = None
) -> int:
    """Menandai seluruh alert aktif bertipe tertentu pada perangkat menjadi resolved."""
    now = ensure_utc(resolved_at) or datetime.now(timezone.utc)
    active_alerts = db.scalars(
        select(Alert).where(
            Alert.device_id == device_id,
            Alert.alert_type == alert_type,
            Alert.status == "active",
        )
    ).all()
    for alert in active_alerts:
        alert.status = "resolved"
        alert.resolved_at = now
    return len(active_alerts)


def evaluate_threshold_alert(
    db: Session, device: Device, measurement: Measurement
) -> Alert | None:
    """Mengevaluasi apakah kebisingan melewati ambang zona selama N menit berturut-turut."""
    if device.zone_id is None:
        return None

    zone = db.get(Zone, device.zone_id)
    if zone is None or zone.noise_threshold_dba_est is None:
        return None

    threshold = zone.noise_threshold_dba_est
    now_ts = ensure_utc(measurement.ts_utc) or datetime.now(timezone.utc)

    # Jika pengukuran terbaru kembali di bawah/sama dengan ambang, selesaikan alert aktif
    if measurement.leq_dba_est <= threshold:
        resolve_active_alerts(db, device.device_id, "threshold_exceeded", resolved_at=now_ts)
        return None

    # Ambil riwayat terbaru untuk mengecek durasi melebihi ambang secara berturut-turut
    required_seconds = max(zone.consecutive_minutes_n, 1) * 60
    max_samples = max(zone.consecutive_minutes_n * 4, 20)
    recent_rows = db.scalars(
        select(Measurement)
        .where(Measurement.device_id == device.device_id)
        .order_by(Measurement.ts_utc.desc(), Measurement.seq.desc())
        .limit(max_samples)
    ).all()

    exceeded_seconds = 0
    prev_ts: datetime | None = None
    for row in recent_rows:
        if row.leq_dba_est <= threshold:
            break
        row_ts = ensure_utc(row.ts_utc)
        # Putus rangkaian bila ada jeda waktu terlalu besar antar sampel (offline gap)
        if prev_ts is not None and row_ts is not None:
            gap = (prev_ts - row_ts).total_seconds()
            if gap > max(row.interval_s * 2, 180):
                break
        exceeded_seconds += max(row.interval_s, 1)
        prev_ts = row_ts
        if exceeded_seconds >= required_seconds:
            break

    if exceeded_seconds < required_seconds:
        # Lonjakan sesaat: belum memenuhi durasi N menit berturut-turut
        return None

    active_alert = _get_active_alert(db, device.device_id, "threshold_exceeded")
    if active_alert is not None:
        # Alert sudah aktif; cukup perbarui waktu notifikasi jika cooldown terlewati
        cooldown = timedelta(minutes=max(zone.cooldown_minutes, 0))
        last_notif = ensure_utc(active_alert.last_notified_at or active_alert.triggered_at)
        if last_notif is not None and (now_ts - last_notif) >= cooldown:
            active_alert.last_notified_at = now_ts
            active_alert.value_dba_est = measurement.leq_dba_est
        return None

    # Hormati cooldown dari alert threshold_exceeded terakhir yang baru selesai
    if zone.cooldown_minutes > 0:
        last_resolved = db.scalar(
            select(Alert)
            .where(
                Alert.device_id == device.device_id,
                Alert.alert_type == "threshold_exceeded",
            )
            .order_by(Alert.triggered_at.desc())
            .limit(1)
        )
        if last_resolved is not None:
            last_time = ensure_utc(last_resolved.last_notified_at or last_resolved.triggered_at)
            if last_time is not None and (now_ts - last_time) < timedelta(
                minutes=zone.cooldown_minutes
            ):
                logger.info(
                    "Alert threshold untuk %s ditahan karena masih dalam cooldown (%d menit).",
                    device.device_id,
                    zone.cooldown_minutes,
                )
                return None

    new_alert = Alert(
        device_id=device.device_id,
        zone_id=zone.id,
        alert_type="threshold_exceeded",
        status="active",
        severity="warning",
        message=(
            f"Estimasi Leq ({measurement.leq_dba_est:.1f} dBA) melampaui ambang zona "
            f"'{zone.name}' ({threshold:.1f} dBA) selama >= {zone.consecutive_minutes_n} menit."
        ),
        value_dba_est=measurement.leq_dba_est,
        threshold_dba_est=threshold,
        is_simulated=measurement.is_simulated,
        triggered_at=now_ts,
        last_notified_at=now_ts,
    )
    db.add(new_alert)
    logger.warning(
        "Alert threshold_exceeded dipicu untuk %s (Leq=%.1f, threshold=%.1f).",
        device.device_id,
        measurement.leq_dba_est,
        threshold,
    )
    return new_alert


def evaluate_frozen_sensor_alert(
    db: Session,
    device: Device,
    measurement: Measurement,
    frozen_window: int = 5,
) -> Alert | None:
    """Mendeteksi nilai sensor beku bila N pembacaan berturut-turut identik persis."""
    window_size = max(frozen_window, 2)
    recent_rows = db.scalars(
        select(Measurement)
        .where(Measurement.device_id == device.device_id)
        .order_by(Measurement.ts_utc.desc(), Measurement.seq.desc())
        .limit(window_size)
    ).all()

    now_ts = ensure_utc(measurement.ts_utc) or datetime.now(timezone.utc)
    if len(recent_rows) < window_size:
        return None

    distinct_tuples = {
        (round(r.leq_dba_est, 3), round(r.lmax_dba_est, 3), round(r.lmin_dba_est, 3))
        for r in recent_rows
    }
    if len(distinct_tuples) > 1:
        resolve_active_alerts(db, device.device_id, "sensor_frozen", resolved_at=now_ts)
        return None

    if _get_active_alert(db, device.device_id, "sensor_frozen") is not None:
        return None

    alert = Alert(
        device_id=device.device_id,
        zone_id=device.zone_id,
        alert_type="sensor_frozen",
        status="active",
        severity="warning",
        message=(
            f"Nilai sensor identik selama {window_size} pembacaan berturut-turut "
            f"(Leq={measurement.leq_dba_est:.1f} dBA estimasi). Periksa mikrofon/firmware."
        ),
        value_dba_est=measurement.leq_dba_est,
        threshold_dba_est=None,
        is_simulated=measurement.is_simulated,
        triggered_at=now_ts,
        last_notified_at=now_ts,
    )
    db.add(alert)
    logger.warning("Alert sensor_frozen dipicu untuk %s.", device.device_id)
    return alert


def create_offline_alert_if_needed(
    db: Session,
    device: Device,
    now_utc: datetime | None = None,
    reason: str = "Tidak ada data melebihi batas waktu offline.",
) -> Alert | None:
    """Membuat alert device_offline bila belum ada alert offline yang aktif."""
    if _get_active_alert(db, device.device_id, "device_offline") is not None:
        return None

    now = ensure_utc(now_utc) or datetime.now(timezone.utc)
    latest_measurement = db.scalar(
        select(Measurement)
        .where(Measurement.device_id == device.device_id)
        .order_by(Measurement.ts_utc.desc(), Measurement.seq.desc())
        .limit(1)
    )
    is_sim = latest_measurement.is_simulated if latest_measurement is not None else False

    alert = Alert(
        device_id=device.device_id,
        zone_id=device.zone_id,
        alert_type="device_offline",
        status="active",
        severity="critical",
        message=f"Perangkat '{device.device_id}' offline: {reason}",
        value_dba_est=None,
        threshold_dba_est=None,
        is_simulated=is_sim,
        triggered_at=now,
        last_notified_at=now,
    )
    db.add(alert)
    logger.warning("Alert device_offline dipicu untuk %s (%s).", device.device_id, reason)
    return alert


def check_offline_devices(
    db: Session,
    offline_threshold_minutes: int,
    now_utc: datetime | None = None,
) -> list[Alert]:
    """Memeriksa perangkat aktif yang tidak mengirim data melebihi X menit."""
    now = ensure_utc(now_utc) or datetime.now(timezone.utc)
    cutoff = now - timedelta(minutes=max(offline_threshold_minutes, 1))
    devices = db.scalars(select(Device).where(Device.is_active.is_(True))).all()

    created_alerts: list[Alert] = []
    for device in devices:
        last_seen = ensure_utc(device.last_seen_at)
        if last_seen is None:
            continue
        if last_seen < cutoff:
            device.status = "offline"
            alert = create_offline_alert_if_needed(
                db,
                device,
                now_utc=now,
                reason=f"tidak mengirim data > {offline_threshold_minutes} menit.",
            )
            if alert is not None:
                created_alerts.append(alert)

    if created_alerts or any(d.status == "offline" for d in devices):
        db.commit()
    return created_alerts
