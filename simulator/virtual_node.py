#!/usr/bin/env python3
"""Virtual Node ESP32 + Mikrofon MEMS I2S (tanpa hardware fisik).

PENTING (Prinsip Kejujuran Teknis):
- Modul DSP Python di file ini adalah CERMIN (MIRROR) dari logika C++ pada
  `firmware/lib/cnms_dsp/cnms_dsp.h` dan `cnms_dsp.cpp`, BUKAN biner firmware
  ESP32 asli.
- Sample rate, koefisien biquad A-weighting, dan calibration_offset_db dibaca
  langsung dari berkas kode/konfigurasi firmware.
- Seluruh pesan yang dipublikasikan bertanda `is_simulated = true` (DATA DUMMY)
  dan berstatus `estimasi`. Tidak ada audio mentah yang dikirim ke MQTT.
"""

from __future__ import annotations

import argparse
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import json
import logging
import math
import os
from pathlib import Path
import random
import re
import time
from typing import Any, Callable

try:
    import paho.mqtt.client as mqtt
except ImportError:  # pragma: no cover - fallback bila dijalankan di env tanpa paho-mqtt
    mqtt = None  # type: ignore[assignment]

logger = logging.getLogger("cnms.virtual_node")

REPO_ROOT = Path(__file__).resolve().parents[1]
DSP_HEADER_PATH = REPO_ROOT / "firmware" / "lib" / "cnms_dsp" / "cnms_dsp.h"
CONFIG_H_PATH = REPO_ROOT / "firmware" / "include" / "config.h"
CONFIG_EXAMPLE_PATH = REPO_ROOT / "firmware" / "include" / "config.example.h"


@dataclass(frozen=True)
class FirmwareSpecs:
    """Spesifikasi DSP & konfigurasi yang dibaca langsung dari sumber firmware."""

    sample_rate_hz: int
    biquad_stages: tuple[tuple[float, float, float, float, float], ...]
    calibration_offset_db: float
    calibration_status: str
    firmware_version: str
    topic_prefix: str
    default_device_id: str
    window_seconds: int
    report_interval_s: int
    config_source: str


def load_firmware_specs(
    dsp_header: Path = DSP_HEADER_PATH,
    config_path: Path | None = None,
) -> FirmwareSpecs:
    """Membaca sample rate, koefisien A-weighting, dan offset kalibrasi dari kode firmware."""
    dsp_text = dsp_header.read_text(encoding="utf-8")

    sr_match = re.search(r"kSampleRateHz\s*=\s*(\d+)\s*;", dsp_text)
    if sr_match is None:
        raise ValueError(f"kSampleRateHz tidak ditemukan pada {dsp_header}")
    sample_rate_hz = int(sr_match.group(1))

    block_match = re.search(
        r"kAWeighting48kStages\[3\]\s*=\s*\{(.*?)\};", dsp_text, flags=re.DOTALL
    )
    if block_match is None:
        raise ValueError(f"kAWeighting48kStages[3] tidak ditemukan pada {dsp_header}")

    rows = re.findall(r"\{([^}]+)\}", block_match.group(1))
    if len(rows) != 3:
        raise ValueError(f"Jumlah stage biquad harus 3, ditemukan {len(rows)}")

    stages = tuple(
        tuple(float(v.strip().rstrip("f")) for v in row.split(","))  # type: ignore[misc]
        for row in rows
    )

    chosen_cfg = config_path or (CONFIG_H_PATH if CONFIG_H_PATH.exists() else CONFIG_EXAMPLE_PATH)
    cfg_text = chosen_cfg.read_text(encoding="utf-8")

    def _macro_str(name: str, default: str) -> str:
        m = re.search(rf'#define\s+{name}\s+"([^"]*)"', cfg_text)
        return m.group(1) if m else default

    def _macro_float(name: str, default: float) -> float:
        m = re.search(rf"#define\s+{name}\s+([+-]?\d+(?:\.\d+)?)f?", cfg_text)
        return float(m.group(1)) if m else default

    def _macro_int(name: str, default: int) -> int:
        m = re.search(rf"#define\s+{name}\s+(\d+)", cfg_text)
        return int(m.group(1)) if m else default

    return FirmwareSpecs(
        sample_rate_hz=sample_rate_hz,
        biquad_stages=stages,  # type: ignore[arg-type]
        calibration_offset_db=_macro_float("CNMS_CALIBRATION_OFFSET_DB", 120.0),
        calibration_status=_macro_str("CNMS_CALIBRATION_STATUS", "uncalibrated"),
        firmware_version=_macro_str("CNMS_FIRMWARE_VERSION", "0.1.0"),
        topic_prefix=_macro_str("CNMS_MQTT_TOPIC_PREFIX", "cnms/v1"),
        default_device_id=_macro_str("CNMS_DEVICE_ID", "cnms-esp32-01"),
        window_seconds=_macro_int("CNMS_WINDOW_SECONDS", 1),
        report_interval_s=_macro_int("CNMS_REPORT_INTERVAL_S", 60),
        config_source=str(chosen_cfg),
    )


