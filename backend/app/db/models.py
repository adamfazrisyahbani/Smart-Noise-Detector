"""Model ORM SQLAlchemy untuk seluruh tabel inti CNMS."""

from datetime import datetime, timezone

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utc_now() -> datetime:
    """Mengembalikan waktu UTC saat ini dengan informasi timezone."""
    return datetime.now(timezone.utc)


# Gunakan BigInteger di PostgreSQL dan Integer di SQLite agar autoincrement test berjalan mulus
BigIntPK = BigInteger().with_variant(Integer, "sqlite")


class Location(Base):
    """Area lokasi fisik di kampus (mis. Gedung Perpustakaan, Gedung Kuliah)."""

    __tablename__ = "locations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    building: Mapped[str | None] = mapped_column(String(128), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    zones: Mapped[list["Zone"]] = relationship(
        "Zone", back_populates="location", cascade="all, delete-orphan"
    )


class Zone(Base):
    """Zona pemantauan dengan ambang batas kebisingan masing-masing (bukan angka global)."""

    __tablename__ = "zones"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    location_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("locations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    # Nilai awal wajib berstatus placeholder (TODO-VERIFY: acuan standar belum diverifikasi)
    noise_threshold_dba_est: Mapped[float | None] = mapped_column(Float, nullable=True)
    consecutive_minutes_n: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    cooldown_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=15)
    threshold_note: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="TODO-VERIFY: acuan standar belum diverifikasi",
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    location: Mapped["Location"] = relationship("Location", back_populates="zones")
    devices: Mapped[list["Device"]] = relationship("Device", back_populates="zone")
    alerts: Mapped[list["Alert"]] = relationship("Alert", back_populates="zone")

    __table_args__ = (
        UniqueConstraint("location_id", "name", name="uq_zones_location_name"),
    )


class Device(Base):
    """Node sensor ESP32 (atau perangkat simulasi) beserta parameter kalibrasi."""

    __tablename__ = "devices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    device_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    zone_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("zones.id", ondelete="SET NULL"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    hardware_model: Mapped[str] = mapped_column(
        String(128), nullable=False, default="ESP32 + I2S MEMS"
    )
    firmware_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # Semua konversi ke dB harus memakai parameter kalibrasi per perangkat ini
    calibration_offset_db: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    calibration_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="uncalibrated"
    )
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="unknown")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    zone: Mapped["Zone | None"] = relationship("Zone", back_populates="devices")
    measurements: Mapped[list["Measurement"]] = relationship(
        "Measurement", back_populates="device", cascade="all, delete-orphan"
    )
    alerts: Mapped[list["Alert"]] = relationship(
        "Alert", back_populates="device", cascade="all, delete-orphan"
    )
    maintenance_logs: Mapped[list["MaintenanceLog"]] = relationship(
        "MaintenanceLog", back_populates="device", cascade="all, delete-orphan"
    )


class Measurement(Base):
    """Rekam data estimasi tingkat suara agregat per interval (tanpa audio mentah)."""

    __tablename__ = "measurements"

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    device_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("devices.device_id", ondelete="CASCADE"), nullable=False
    )
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    ts_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    interval_s: Mapped[int] = mapped_column(Integer, nullable=False)
    leq_dba_est: Mapped[float] = mapped_column(Float, nullable=False)
    lmax_dba_est: Mapped[float] = mapped_column(Float, nullable=False)
    lmin_dba_est: Mapped[float] = mapped_column(Float, nullable=False)
    calibration_status: Mapped[str] = mapped_column(String(32), nullable=False)
    rssi: Mapped[int] = mapped_column(Integer, nullable=False)
    uptime_s: Mapped[int] = mapped_column(Integer, nullable=False)
    firmware_version: Mapped[str] = mapped_column(String(64), nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    device: Mapped["Device"] = relationship("Device", back_populates="measurements")

    __table_args__ = (
        # Menjamin idempotensi: pengiriman ulang (device_id, seq) tidak menduplikasi baris
        UniqueConstraint("device_id", "seq", name="uq_measurements_device_seq"),
        Index("ix_measurements_device_ts", "device_id", "ts_utc"),
        Index("ix_measurements_ts_utc", "ts_utc"),
    )


class Alert(Base):
    """Peringatan kebisingan berkepanjangan, perangkat offline, atau anomali sensor."""

    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    device_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("devices.device_id", ondelete="CASCADE"), nullable=False, index=True
    )
    zone_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("zones.id", ondelete="SET NULL"), nullable=True, index=True
    )
    alert_type: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")
    severity: Mapped[str] = mapped_column(String(32), nullable=False, default="warning")
    message: Mapped[str] = mapped_column(Text, nullable=False)
    value_dba_est: Mapped[float | None] = mapped_column(Float, nullable=True)
    threshold_dba_est: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    triggered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_notified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    device: Mapped["Device"] = relationship("Device", back_populates="alerts")
    zone: Mapped["Zone | None"] = relationship("Zone", back_populates="alerts")


class User(Base):
    """Pengguna sistem dengan peran admin atau viewer."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    full_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False, default="viewer")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    maintenance_logs: Mapped[list["MaintenanceLog"]] = relationship(
        "MaintenanceLog", back_populates="performed_by_user"
    )


class MaintenanceLog(Base):
    """Catatan perawatan perangkat dan riwayat perubahan calibration_offset_db."""

    __tablename__ = "maintenance_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    device_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("devices.device_id", ondelete="CASCADE"), nullable=False, index=True
    )
    performed_by_user_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    action_type: Mapped[str] = mapped_column(String(64), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    old_offset_db: Mapped[float | None] = mapped_column(Float, nullable=True)
    new_offset_db: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    device: Mapped["Device"] = relationship("Device", back_populates="maintenance_logs")
    performed_by_user: Mapped["User | None"] = relationship(
        "User", back_populates="maintenance_logs"
    )
