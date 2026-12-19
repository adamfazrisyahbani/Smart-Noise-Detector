"""Skrip CLI opsional untuk mengisi data awal lokasi, zona placeholder, dan akun pengguna."""

import logging

from sqlalchemy import select

from app.config import get_settings
from app.db.models import Device, Location, User, Zone
from app.db.session import SessionLocal
from app.services.auth import hash_password

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("cnms.seed")

# TODO-VERIFY: Seluruh ambang batas awal ini HANYA placeholder pengembangan,
# bukan acuan standar resmi atau kepatuhan regulasi (termasuk KepMenLH 48/1996).
DEFAULT_ZONES = [
    ("Perpustakaan Pusat", "Gedung Perpustakaan", "Ruang Baca", 50.0, "cnms-sim-lib-01"),
    ("Gedung Kuliah A", "Gedung A", "Ruang Kelas", 58.0, "cnms-sim-class-01"),
    ("Kantin Pusat", "Area Kantin", "Area Makan", 70.0, "cnms-sim-canteen-01"),
    ("Gerbang Utama", "Area Gerbang", "Pos Gerbang", 72.0, "cnms-sim-gate-01"),
]


def seed_initial_data() -> None:
    """Membuat lokasi/zona placeholder, perangkat simulator, dan akun admin/viewer."""
    settings = get_settings()
    with SessionLocal() as db:
        for loc_name, building, zone_name, placeholder_db, sim_device_id in DEFAULT_ZONES:
            location = db.scalar(select(Location).where(Location.name == loc_name))
            if location is None:
                location = Location(name=loc_name, building=building)
                db.add(location)
                db.flush()

            zone = db.scalar(
                select(Zone).where(Zone.location_id == location.id, Zone.name == zone_name)
            )
            if zone is None:
                zone = Zone(
                    location_id=location.id,
                    name=zone_name,
                    noise_threshold_dba_est=placeholder_db,
                    consecutive_minutes_n=3,
                    cooldown_minutes=15,
                    threshold_note="TODO-VERIFY: acuan standar belum diverifikasi",
                )
                db.add(zone)
                db.flush()

            sim_device = db.scalar(select(Device).where(Device.device_id == sim_device_id))
            if sim_device is None:
                db.add(
                    Device(
                        device_id=sim_device_id,
                        zone_id=zone.id,
                        name=f"Simulasi {zone_name}",
                        hardware_model="Virtual Simulator (DATA DUMMY)",
                        calibration_offset_db=0.0,
                        calibration_status="uncalibrated",
                        status="unknown",
                        is_active=True,
                    )
                )
                logger.info(
                    "Perangkat virtual '%s' dipetakan ke zona '%s'.",
                    sim_device_id,
                    zone_name,
                )

        for username, password, role in [
            (settings.seed_admin_username, settings.seed_admin_password, "admin"),
            (settings.seed_viewer_username, settings.seed_viewer_password, "viewer"),
        ]:
            if not username or not password or password.startswith("CHANGE_ME"):
                continue
            existing = db.scalar(select(User).where(User.username == username))
            if existing is None:
                db.add(
                    User(
                        username=username,
                        full_name=f"CNMS {role.title()}",
                        password_hash=hash_password(password),
                        role=role,
                        is_active=True,
                    )
                )
                logger.info("Akun seed dibuat untuk username='%s' (role=%s).", username, role)

        db.commit()
    logger.info("Proses seed awal CNMS selesai.")


if __name__ == "__main__":
    seed_initial_data()
