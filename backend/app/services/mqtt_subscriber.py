"""Subscriber MQTT background untuk menerima data sensor & status LWT."""

import logging

import paho.mqtt.client as mqtt

from app.config import Settings, get_settings
from app.db.session import SessionLocal
from app.services.ingest import ingest_measurement_payload, ingest_status_message

logger = logging.getLogger("cnms.mqtt")


class MqttSubscriberService:
    """Mengelola koneksi paho-mqtt non-blocking dan meneruskan pesan ke ingest."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._connected = False
        self._client = mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id="cnms-backend-subscriber",
        )
        if self.settings.mqtt_username:
            self._client.username_pw_set(
                self.settings.mqtt_username, self.settings.mqtt_password
            )
        self._client.on_connect = self._on_connect
        self._client.on_disconnect = self._on_disconnect
        self._client.on_message = self._on_message
        self._client.reconnect_delay_set(min_delay=1, max_delay=30)

    @property
    def is_connected(self) -> bool:
        """Mengembalikan True bila klien sedang terhubung ke broker Mosquitto."""
        return self._connected

    def start(self) -> None:
        """Memulai koneksi asinkron ke broker MQTT tanpa memblokir startup FastAPI."""
        if not self.settings.mqtt_enabled:
            logger.info("Subscriber MQTT dinonaktifkan melalui konfigurasi.")
            return
        try:
            self._client.connect_async(
                self.settings.mqtt_host,
                self.settings.mqtt_port,
                keepalive=60,
            )
            self._client.loop_start()
            logger.info(
                "Subscriber MQTT dimulai menuju %s:%d",
                self.settings.mqtt_host,
                self.settings.mqtt_port,
            )
        except OSError as exc:
            logger.warning("Gagal menginisiasi koneksi MQTT: %s", exc)

    def stop(self) -> None:
        """Menghentikan loop MQTT secara bersih saat aplikasi mati."""
        try:
            self._client.loop_stop()
            self._client.disconnect()
        except Exception as exc:  # noqa: BLE001
            logger.debug("Peringatan saat menutup koneksi MQTT: %s", exc)
        self._connected = False

    def _on_connect(self, client, userdata, flags, reason_code, properties=None) -> None:
        if reason_code == 0:
            self._connected = True
            prefix = self.settings.mqtt_topic_prefix.rstrip("/")
            client.subscribe(f"{prefix}/+/measurement", qos=1)
            client.subscribe(f"{prefix}/+/status", qos=1)
            logger.info("Terhubung ke broker MQTT; berlangganan topik %s/+/...", prefix)
        else:
            self._connected = False
            logger.warning("Koneksi MQTT gagal dengan kode: %s", reason_code)

    def _on_disconnect(
        self, client, userdata, disconnect_flags, reason_code, properties=None
    ) -> None:
        self._connected = False
        logger.warning("Koneksi MQTT terputus (reason_code=%s).", reason_code)

    def _on_message(self, client, userdata, msg: mqtt.MQTTMessage) -> None:
        prefix = self.settings.mqtt_topic_prefix.rstrip("/")
        parts = msg.topic.split("/")
        prefix_parts = prefix.split("/")
        if len(parts) != len(prefix_parts) + 2:
            logger.warning("Format topik MQTT tidak dikenali: %s", msg.topic)
            return

        topic_device_id = parts[-2]
        message_kind = parts[-1]

        with SessionLocal() as db:
            try:
                if message_kind == "measurement":
                    ingest_measurement_payload(
                        db,
                        msg.payload,
                        topic_device_id=topic_device_id,
                        settings=self.settings,
                    )
                elif message_kind == "status":
                    ingest_status_message(db, topic_device_id, msg.payload)
            except Exception as exc:  # noqa: BLE001
                db.rollback()
                logger.exception("Kesalahan memproses pesan MQTT topik %s: %s", msg.topic, exc)