# ---------------------------------------------------------------------------
# Emulasi Format Data I2S (24-bit signed two's complement dalam slot 32-bit)
# TODO-VERIFY: Alignment pergeseran bit bergantung konfigurasi driver I2S ESP32.
# ---------------------------------------------------------------------------

def float_to_i2s_24in32(sample: float) -> int:
    """Mengemas sampel ternormalisasi [-1.0, 1.0] ke slot I2S 32-bit (24-bit MSB)."""
    clamped = max(-1.0, min(1.0, float(sample)))
    signed_24 = int(round(clamped * 8388607.0))
    signed_24 = max(-8388608, min(8388607, signed_24))
    return signed_24 << 8


def i2s_24in32_to_float(raw_sample: int) -> float:
    """Cermin Python dari cnms::ConvertI2s24In32ToFloat di firmware/lib/cnms_dsp/cnms_dsp.cpp."""
    signed_24 = raw_sample >> 8
    normalized = float(signed_24) / 8388608.0
    return max(-1.0, min(1.0, normalized))


# ---------------------------------------------------------------------------
# Cermin (Mirror) DSP C++ Firmware
# ---------------------------------------------------------------------------

class BiquadSectionMirror:
    """Cermin Direct Form II Transposed dari cnms::BiquadSection."""

    def __init__(self, coeffs: tuple[float, float, float, float, float]) -> None:
        self.b0, self.b1, self.b2, self.a1, self.a2 = coeffs
        self.z1 = 0.0
        self.z2 = 0.0

    def reset(self) -> None:
        self.z1 = 0.0
        self.z2 = 0.0

    def process(self, x: float) -> float:
        y = self.b0 * x + self.z1
        self.z1 = self.b1 * x - self.a1 * y + self.z2
        self.z2 = self.b2 * x - self.a2 * y
        return y


class AWeightingFilterMirror:
    """Cermin Python dari cnms::AWeightingFilter48k (memakai koefisien cnms_dsp.h)."""

    def __init__(self, stages: tuple[tuple[float, float, float, float, float], ...]) -> None:
        self._stages = [BiquadSectionMirror(c) for c in stages]

    def reset(self) -> None:
        for st in self._stages:
            st.reset()

    def process_sample(self, sample: float) -> float:
        val = sample
        for st in self._stages:
            val = st.process(val)
        return val


@dataclass(frozen=True)
class AggregatedInterval:
    """Hasil agregasi interval laporan DSP (tanpa audio mentah)."""

    leq_dba_est: float
    lmax_dba_est: float
    lmin_dba_est: float
    interval_s: int


