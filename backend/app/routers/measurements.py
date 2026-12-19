"""Router data pengukuran estimasi tingkat suara dengan filter & agregasi menit/jam."""

from collections import defaultdict
from datetime import datetime
import math
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Device, Measurement, User, Zone
from app.db.session import get_db
from app.schemas.api import MeasurementBucketOut, MeasurementOut
from app.services.alerts import ensure_utc
from app.services.auth import require_viewer

router = APIRouter(prefix="/measurements", tags=["measurements"])


def _logarithmic_leq(values: list[float]) -> float:
    """Menghitung rata-rata energi logaritmik Leq dalam dB: 10*log10(mean(10^(L/10)))."""
    linear_energies = [10.0 ** (val / 10.0) for val in values]
    mean_energy = sum(linear_energies) / len(linear_energies)
    return round(10.0 * math.log10(mean_energy), 2)


def _bucket_timestamp(ts: datetime, agg: str) -> datetime:
    """Memotong timestamp UTC ke awal menit atau awal jam."""
    utc_ts = ensure_utc(ts)
    assert utc_ts is not None
    if agg == "minute":
        return utc_ts.replace(second=0, microsecond=0)
    return utc_ts.replace(minute=0, second=0, microsecond=0)


@router.get("", response_model=list[MeasurementOut] | list[MeasurementBucketOut])
def list_measurements(
    device_id: str | None = Query(default=None),
    location_id: int | None = Query(default=None),
    zone_id: int | None = Query(default=None),
    start: datetime | None = Query(default=None),
    end: datetime | None = Query(default=None),
    is_simulated: bool | None = Query(default=None),
    agg: Literal["raw", "minute", "hour"] = Query(default="raw"),
    limit: int = Query(default=500, ge=1, le=5000),
    db: Session = Depends(get_db),
    _: User = Depends(require_viewer),
):
    """Mengambil data estimasi kebisingan dengan filter waktu/lokasi dan agregasi opsional."""
    stmt = select(Measurement).join(Device, Measurement.device_id == Device.device_id)

    if location_id is not None:
        stmt = stmt.join(Zone, Device.zone_id == Zone.id).where(Zone.location_id == location_id)
    if zone_id is not None:
        stmt = stmt.where(Device.zone_id == zone_id)
    if device_id is not None:
        stmt = stmt.where(Measurement.device_id == device_id)
    if is_simulated is not None:
        stmt = stmt.where(Measurement.is_simulated.is_(is_simulated))
    if start is not None:
        stmt = stmt.where(Measurement.ts_utc >= ensure_utc(start))
    if end is not None:
        stmt = stmt.where(Measurement.ts_utc <= ensure_utc(end))

    if agg == "raw":
        rows = db.scalars(
            stmt.order_by(Measurement.ts_utc.desc(), Measurement.seq.desc()).limit(limit)
        ).all()
        return [MeasurementOut.model_validate(row) for row in rows]

    # Untuk agregasi menit/jam, ambil terurut naik agar bucket rapi kronologis
    rows = db.scalars(
        stmt.order_by(Measurement.ts_utc.asc(), Measurement.seq.asc()).limit(limit)
    ).all()

    grouped: dict[tuple[datetime, str, bool], list[Measurement]] = defaultdict(list)
    for row in rows:
        bucket_ts = _bucket_timestamp(row.ts_utc, agg)
        grouped[(bucket_ts, row.device_id, row.is_simulated)].append(row)

    results: list[MeasurementBucketOut] = []
    for (bucket_ts, dev_id, sim_flag), items in sorted(grouped.items()):
        results.append(
            MeasurementBucketOut(
                bucket_start_utc=bucket_ts,
                device_id=dev_id,
                sample_count=len(items),
                leq_dba_est=_logarithmic_leq([m.leq_dba_est for m in items]),
                lmax_dba_est=max(m.lmax_dba_est for m in items),
                lmin_dba_est=min(m.lmin_dba_est for m in items),
                calibration_status=items[-1].calibration_status,
                is_simulated=sim_flag,
            )
        )
    return results
