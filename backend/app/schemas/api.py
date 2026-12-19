"""Skema Pydantic untuk request dan response REST API CNMS."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class LoginRequest(BaseModel):
    """Permintaan login pengguna."""

    username: str = Field(..., min_length=1, max_length=64)
    password: str = Field(..., min_length=1, max_length=128)


class UserOut(BaseModel):
    """Informasi profil pengguna tanpa field sensitif."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    full_name: str | None
    role: str
    is_active: bool
    created_at: datetime


class TokenResponse(BaseModel):
    """Respons token JWT setelah login berhasil."""

    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ZoneOut(BaseModel):
    """Informasi zona beserta ambang batas kebisingan (estimasi)."""

    id: int
    location_id: int
    location_name: str | None = None
    name: str
    noise_threshold_dba_est: float | None
    consecutive_minutes_n: int
    cooldown_minutes: int
    threshold_note: str
    updated_at: datetime


class ThresholdUpdateRequest(BaseModel):
    """Permintaan pembaruan ambang batas zona oleh admin."""

    noise_threshold_dba_est: float = Field(..., ge=20.0, le=120.0)
    consecutive_minutes_n: int = Field(default=3, ge=1, le=60)
    cooldown_minutes: int = Field(default=15, ge=0, le=1440)
    threshold_note: str = Field(..., min_length=1, max_length=500)


class DeviceOut(BaseModel):
    """Informasi perangkat sensor beserta status kalibrasi dan konektivitas."""

    id: int
    device_id: str
    zone_id: int | None
    zone_name: str | None = None
    location_id: int | None = None
    location_name: str | None = None
    name: str
    hardware_model: str
    firmware_version: str | None
    calibration_offset_db: float
    calibration_status: str
    last_seen_at: datetime | None
    status: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


class CalibrationUpdateRequest(BaseModel):
    """Permintaan pembaruan parameter kalibrasi perangkat oleh admin."""

    calibration_offset_db: float = Field(..., ge=-50.0, le=50.0)
    calibration_status: Literal["uncalibrated", "single_point", "validated"]
    notes: str | None = Field(default=None, max_length=500)


class MeasurementOut(BaseModel):
    """Data pengukuran estimasi tingkat suara mentah per interval."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    device_id: str
    seq: int
    ts_utc: datetime
    interval_s: int
    leq_dba_est: float
    lmax_dba_est: float
    lmin_dba_est: float
    calibration_status: str
    rssi: int
    uptime_s: int
    firmware_version: str
    is_simulated: bool
    received_at: datetime
    value_label: str = "estimasi"


class MeasurementBucketOut(BaseModel):
    """Data pengukuran hasil agregasi logaritmik per menit atau per jam."""

    bucket_start_utc: datetime
    device_id: str
    sample_count: int
    leq_dba_est: float
    lmax_dba_est: float
    lmin_dba_est: float
    calibration_status: str
    is_simulated: bool
    value_label: str = "estimasi"


class AlertOut(BaseModel):
    """Data peringatan kebisingan, perangkat offline, atau sensor beku."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    device_id: str
    zone_id: int | None
    alert_type: str
    status: str
    severity: str
    message: str
    value_dba_est: float | None
    threshold_dba_est: float | None
    is_simulated: bool
    triggered_at: datetime
    resolved_at: datetime | None
    last_notified_at: datetime | None