class NoiseAggregatorMirror:
    """Cermin Python dari cnms::NoiseAggregator: A-weighting -> RMS 1s -> Leq/Lmax/Lmin."""

    def __init__(
        self,
        specs: FirmwareSpecs,
        window_seconds: int = 1,
        report_interval_s: int = 60,
        calibration_offset_db: float | None = None,
    ) -> None:
        self.sample_rate_hz = specs.sample_rate_hz
        self.samples_per_window = max(1, specs.sample_rate_hz * max(1, window_seconds))
        self.windows_per_report = max(1, report_interval_s // max(1, window_seconds))
        self.report_interval_s = max(1, report_interval_s)
        self.calibration_offset_db = (
            specs.calibration_offset_db
            if calibration_offset_db is None
            else float(calibration_offset_db)
        )
        self._filter = AWeightingFilterMirror(specs.biquad_stages)

    def reset(self) -> None:
        self._filter.reset()

    def process_i2s_frames(self, raw_i2s_frames: list[int]) -> list[AggregatedInterval]:
        """Memproses daftar frame I2S 32-bit menjadi daftar laporan interval."""
        window_energies: list[float] = []
        sum_sq = 0.0
        count = 0

        # Local binding mempercepat loop 48 kHz di Python murni
        stages = self._filter._stages
        s0, s1, s2 = stages[0], stages[1], stages[2]
        b0_0, b1_0, b2_0, a1_0, a2_0 = s0.b0, s0.b1, s0.b2, s0.a1, s0.a2
        b0_1, b1_1, b2_1, a1_1, a2_1 = s1.b0, s1.b1, s1.b2, s1.a1, s1.a2
        b0_2, b1_2, b2_2, a1_2, a2_2 = s2.b0, s2.b1, s2.b2, s2.a1, s2.a2
        z1_0, z2_0 = s0.z1, s0.z2
        z1_1, z2_1 = s1.z1, s1.z2
        z1_2, z2_2 = s2.z1, s2.z2

        spw = self.samples_per_window
        offset_db = self.calibration_offset_db
        inv_24 = 1.0 / 8388608.0

        for raw in raw_i2s_frames:
            x = (raw >> 8) * inv_24
            if x > 1.0:
                x = 1.0
            elif x < -1.0:
                x = -1.0

            y0 = b0_0 * x + z1_0
            z1_0 = b1_0 * x - a1_0 * y0 + z2_0
            z2_0 = b2_0 * x - a2_0 * y0

            y1 = b0_1 * y0 + z1_1
            z1_1 = b1_1 * y0 - a1_1 * y1 + z2_1
            z2_1 = b2_1 * y0 - a2_1 * y1

            y2 = b0_2 * y1 + z1_2
            z1_2 = b1_2 * y1 - a1_2 * y2 + z2_2
            z2_2 = b2_2 * y1 - a2_2 * y2

            sum_sq += y2 * y2
            count += 1

            if count >= spw:
                rms = math.sqrt(max(sum_sq / count, 1e-18))
                leq_1s = 20.0 * math.log10(rms) + offset_db
                window_energies.append(leq_1s)
                sum_sq = 0.0
                count = 0

        s0.z1, s0.z2 = z1_0, z2_0
        s1.z1, s1.z2 = z1_1, z2_1
        s2.z1, s2.z2 = z1_2, z2_2

        reports: list[AggregatedInterval] = []
        wpr = self.windows_per_report
        for start in range(0, len(window_energies) - wpr + 1, wpr):
            chunk = window_energies[start : start + wpr]
            mean_energy = sum(10.0 ** (val / 10.0) for val in chunk) / len(chunk)
            reports.append(
                AggregatedInterval(
                    leq_dba_est=round(10.0 * math.log10(max(mean_energy, 1e-18)), 2),
                    lmax_dba_est=round(max(chunk), 2),
                    lmin_dba_est=round(min(chunk), 2),
                    interval_s=self.report_interval_s,
                )
            )
        return reports


# ---------------------------------------------------------------------------
# Generator Sinyal Audio Sintetis (pada sample_rate_hz firmware)
# ---------------------------------------------------------------------------

def _target_rms(target_dba: float, calibration_offset_db: float) -> float:
    return 10.0 ** ((target_dba - calibration_offset_db) / 20.0)


def synthesize_signal_samples(
    kind: str,
    duration_s: float,
    sample_rate_hz: int,
    target_dba: float,
    calibration_offset_db: float,
    freq_hz: float = 1000.0,
    rng: random.Random | None = None,
) -> list[float]:
    """Membangkitkan sinyal audio sintetis pada sample_rate firmware dengan tingkat terukur."""
    total = max(1, int(round(duration_s * sample_rate_hz)))
    rms_target = _target_rms(target_dba, calibration_offset_db)
    gen = rng or random.Random(42)

    if kind == "nada_1khz" or kind == "tone":
        amp = rms_target * math.sqrt(2.0)
        two_pi_f = 2.0 * math.pi * freq_hz / sample_rate_hz
        return [max(-1.0, min(1.0, amp * math.sin(two_pi_f * n))) for n in range(total)]

    if kind == "hening":
        # Derau ruangan rendah + komponen 500 Hz lembut
        raw = [
            0.7 * gen.gauss(0.0, 1.0) + 0.3 * math.sin(2.0 * math.pi * 1000.0 * n / sample_rate_hz)
            for n in range(total)
        ]
    elif kind == "percakapan":
        # Noise berwarna (filter low-pass 1-pole + modulasi vokal ~350-1400 Hz)
        raw = []
        lp = 0.0
        for n in range(total):
            white = gen.gauss(0.0, 1.0)
            lp = 0.85 * lp + 0.15 * white
            speech_mod = 0.65 + 0.35 * math.sin(2.0 * math.pi * 3.5 * n / sample_rate_hz)
            tone_formant = 0.35 * math.sin(2.0 * math.pi * 850.0 * n / sample_rate_hz)
            raw.append((lp + tone_formant) * speech_mod)
    elif kind in {"lonjakan", "bising_lama"}:
        # Kebisingan broadband berwarna dominan mid-high (area sensitif A-weighting)
        raw = []
        lp = 0.0
        for n in range(total):
            white = gen.gauss(0.0, 1.0)
            lp = 0.60 * lp + 0.40 * white
            raw.append(lp + 0.45 * math.sin(2.0 * math.pi * 1200.0 * n / sample_rate_hz))
    else:
        raise ValueError(f"Jenis sinyal sintetis tidak dikenal: {kind}")

    # Normalisasi RMS persis ke rms_target
    cur_rms = math.sqrt(max(sum(v * v for v in raw) / len(raw), 1e-18))
    scale = rms_target / cur_rms
    return [max(-1.0, min(1.0, v * scale)) for v in raw]


# ---------------------------------------------------------------------------
# Ring Buffer Offline Terbatas & Siklus Hidup Virtual Node
# ---------------------------------------------------------------------------

class BoundedOfflineRingBuffer:
    """Cermin Python dari OfflineRingQueue / LittleFS ring buffer berbatas ukuran."""

    def __init__(self, capacity: int = 720) -> None:
        if capacity < 1:
            raise ValueError("Kapasitas ring buffer minimal 1.")
        self.capacity = capacity
        self._queue: deque[dict[str, Any]] = deque(maxlen=capacity)
        self.overflow_count = 0

    def push(self, payload: dict[str, Any]) -> bool:
        """Menambahkan payload agregat; menimpa paling lama bila penuh."""
        overwrote = len(self._queue) == self.capacity
        if overwrote:
            self.overflow_count += 1
        self._queue.append(payload)
        return not overwrote

    def peek_all(self) -> list[dict[str, Any]]:
        return list(self._queue)

    def pop_left(self) -> dict[str, Any] | None:
        return self._queue.popleft() if self._queue else None

    def __len__(self) -> int:
        return len(self._queue)


class MqttNodeTransport:
    """Transport MQTT paho-mqtt dengan dukungan Last-Will dan reconnect."""

    def __init__(
        self,
        device_id: str,
        topic_prefix: str,
        broker: str,
        port: int,
        username: str = "",
        password: str = "",
        dry_run: bool = False,
    ) -> None:
        self.device_id = device_id
        self.status_topic = f"{topic_prefix.rstrip('/')}/{device_id}/status"
        self.measurement_topic = f"{topic_prefix.rstrip('/')}/{device_id}/measurement"
        self.broker = broker
        self.port = port
        self.username = username
        self.password = password
        self.dry_run = dry_run
        self.connected = False
        self._client: Any = None

    def connect(self) -> bool:
        if self.dry_run:
            self.connected = True
            print(f"[DRY-RUN] {self.status_topic} -> online (LWT=offline)")
            return True
        if mqtt is None:
            raise RuntimeError("paho-mqtt tidak terpasang di environment Python ini.")

        client = mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id=f"cnms-vnode-{self.device_id}",
        )
        if self.username:
            client.username_pw_set(self.username, self.password)
        client.will_set(self.status_topic, payload="offline", qos=1, retain=True)
        client.connect(self.broker, self.port, keepalive=60)
        client.loop_start()
        self._client = client
        self.connected = True
        self.publish_status("online")
        return True

    def disconnect(self, unexpected: bool = False) -> None:
        if self.dry_run:
            if unexpected:
                print(f"[DRY-RUN] {self.status_topic} -> offline (simulasi LWT putus mendadak)")
            self.connected = False
            return
        if self._client is not None:
            if unexpected:
                # Simulasikan LWT offline sebelum memutus loop
                self.publish_status("offline")
            self._client.loop_stop()
            self._client.disconnect()
            self._client = None
        self.connected = False

    def publish_status(self, status_val: str) -> bool:
        if self.dry_run:
            print(f"[DRY-RUN] {self.status_topic} -> {status_val}")
            return True
        if not self.connected or self._client is None:
            return False
        info = self._client.publish(self.status_topic, payload=status_val, qos=1, retain=True)
        info.wait_for_publish(timeout=5.0)
        return True

    def publish_measurement(self, payload: dict[str, Any]) -> bool:
        if not self.connected:
            return False
        payload_str = json.dumps(payload, ensure_ascii=False)
        if self.dry_run:
            print(f"[DRY-RUN] {self.measurement_topic} -> {payload_str}")
            return True
        if self._client is None:
            return False
        info = self._client.publish(self.measurement_topic, payload=payload_str, qos=1, retain=False)
        info.wait_for_publish(timeout=5.0)
        return True


