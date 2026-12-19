"""Kontrak validasi Payload JSON MQTT v1 sesuai docs/PAYLOAD.md."""

from datetime import datetime, timedelta, timezone
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

# TODO-VERIFY: Batas awal rentang wajar dBA dan toleransi timestamp masa depan;
# sesuaikan setelah uji nyata dengan perangkat fisik.
MIN_VALID_DBA_EST = 20.0
MAX_VALID_DBA_EST = 120.0
MAX_FUTURE_SKEW_SECONDS = 300


class MeasurementPayloadV1(BaseModel):
    """Skema pesan pengukuran MQTT v1 dari ESP32 maupun simulator."""

    schema_version: Literal[1]
    device_id: str = Field(..., min_length=1, max_length=64)
    seq: int = Field(..., ge=0)
    ts_utc: datetime
    interval_s: int = Field(..., gt=0, le=86400)
    leq_dba_est: float = Field(..., ge=MIN_VALID_DBA_EST, le=MAX_VALID_DBA_EST)
    lmax_dba_est: float = Field(..., ge=MIN_VALID_DBA_EST, le=MAX_VALID_DBA_EST)
    lmin_dba_est: float = Field(..., ge=MIN_VALID_DBA_EST, le=MAX_VALID_DBA_EST)
    calibration_status: Literal["uncalibrated", "single_point", "validated"]
    rssi: int = Field(..., ge=-120, le=0)
    uptime_s: int = Field(..., ge=0)
    firmware_version: str = Field(..., min_length=1, max_length=64)
    is_simulated: bool

    @field_validator("device_id", "firmware_version")
    @classmethod
    def strip_and_require_non_blank(cls, value: str) -> str:
        """Memastikan string pengenal tidak kosong atau hanya berisi spasi."""
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Nilai tidak boleh kosong.")
        return cleaned

    @field_validator("ts_utc")
    @classmethod
    def validate_utc_and_not_far_future(cls, value: datetime) -> datetime:
        """Memastikan timestamp memiliki timezone dan tidak jauh di masa depan."""
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("ts_utc wajib menyertakan informasi timezone UTC (ISO 8601).")

        now_utc = datetime.now(timezone.utc)
        if value.astimezone(timezone.utc) > now_utc + timedelta(seconds=MAX_FUTURE_SKEW_SECONDS):
            raise ValueError(
                f"ts_utc melebihi toleransi masa depan ({MAX_FUTURE_SKEW_SECONDS} detik)."
            )
        return value.astimezone(timezone.utc)

    @model_validator(mode="after")
    def validate_dba_ordering(self) -> "MeasurementPayloadV1":
        """Memastikan hubungan statistik lmin_dba_est <= leq_dba_est <= lmax_dba_est."""
        if not (self.lmin_dba_est <= self.leq_dba_est <= self.lmax_dba_est):
            raise ValueError(
                "Statistik tidak konsisten: wajib memenuhi lmin_dba_est <= leq_dba_est <= lmax_dba_est."
            )
        return self
