"""Router daftar peringatan (alert center)."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Alert, User
from app.db.session import get_db
from app.schemas.api import AlertOut
from app.services.auth import require_viewer

router = APIRouter(prefix="/alerts", tags=["alerts"])


@router.get("", response_model=list[AlertOut])
def list_alerts(
    status: str | None = Query(default=None),
    device_id: str | None = Query(default=None),
    alert_type: str | None = Query(default=None),
    is_simulated: bool | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=1000),
    db: Session = Depends(get_db),
    _: User = Depends(require_viewer),
) -> list[AlertOut]:
    """Mengambil riwayat dan alert aktif berdasarkan filter opsional."""
    stmt = select(Alert)
    if status is not None:
        stmt = stmt.where(Alert.status == status)
    if device_id is not None:
        stmt = stmt.where(Alert.device_id == device_id)
    if alert_type is not None:
        stmt = stmt.where(Alert.alert_type == alert_type)
    if is_simulated is not None:
        stmt = stmt.where(Alert.is_simulated.is_(is_simulated))

    rows = db.scalars(stmt.order_by(Alert.triggered_at.desc()).limit(limit)).all()
    return [AlertOut.model_validate(row) for row in rows]