class VirtualEsp32Node:
    """Simulasi node ESP32 + INMP441 end-to-end dengan offline ring buffer dan reconnect."""

    def __init__(
        self,
        specs: FirmwareSpecs,
        device_id: str = "cnms-vnode-01",
        transport: MqttNodeTransport | None = None,
        publish_fn: Callable[[str, dict[str, Any] | str], bool] | None = None,
        buffer_capacity: int = 720,
        start_seq: int = 1,
        calibration_offset_db: float | None = None,
        window_seconds: int = 1,
        report_interval_s: int = 5,
    ) -> None:
        self.specs = specs
        self.device_id = device_id
        self.transport = transport
        self.publish_fn = publish_fn
        self.ring_buffer = BoundedOfflineRingBuffer(capacity=buffer_capacity)
        self.seq = start_seq
        self.uptime_s = 0
        self.online = False
        self.restart_count = 0
        self.window_seconds = window_seconds
        self.report_interval_s = report_interval_s
        self.aggregator = NoiseAggregatorMirror(
            specs=specs,
            window_seconds=window_seconds,
            report_interval_s=report_interval_s,
            calibration_offset_db=calibration_offset_db,
        )

    def connect(self) -> None:
        self.online = True
        if self.transport is not None:
            self.transport.connect()
        elif self.publish_fn is not None:
            self.publish_fn(
                f"{self.specs.topic_prefix}/{self.device_id}/status",
                "online",
            )
        self.flush_offline_buffer()

    def simulate_disconnect(self, unexpected: bool = True) -> None:
        """Memutus koneksi untuk menguji LWT offline dan antrean LittleFS ring buffer."""
        self.online = False
        if self.transport is not None:
            self.transport.disconnect(unexpected=unexpected)
        elif self.publish_fn is not None and unexpected:
            self.publish_fn(
                f"{self.specs.topic_prefix}/{self.device_id}/status",
                "offline",
            )

    def simulate_restart(self) -> None:
        """Simulasi reboot ESP32: uptime_s kembali ke 0, namun seq persisten & filter di-reset."""
        self.restart_count += 1
        self.uptime_s = 0
        self.aggregator.reset()
        self.simulate_disconnect(unexpected=False)

    def send_heartbeat(self) -> bool:
        """Mengirim status heartbeat online ke topik LWT/status."""
        if not self.online:
            return False
        if self.transport is not None:
            return self.transport.publish_status("online")
        if self.publish_fn is not None:
            return self.publish_fn(
                f"{self.specs.topic_prefix}/{self.device_id}/status",
                "online",
            )
        return True

    def _emit_payload(self, payload: dict[str, Any]) -> bool:
        if not self.online:
            return False
        if self.transport is not None:
            return self.transport.publish_measurement(payload)
        if self.publish_fn is not None:
            return self.publish_fn(
                f"{self.specs.topic_prefix}/{self.device_id}/measurement",
                payload,
            )
        return True

    def flush_offline_buffer(self) -> int:
        """Mengirim ulang seluruh isi ring buffer secara berurutan menurut seq."""
        flushed = 0
        while self.online and len(self.ring_buffer) > 0:
            item = self.ring_buffer.peek_all()[0]
            if not self._emit_payload(item):
                break
            self.ring_buffer.pop_left()
            flushed += 1
        return flushed

    def process_audio_stage(
        self,
        kind: str,
        target_dba: float,
        ts_utc: datetime | None = None,
        rssi: int = -59,
        freq_hz: float = 1000.0,
        rng: random.Random | None = None,
    ) -> list[dict[str, Any]]:
        """Membangkitkan audio sintetis -> emulasi I2S 24-in-32 -> DSP mirror -> MQTT/buffer."""
        samples = synthesize_signal_samples(
            kind=kind,
            duration_s=float(self.report_interval_s),
            sample_rate_hz=self.specs.sample_rate_hz,
            target_dba=target_dba,
            calibration_offset_db=self.aggregator.calibration_offset_db,
            freq_hz=freq_hz,
            rng=rng,
        )
        # Emulasi konversi ADC -> frame I2S 32-bit (24-bit MSB) sebelum masuk DSP
        i2s_frames = [float_to_i2s_24in32(s) for s in samples]
        reports = self.aggregator.process_i2s_frames(i2s_frames)

        base_ts = (ts_utc or datetime.now(timezone.utc)).astimezone(timezone.utc)
        emitted_payloads: list[dict[str, Any]] = []
        for idx, rep in enumerate(reports):
            self.uptime_s += rep.interval_s
            rec_ts = base_ts + timedelta(seconds=idx * rep.interval_s)
            payload = {
                "schema_version": 1,
                "device_id": self.device_id,
                "seq": self.seq,
                "ts_utc": rec_ts.isoformat().replace("+00:00", "Z"),
                "interval_s": rep.interval_s,
                "leq_dba_est": rep.leq_dba_est,
                "lmax_dba_est": rep.lmax_dba_est,
                "lmin_dba_est": rep.lmin_dba_est,
                "calibration_status": self.specs.calibration_status,
                "rssi": rssi,
                "uptime_s": self.uptime_s,
                "firmware_version": f"{self.specs.firmware_version}-vnode",
                "is_simulated": True,
            }
            self.seq += 1
            emitted_payloads.append(payload)

            if not self._emit_payload(payload):
                self.ring_buffer.push(payload)

        return emitted_payloads


