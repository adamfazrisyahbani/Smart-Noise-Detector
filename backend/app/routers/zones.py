"""Router zona pemantauan dan pengaturan ambang batas per zona."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.db.models import User, Zone
from app.db.session import get_db
from app.schemas.api import ThresholdUpdateRequest, ZoneOut
from app.services.auth import require_admin, require_viewer

router = APIRouter(prefix="/zones", tags=["zones"])


def _to_zone_out(zone: Zone) -> ZoneOut:
    """Mengonversi model Zone ORM ke DTO API."""
    return ZoneOut(
        id=zone.id,
        location_id=zone.location_id,
        location_name=zone.location.name if zone.location is not None else None,
        name=zone.name,
        noise_threshold_dba_est=zone.noise_threshold_dba_est,
        consecutive_minutes_n=zone.consecutive_minutes_n,
        cooldown_minutes=zone.cooldown_minutes,
        threshold_note=zone.threshold_note,
        updated_at=zone.updated_at,
    )


@router.get("", response_model=list[ZoneOut])
def list_zones(
    db: Session = Depends(get_db),
    _: User = Depends(require_viewer),
) -> list[ZoneOut]:
    """Mengambil daftar zona beserta ambang batas masing-masing."""
    zones = db.scalars(
        select(Zone).options(joinedload(Zone.location)).order_by(Zone.id.asc())
    ).all()
    return [_to_zone_out(z) for z in zones]


@router.put("/{zone_id}/threshold", response_model=ZoneOut)
def update_zone_threshold(
    zone_id: int,
    payload: ThresholdUpdateRequest,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
) -> ZoneOut:
    """Memperbarui ambang batas estimasi kebisingan untuk satu zona (khusus admin)."""
    zone = db.scalar(
        select(Zone).options(joinedload(Zone.location)).where(Zone.id == zone_id)
    )
    if zone is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Zona dengan id={zone_id} tidak ditemukan.",
        )

    zone.noise_threshold_dba_est = payload.noise_threshold_dba_est
    zone.consecutive_minutes_n = payload.consecutive_minutes_n
    zone.cooldown_minutes = payload.cooldown_minutes
    zone.threshold_note = payload.threshold_note
    zone.updated_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(zone)
    return _to_zone_out(zone)
