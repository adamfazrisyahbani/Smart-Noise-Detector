"""Generator skenario DATA DUMMY deterministik untuk 4 perangkat virtual CNMS."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import random
from typing import Any

# 4 perangkat virtual (rentang 3-5 perangkat sesuai standar simulator CNMS)
VIRTUAL_DEVICES = [
    {
        "device_id": "cnms-sim-lib-01",
        "location_name": "Perpustakaan Pusat",
        "zone_name": "Ruang Baca",
        "placeholder_threshold_dba_est": 50.0,
    },
    {
        "device_id": "cnms-sim-class-01",
        "location_name": "Gedung Kuliah A",
        "zone_name": "Ruang Kelas",
        "placeholder_threshold_dba_est": 58.0,
    },
    {
        "device_id": "cnms-sim-canteen-01",
        "location_name": "Kantin Pusat",
        "zone_name": "Area Makan",
        "placeholder_threshold_dba_est": 70.0,
    },
    {
        "device_id": "cnms-sim-gate-01",
        "location_name": "Gerbang Utama",
        "zone_name": "Pos Gerbang",
        "placeholder_threshold_dba_est": 72.0,
    },
]


@dataclass(frozen=True)
class SimulatedEvent:
    """Satu pesan MQTT yang akan diterbitkan oleh simulator."""

    scenario_name: str
    device_id: str
    kind: str  # "measurement" | "status"
    topic: str
    payload: dict[str, Any] | str
    description: str
    is_valid_expected: bool = True


@dataclass(frozen=True)
class ScenarioExpectation:
    """Ekspektasi hasil di database dan alert untuk verifikasi otomatis."""

    scenario_name: str
    device_id: str
    expected_measurement_rows: int
    expected_rejected_count: int
    expected_duplicate_count: int
    expected_triggered_alert_types: tuple[str, ...]
    expected_final_device_status: str
    expected_active_alerts_at_end: int


@dataclass(frozen=True)
class ScenarioBundle:
    """Kumpulan event skenario beserta hasil yang diharapkan."""

    name: str
    events: list[SimulatedEvent]
    expectation: ScenarioExpectation


def _build_measurement_payload(
    device_id: str,
    seq: int,
    ts_utc: datetime,
    leq_dba_est: float,
    lmax_dba_est: float | None = None,
    lmin_dba_est: float | None = None,
    interval_s: int = 60,
    rssi: int = -60,
    uptime_s: int = 3600,
) -> dict[str, Any]:
    """Menyusun payload JSON v1 dengan penanda wajib is_simulated=True."""
    leq = round(leq_dba_est, 2)
    lmax = round(lmax_dba_est if lmax_dba_est is not None else leq + 4.5, 2)
    lmin = round(lmin_dba_est if lmin_dba_est is not None else max(20.0, leq - 4.0), 2)
    return {
        "schema_version": 1,
        "device_id": device_id,
        "seq": seq,
        "ts_utc": ts_utc.astimezone(timezone.utc).isoformat().replace("+00:00", "Z"),
        "interval_s": interval_s,
        "leq_dba_est": leq,
        "lmax_dba_est": lmax,
        "lmin_dba_est": lmin,
        "calibration_status": "uncalibrated",
        "rssi": rssi,
        "uptime_s": uptime_s,
        "firmware_version": "0.1.0-sim",
        # Wajib true untuk seluruh data simulator (DATA DUMMY)
        "is_simulated": True,
    }


def _measurement_event(
    scenario_name: str,
    device_id: str,
    seq: int,
    ts_utc: datetime,
    leq: float,
    description: str,
    topic_prefix: str = "cnms/v1",
    rng: random.Random | None = None,
    lmax: float | None = None,
    lmin: float | None = None,
    is_valid_expected: bool = True,
) -> SimulatedEvent:
    rssi = rng.randint(-72, -52) if rng is not None else -61
    return SimulatedEvent(
        scenario_name=scenario_name,
        device_id=device_id,
        kind="measurement",
        topic=f"{topic_prefix}/{device_id}/measurement",
        payload=_build_measurement_payload(
            device_id=device_id,
            seq=seq,
            ts_utc=ts_utc,
            leq_dba_est=leq,
            lmax_dba_est=lmax,
            lmin_dba_est=lmin,
            rssi=rssi,
            uptime_s=1800 + seq * 60,
        ),
        description=description,
        is_valid_expected=is_valid_expected,
    )


def _status_event(
    scenario_name: str,
    device_id: str,
    status: str,
    description: str,
    topic_prefix: str = "cnms/v1",
) -> SimulatedEvent:
    return SimulatedEvent(
        scenario_name=scenario_name,
        device_id=device_id,
        kind="status",
        topic=f"{topic_prefix}/{device_id}/status",
        payload=status,
        description=description,
        is_valid_expected=True,
    )


def build_normal_scenario(
    rng: random.Random,
    base_ts: datetime,
    topic_prefix: str = "cnms/v1",
) -> ScenarioBundle:
    """Skenario 1: kondisi ruangan tenang normal tanpa alert."""
    device_id = "cnms-sim-lib-01"
    events: list[SimulatedEvent] = []
    for idx in range(5):
        leq = 41.5 + idx * 0.4 + rng.uniform(-0.3, 0.3)
        events.append(
            _measurement_event(
                scenario_name="normal",
                device_id=device_id,
                seq=idx + 1,
                ts_utc=base_ts + timedelta(minutes=idx),
                leq=leq,
                description=f"Normal ruang baca #{idx + 1}",
                topic_prefix=topic_prefix,
                rng=rng,
            )
        )
    return ScenarioBundle(
        name="normal",
        events=events,
        expectation=ScenarioExpectation(
            scenario_name="normal",
            device_id=device_id,
            expected_measurement_rows=5,
            expected_rejected_count=0,
            expected_duplicate_count=0,
            expected_triggered_alert_types=(),
            expected_final_device_status="online",
            expected_active_alerts_at_end=0,
        ),
    )


def build_spike_scenario(
    rng: random.Random,
    base_ts: datetime,
    topic_prefix: str = "cnms/v1",
    seq_offset: int = 0,
) -> ScenarioBundle:
    """Skenario 2: lonjakan sesaat 1 menit di atas ambang (tidak boleh memicu alert)."""
    device_id = "cnms-sim-class-01"
    levels = [47.0 + rng.uniform(-0.4, 0.4), 71.5 + rng.uniform(-0.5, 0.5), 46.5 + rng.uniform(-0.4, 0.4)]
    events = [
        _measurement_event(
            scenario_name="spike",
            device_id=device_id,
            seq=seq_offset + idx + 1,
            ts_utc=base_ts + timedelta(minutes=idx),
            leq=leq,
            description="Lonjakan suara sesaat" if idx == 1 else "Kondisi kelas normal",
            topic_prefix=topic_prefix,
            rng=rng,
        )
        for idx, leq in enumerate(levels)
    ]
    return ScenarioBundle(
        name="spike",
        events=events,
        expectation=ScenarioExpectation(
            scenario_name="spike",
            device_id=device_id,
            expected_measurement_rows=3,
            expected_rejected_count=0,
            expected_duplicate_count=0,
            expected_triggered_alert_types=(),
            expected_final_device_status="online",
            expected_active_alerts_at_end=0,
        ),
    )


def build_sustained_noise_scenario(
    rng: random.Random,
    base_ts: datetime,
    topic_prefix: str = "cnms/v1",
    seq_offset: int = 0,
) -> ScenarioBundle:
    """Skenario 3: bising berkepanjangan >= 3 menit memicu threshold_exceeded lalu reda."""
    device_id = "cnms-sim-class-01"
    levels = [
        65.0 + rng.uniform(0.0, 0.8),
        67.2 + rng.uniform(0.0, 0.8),
        68.5 + rng.uniform(0.0, 0.8),
        66.8 + rng.uniform(0.0, 0.8),
        46.0 + rng.uniform(-0.4, 0.4),
        45.2 + rng.uniform(-0.4, 0.4),
    ]
    events = [
        _measurement_event(
            scenario_name="sustained",
            device_id=device_id,
            seq=seq_offset + idx + 1,
            ts_utc=base_ts + timedelta(minutes=idx),
            leq=leq,
            description=(
                f"Bising berkepanjangan menit #{idx + 1}"
                if idx < 4
                else "Kebisingan kembali normal"
            ),
            topic_prefix=topic_prefix,
            rng=rng,
        )
        for idx, leq in enumerate(levels)
    ]
    return ScenarioBundle(
        name="sustained",
        events=events,
        expectation=ScenarioExpectation(
            scenario_name="sustained",
            device_id=device_id,
            expected_measurement_rows=6,
            expected_rejected_count=0,
            expected_duplicate_count=0,
            expected_triggered_alert_types=("threshold_exceeded",),
            expected_final_device_status="online",
            expected_active_alerts_at_end=0,
        ),
    )


def build_outage_recovery_scenario(
    rng: random.Random,
    base_ts: datetime,
    topic_prefix: str = "cnms/v1",
) -> ScenarioBundle:
    """Skenario 4 & 6: internet putus (LWT offline), pulih online, lalu kirim ulang seq + duplikat."""
    device_id = "cnms-sim-canteen-01"
    events: list[SimulatedEvent] = [
        _measurement_event(
            scenario_name="outage_recovery",
            device_id=device_id,
            seq=1,
            ts_utc=base_ts,
            leq=61.0 + rng.uniform(-0.5, 0.5),
            description="Data normal sebelum internet putus",
            topic_prefix=topic_prefix,
            rng=rng,
        ),
        _status_event(
            scenario_name="outage_recovery",
            device_id=device_id,
            status="offline",
            description="Simulasi LWT: perangkat terputus dari internet",
            topic_prefix=topic_prefix,
        ),
        _status_event(
            scenario_name="outage_recovery",
            device_id=device_id,
            status="online",
            description="Perangkat terhubung kembali ke broker MQTT",
            topic_prefix=topic_prefix,
        ),
    ]

    buffered_events = [
        _measurement_event(
            scenario_name="outage_recovery",
            device_id=device_id,
            seq=seq,
            ts_utc=base_ts + timedelta(minutes=seq - 1),
            leq=62.5 + seq * 0.6 + rng.uniform(-0.3, 0.3),
            description=f"Kirim ulang buffer offline seq={seq}",
            topic_prefix=topic_prefix,
            rng=rng,
        )
        for seq in (2, 3, 4)
    ]
    events.extend(buffered_events)
    # Simulasikan pengiriman ulang duplikat seq=3 (harus idempoten di backend)
    events.append(
        SimulatedEvent(
            scenario_name="outage_recovery",
            device_id=device_id,
            kind="measurement",
            topic=buffered_events[1].topic,
            payload=dict(buffered_events[1].payload),
            description="Kirim ulang duplikat seq=3 (uji idempotensi)",
            is_valid_expected=True,
        )
    )

    return ScenarioBundle(
        name="outage_recovery",
        events=events,
        expectation=ScenarioExpectation(
            scenario_name="outage_recovery",
            device_id=device_id,
            expected_measurement_rows=4,
            expected_rejected_count=0,
            expected_duplicate_count=1,
            expected_triggered_alert_types=("device_offline",),
            expected_final_device_status="online",
            expected_active_alerts_at_end=0,
        ),
    )


def build_frozen_and_invalid_scenario(
    rng: random.Random,
    base_ts: datetime,
    topic_prefix: str = "cnms/v1",
) -> ScenarioBundle:
    """Skenario 5: sensor beku 5x identik, 1 nilai tidak wajar (ditolak), lalu pulih normal."""
    device_id = "cnms-sim-gate-01"
    events: list[SimulatedEvent] = []

    # 5 pembacaan identik persis -> memicu sensor_frozen
    for seq in range(1, 6):
        events.append(
            _measurement_event(
                scenario_name="frozen_invalid",
                device_id=device_id,
                seq=seq,
                ts_utc=base_ts + timedelta(minutes=seq - 1),
                leq=53.0,
                lmax=55.0,
                lmin=51.0,
                description=f"Sensor beku identik #{seq}/5",
                topic_prefix=topic_prefix,
                rng=rng,
            )
        )

    # 1 pembacaan di luar rentang masuk akal (>120 dBA) -> wajib ditolak backend
    events.append(
        _measurement_event(
            scenario_name="frozen_invalid",
            device_id=device_id,
            seq=6,
            ts_utc=base_ts + timedelta(minutes=5),
            leq=145.0,
            lmax=148.0,
            lmin=142.0,
            description="Nilai tidak wajar >120 dBA (harus ditolak backend)",
            topic_prefix=topic_prefix,
            rng=rng,
            is_valid_expected=False,
        )
    )

    # 2 pembacaan normal bervariasi -> memulihkan sensor_frozen
    for offset, seq in enumerate((7, 8), start=6):
        events.append(
            _measurement_event(
                scenario_name="frozen_invalid",
                device_id=device_id,
                seq=seq,
                ts_utc=base_ts + timedelta(minutes=offset),
                leq=61.0 + offset * 0.9 + rng.uniform(-0.4, 0.4),
                description="Sensor kembali normal dan bervariasi",
                topic_prefix=topic_prefix,
                rng=rng,
            )
        )

    return ScenarioBundle(
        name="frozen_invalid",
        events=events,
        expectation=ScenarioExpectation(
            scenario_name="frozen_invalid",
            device_id=device_id,
            expected_measurement_rows=7,
            expected_rejected_count=1,
            expected_duplicate_count=0,
            expected_triggered_alert_types=("sensor_frozen",),
            expected_final_device_status="online",
            expected_active_alerts_at_end=0,
        ),
    )


def build_scenarios(
    scenario: str = "all",
    seed: int = 42,
    topic_prefix: str = "cnms/v1",
    reference_now_utc: datetime | None = None,
) -> list[ScenarioBundle]:
    """Menyusun satu atau seluruh skenario simulator secara deterministik berdasarkan seed."""
    rng = random.Random(seed)
    now_utc = (reference_now_utc or datetime.now(timezone.utc)).replace(
        second=0, microsecond=0
    )

    if scenario == "normal":
        return [build_normal_scenario(rng, now_utc - timedelta(minutes=10), topic_prefix)]
    if scenario == "spike":
        return [build_spike_scenario(rng, now_utc - timedelta(minutes=10), topic_prefix)]
    if scenario == "sustained":
        return [build_sustained_noise_scenario(rng, now_utc - timedelta(minutes=10), topic_prefix)]
    if scenario == "outage_recovery":
        return [build_outage_recovery_scenario(rng, now_utc - timedelta(minutes=10), topic_prefix)]
    if scenario == "frozen_invalid":
        return [
            build_frozen_and_invalid_scenario(rng, now_utc - timedelta(minutes=12), topic_prefix)
        ]
    if scenario == "all":
        # Gunakan jeda waktu mundur terurut agar aman terhadap batas future-skew backend
        return [
            build_normal_scenario(rng, now_utc - timedelta(minutes=30), topic_prefix),
            build_spike_scenario(rng, now_utc - timedelta(minutes=30), topic_prefix, seq_offset=0),
            build_sustained_noise_scenario(
                rng, now_utc - timedelta(minutes=24), topic_prefix, seq_offset=3
            ),
            build_outage_recovery_scenario(rng, now_utc - timedelta(minutes=18), topic_prefix),
            build_frozen_and_invalid_scenario(
                rng, now_utc - timedelta(minutes=12), topic_prefix
            ),
        ]

    raise ValueError(f"Nama skenario tidak dikenal: {scenario}")