def run_end_to_end_demo(
    node: VirtualEsp32Node,
    seed: int = 42,
    delay_s: float = 0.2,
) -> list[dict[str, Any]]:
    """Menjalankan skenario lengkap: hening, percakapan, nada 1kHz, lonjakan, putus->buffer->pulih, restart, bising lama."""
    rng = random.Random(seed)
    all_generated: list[dict[str, Any]] = []
    now_utc = datetime.now(timezone.utc).replace(microsecond=0)
    # Mulai mundur agar seluruh timestamp valid terhadap future-skew backend
    cursor_ts = now_utc - timedelta(minutes=12)

    stages = [
        ("hening", 42.0, 1000.0, True, "Hening ruang tenang"),
        ("percakapan", 59.0, 1000.0, True, "Percakapan (noise berwarna)"),
        ("nada_1khz", 74.0, 1000.0, True, "Nada uji 1 kHz"),
        ("lonjakan", 82.0, 1000.0, True, "Lonjakan sesaat"),
        ("percakapan", 57.0, 1000.0, False, "Offline buffer #1 (koneksi putus)"),
        ("bising_lama", 69.0, 1000.0, False, "Offline buffer #2 (koneksi putus)"),
        ("bising_lama", 71.0, 1000.0, True, "Pulih online & bising berkepanjangan"),
    ]

    node.connect()
    was_online = True
    for idx, (kind, target_db, freq, should_be_online, label) in enumerate(stages):
        if should_be_online and not was_online:
            node.connect()
            node.send_heartbeat()
        elif not should_be_online and was_online:
            node.simulate_disconnect(unexpected=True)
        was_online = should_be_online

        # Simulasikan restart perangkat sesaat sebelum tahap terakhir (seq tetap lanjut, uptime reset)
        if idx == len(stages) - 1:
            node.simulate_restart()
            node.connect()

        step_ts = cursor_ts + timedelta(seconds=idx * node.report_interval_s)
        generated = node.process_audio_stage(
            kind=kind,
            target_dba=target_db,
            ts_utc=step_ts,
            rssi=rng.randint(-70, -52),
            freq_hz=freq,
            rng=rng,
        )
        all_generated.extend(generated)
        logger.info("[%s] Leq=%.2f dBA est | online=%s | buffer=%d", label, generated[-1]["leq_dba_est"], node.online, len(node.ring_buffer))
        if delay_s > 0:
            time.sleep(delay_s)

    node.flush_offline_buffer()
    return all_generated


