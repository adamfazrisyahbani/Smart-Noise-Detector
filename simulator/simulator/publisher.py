"""Publisher MQTT untuk mengirimkan event simulator ke broker Mosquitto."""

from datetime import datetime, timezone
import json
import logging
import random
import time

import paho.mqtt.client as mqtt

from simulator.scenarios import (
    SimulatedEvent,
    VIRTUAL_DEVICES,
    _build_measurement_payload,
)

logger = logging.getLogger("cnms.simulator.publisher")


class MqttScenarioPublisher:
    """Klien paho-mqtt sederhana untuk menerbitkan event simulator ber-QoS 1."""

    def __init__(
        self,
        broker: str = "localhost",
        port: int = 1883,
        username: str = "",
        password: str = "",
        dry_run: bool = False,
    ) -> None:
        self.broker = broker
        self.port = port
        self.username = username
        self.password = password
        self.dry_run = dry_run
        self._client: mqtt.Client | None = None

    def __enter__(self) -> "MqttScenarioPublisher":
        if not self.dry_run:
            client = mqtt.Client(
                callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
                client_id="cnms-scenario-simulator",
            )
            if self.username:
                client.username_pw_set(self.username, self.password)
            client.connect(self.broker, self.port, keepalive=60)
            client.loop_start()
            self._client = client
            logger.info("Terhubung ke broker MQTT %s:%d", self.broker, self.port)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        if self._client is not None:
            self._client.loop_stop()
            self._client.disconnect()
            self._client = None

    def publish_event(self, event: SimulatedEvent) -> None:
        """Menerbitkan satu event measurement/status ke MQTT atau stdout pada mode dry-run."""
        payload_str = (
            json.dumps(event.payload, ensure_ascii=False)
            if isinstance(event.payload, dict)
            else str(event.payload)
        )
        retain = event.kind == "status"

        if self.dry_run:
            print(f"[DRY-RUN] [{event.scenario_name}] {event.topic} -> {payload_str}")
            return

        assert self._client is not None
        info = self._client.publish(event.topic, payload=payload_str, qos=1, retain=retain)
        info.wait_for_publish(timeout=5.0)
        logger.info(
            "Terkirim [%s] %s (%s)",
            event.scenario_name,
            event.topic,
            event.description,
        )


def run_once(
    publisher: MqttScenarioPublisher,
    events: list[SimulatedEvent],
    delay_seconds: float = 0.2,
) -> int:
    """Mengirim daftar event skenario sekali jalan dan mengembalikan jumlah pesan terkirim."""
    sent = 0
    for event in events:
        publisher.publish_event(event)
        sent += 1
        if delay_seconds > 0:
            time.sleep(delay_seconds)
    return sent


def run_continuous_loop(
    publisher: MqttScenarioPublisher,
    seed: int = 42,
    topic_prefix: str = "cnms/v1",
    delay_seconds: float = 5.0,
    start_seq: int | None = None,
) -> None:
    """Mengirim DATA DUMMY berkelanjutan untuk pemantauan live dashboard (Ctrl+C untuk berhenti)."""
    rng = random.Random(seed)
    # Gunakan basis waktu epoch agar seq tidak bentrok setelah restart container
    base_seq = start_seq if start_seq is not None else max(100, int(time.time()) - 1700000000)
    seq_by_device = {dev["device_id"]: base_seq for dev in VIRTUAL_DEVICES}
    tick = 0

    try:
        while True:
            now_utc = datetime.now(timezone.utc)
            for dev in VIRTUAL_DEVICES:
                device_id = dev["device_id"]
                seq_by_device[device_id] += 1
                seq = seq_by_device[device_id]

                # Variasi realistis: perpustakaan tenang, kelas sesekali ramai, kantin sedang, gerbang ramai
                base = dev["placeholder_threshold_dba_est"] - 8.0
                if device_id == "cnms-sim-class-01" and 6 <= (tick % 12) <= 9:
                    base = dev["placeholder_threshold_dba_est"] + 8.0
                leq = max(25.0, min(110.0, base + rng.uniform(-2.5, 3.5)))

                payload = _build_measurement_payload(
                    device_id=device_id,
                    seq=seq,
                    ts_utc=now_utc,
                    leq_dba_est=leq,
                    rssi=rng.randint(-75, -50),
                    uptime_s=3600 + tick * 60,
                )
                event = SimulatedEvent(
                    scenario_name="live_loop",
                    device_id=device_id,
                    kind="measurement",
                    topic=f"{topic_prefix}/{device_id}/measurement",
                    payload=payload,
                    description="DATA DUMMY streaming berkelanjutan",
                )
                publisher.publish_event(event)
            tick += 1
            if delay_seconds > 0:
                time.sleep(delay_seconds)
    except KeyboardInterrupt:
        logger.info("Simulator loop dihentikan oleh pengguna.")
