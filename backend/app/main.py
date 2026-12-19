"""Entrypoint aplikasi FastAPI CNMS: REST API, subscriber MQTT, dan pemeriksaan offline."""

import asyncio
from contextlib import asynccontextmanager
import logging

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.session import SessionLocal, get_db
from app.routers import alerts, auth, devices, measurements, zones
from app.services.alerts import check_offline_devices
from app.services.mqtt_subscriber import MqttSubscriberService

logger = logging.getLogger("cnms.main")


async def _offline_monitor_loop(interval_seconds: int, threshold_minutes: int) -> None:
    """Tugas latar periodik untuk mendeteksi perangkat yang berhenti mengirim data."""
    while True:
        await asyncio.sleep(max(interval_seconds, 10))
        try:
            with SessionLocal() as db:
                check_offline_devices(db, offline_threshold_minutes=threshold_minutes)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Kesalahan saat memeriksa perangkat offline: %s", exc)


@asynccontextmanager
async def lifespan(application: FastAPI):
    """Mengelola startup & shutdown subscriber MQTT serta pemantau offline."""
    settings = get_settings()
    mqtt_service = MqttSubscriberService(settings=settings)
    application.state.mqtt_service = mqtt_service
    mqtt_service.start()

    offline_task = asyncio.create_task(
        _offline_monitor_loop(
            settings.offline_check_interval_seconds,
            settings.offline_threshold_minutes,
        )
    )
    try:
        yield
    finally:
        offline_task.cancel()
        try:
            await offline_task
        except asyncio.CancelledError:
            pass
        mqtt_service.stop()


def create_app() -> FastAPI:
    """Factory aplikasi FastAPI untuk memudahkan pengujian dan runtime."""
    settings = get_settings()
    application = FastAPI(
        title="Campus Noise Monitoring System (CNMS) API",
        version="0.2.0",
        description=(
            "API backend CNMS untuk estimasi tingkat kebisingan kampus (MVP). "
            "Seluruh angka dB bersifat estimasi, bukan pengukuran terkalibrasi."
        ),
        lifespan=lifespan,
    )

    origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
    application.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(auth.router)
    application.include_router(devices.router)
    application.include_router(zones.router)
    application.include_router(measurements.router)
    application.include_router(alerts.router)

    @application.get("/health", tags=["health"])
    def health_check(db: Session = Depends(get_db)):
        """Memeriksa kesehatan koneksi database dan status subscriber MQTT."""
        mqtt_svc: MqttSubscriberService | None = getattr(
            application.state, "mqtt_service", None
        )
        if not settings.mqtt_enabled:
            mqtt_status = "disabled"
        elif mqtt_svc is not None and mqtt_svc.is_connected:
            mqtt_status = "connected"
        else:
            mqtt_status = "disconnected"

        try:
            db.execute(text("SELECT 1"))
            return {
                "status": "ok",
                "service": "cnms-backend",
                "db": "connected",
                "mqtt": mqtt_status,
            }
        except SQLAlchemyError:
            return JSONResponse(
                status_code=503,
                content={
                    "status": "error",
                    "service": "cnms-backend",
                    "db": "disconnected",
                    "mqtt": mqtt_status,
                },
            )

    return application


app = create_app()