def run_loop_demo(node: VirtualEsp32Node, seed: int = 42, delay_s: float = 3.0) -> None:
    """Streaming virtual node berkelanjutan dengan sintesis audio -> DSP mirror -> MQTT."""
    rng = random.Random(seed)
    cycle = [
        ("hening", 43.0),
        ("percakapan", 58.0),
        ("nada_1khz", 64.0),
        ("lonjakan", 79.0),
        ("bising_lama", 68.0),
        ("bising_lama", 70.0),
    ]
    node.connect()
    tick = 0
    try:
        while True:
            kind, base_db = cycle[tick % len(cycle)]
            jitter = rng.uniform(-1.5, 1.5)
            node.process_audio_stage(
                kind=kind,
                target_dba=base_db + jitter,
                ts_utc=datetime.now(timezone.utc),
                rssi=rng.randint(-70, -53),
                rng=rng,
            )
            if tick % 3 == 0:
                node.send_heartbeat()
            tick += 1
            if delay_s > 0:
                time.sleep(delay_s)
    except KeyboardInterrupt:
        logger.info("Virtual node dihentikan oleh pengguna.")
    finally:
        node.simulate_disconnect(unexpected=False)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Virtual Node ESP32 + I2S (cermin DSP firmware, DATA DUMMY is_simulated=true)."
    )
    parser.add_argument(
        "--mode",
        choices=["end_to_end", "loop"],
        default="end_to_end",
        help="end_to_end = jalankan seluruh skenario uji sekali jalan; loop = streaming berkelanjutan.",
    )
    parser.add_argument("--device-id", default="cnms-vnode-01", help="device_id virtual node.")
    parser.add_argument("--broker", default=os.getenv("MQTT_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.getenv("MQTT_PORT", "1883")))
    parser.add_argument("--interval-s", type=int, default=3, help="Durasi interval agregasi (detik) untuk demo cepat.")
    parser.add_argument("--delay", type=float, default=0.2, help="Jeda antar tahap (detik).")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    args = parse_args(argv)
    specs = load_firmware_specs()
    transport = MqttNodeTransport(
        device_id=args.device_id,
        topic_prefix=specs.topic_prefix,
        broker=args.broker,
        port=args.port,
        username=os.getenv("MQTT_USERNAME", ""),
        password=os.getenv("MQTT_PASSWORD", ""),
        dry_run=args.dry_run,
    )
    initial_seq = 1 if args.mode == "end_to_end" else max(100, int(time.time()) - 1700000000)
    node = VirtualEsp32Node(
        specs=specs,
        device_id=args.device_id,
        transport=transport,
        start_seq=initial_seq,
        window_seconds=specs.window_seconds,
        report_interval_s=args.interval_s,
    )

    logger.info(
        "Virtual node memakai sample_rate=%d Hz, offset=%.1f dB dari %s (CERMIN DSP firmware).",
        specs.sample_rate_hz,
        specs.calibration_offset_db,
        specs.config_source,
    )
    if args.mode == "loop":
        run_loop_demo(node, seed=args.seed, delay_s=args.delay)
        return 0

    generated = run_end_to_end_demo(node, seed=args.seed, delay_s=args.delay)
    logger.info("Selesai: %d payload diterbitkan (is_simulated=true).", len(generated))
    if transport.connected:
        transport.disconnect(unexpected=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
