"""Router manajemen perangkat dan parameter kalibrasi per perangkat."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.db.models import Device, MaintenanceLog, User, Zone
from app.db.session import get_db
from app.schemas.api import CalibrationUpdateRequest, DeviceOut
from app.services.auth import require_admin, require_viewer

router = APIRouter(prefix="/devices", tags=["devices"])


def _to_device_out(device: Device) -> DeviceOut:
    """Mengonversi model Device ORM ke DTO API lengkap dengan info zona/lokasi."""
    zone = device.zone
    location = zone.location if zone is not None else None
    return DeviceOut(
        id=device.id,
        device_id=device.device_id,
        zone_id=device.zone_id,
        zone_name=zone.name if zone is not None else None,
        location_id=location.id if location is not None else None,
        location_name=location.name if location is not None else None,
        name=device.name,
        hardware_model=device.hardware_model,
        firmware_version=device.firmware_version,
        calibration_offset_db=device.calibration_offset_db,
        calibration_status=device.calibration_status,
        last_seen_at=device.last_seen_at,
        status=device.status,
        is_active=device.is_active,
        created_at=device.created_at,
        updated_at=device.updated_at,
    )


def _find_device(db: Session, identifier: str) -> Device | None:
    """Mencari perangkat berdasarkan device_id string atau primary key integer."""
    stmt = (
        select(Device)
        .options(joinedload(Device.zone).joinedload(Zone.location))
        .where(Device.device_id == identifier)
    )
    device = db.scalar(stmt)
    if device is None and identifier.isdigit():
        stmt_pk = (
            select(Device)
            .options(joinedload(Device.zone).joinedload(Zone.location))
            .where(Device.id == int(identifier))
        )
        device = db.scalar(stmt_pk)
    return device


@router.get("", response_model=list[DeviceOut])
def list_devices(
    db: Session = Depends(get_db),
    _: User = Depends(require_viewer),
) -> list[DeviceOut]:
    """Mengambil daftar seluruh perangkat sensor beserta status kalibrasinya."""
    devices = db.scalars(
        select(Device)
        .options(joinedload(Device.zone).joinedload(Zone.location))
        .order_by(Device.device_id.asc())
    ).all()
    return [_to_device_out(d) for d in devices]


@router.get("/{device_ref}", response_model=DeviceOut)
def get_device(
    device_ref: str,
    db: Session = Depends(get_db),
    _: User = Depends(require_viewer),
) -> DeviceOut:
    """Mengambil detail satu perangkat berdasarkan device_id atau id."""
    device = _find_device(db, device_ref)
    if device is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Perangkat '{device_ref}' tidak ditemukan.",
        )
    return _to_device_out(device)


@router.patch("/{device_ref}/calibration", response_model=DeviceOut)
def update_device_calibration(
    device_ref: str,
    payload: CalibrationUpdateRequest,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin),
) -> DeviceOut:
    """Memperbarui calibration_offset_db dan status kalibrasi perangkat (khusus admin)."""
    device = _find_device(db, device_ref)
    if device is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Perangkat '{device_ref}' tidak ditemukan.",
        )

    old_offset = device.calibration_offset_db
    device.calibration_offset_db = payload.calibration_offset_db
    device.calibration_status = payload.calibration_status
    device.updated_at = datetime.now(timezone.utc)

    log_entry = MaintenanceLog(
        device_id=device.device_id,
        performed_by_user_id=admin_user.id,
        action_type="calibration_update",
        notes=payload.notes or f"Status kalibrasi diubah menjadi {payload.calibration_status}",
        old_offset_db=old_offset,
        new_offset_db=payload.calibration_offset_db,
    )
    db.add(log_entry)
    db.commit()
    db.refresh(device)
    return _to_device_out(device)
