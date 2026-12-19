"""Uji otomatis virtual_node.py: paritas DSP, A-weighting, sinyal sintetis, buffer, dan backend."""

from datetime import datetime, timezone
import math
from pathlib import Path
import random
import sys

from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
SIMULATOR_DIR = REPO_ROOT / "simulator"
for p in (str(BACKEND_DIR), str(SIMULATOR_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from app.config import Settings  # noqa: E402
from app.db.models import Device, Measurement  # noqa: E402
from app.schemas.payload import MeasurementPayloadV1  # noqa: E402
from app.services.ingest import ingest_measurement_payload, ingest_status_message  # noqa: E402
from virtual_node import (  # noqa: E402
    AWeightingFilterMirror,
    BoundedOfflineRingBuffer,
    VirtualEsp32Node,
    float_to_i2s_24in32,
    i2s_24in32_to_float,
    load_firmware_specs,
    run_end_to_end_demo,
    synthesize_signal_samples,
)


def test_loads_firmware_specs_from_code_and_config() -> None:
    """Memastikan virtual_node membaca sample rate & koefisien langsung dari firmware."""
    specs = load_firmware_specs()
    assert specs.sample_rate_hz == 48000
    assert len(specs.biquad_stages) == 3
    assert specs.calibration_offset_db > 0.0


def test_i2s_24in32_emulation_roundtrip() -> None:
    """Memastikan emulasi packing/unpacking 24-bit dalam slot 32-bit presisi (TODO-VERIFY)."""
    for val in (-0.95, -0.25, 0.0, 0.125, 0.85):
        packed = float_to_i2s_24in32(val)
        unpacked = i2s_24in32_to_float(packed)
        assert math.isclose(unpacked, val, abs_tol=1e-6)


def test_a_weighting_mirror_response_iec61672() -> None:
    """Uji respons A-weighting cermin Python (target, belum terbukti terhadap SLM fisik).

    TODO-VERIFY ke IEC 61672-1: target referensi 1 kHz = 0.0 dB, 100 Hz ~ -19.1 dB,
    10 kHz ~ -2.5 dB (terukur -1.90 dB akibat zero Nyquist transformasi bilinear 48 kHz).
    """
    specs = load_firmware_specs()
    fs = specs.sample_rate_hz

    def measure_tone_gain_db(freq_hz: float) -> float:
        flt = AWeightingFilterMirror(specs.biquad_stages)
        samples = synthesize_signal_samples(
            kind="nada_1khz",
            duration_s=2.0,
            sample_rate_hz=fs,
            target_dba=94.0,
            calibration_offset_db=120.0,
            freq_hz=freq_hz,
        )
        out = [flt.process_sample(x) for x in samples]
        x_ss = samples[fs:]
        y_ss = out[fs:]
        rms_in = math.sqrt(sum(v * v for v in x_ss) / len(x_ss))
        rms_out = math.sqrt(sum(v * v for v in y_ss) / len(y_ss))
        return 20.0 * math.log10(rms_out / rms_in)

    g_100 = measure_tone_gain_db(100.0)
    g_1k = measure_tone_gain_db(1000.0)
    g_10k = measure_tone_gain_db(10000.0)

    # Target batas toleransi filter digital PC ("target, belum terbukti" di hardware nyata)
    assert abs(g_1k) < 0.2
    assert abs((g_100 - g_1k) - (-19.1)) < 0.5
    assert abs((g_10k - g_1k) - (-2.5)) < 0.8


@pytest.mark.parametrize(
    "kind,target_db,tol_db",
    [
        ("nada_1khz", 74.0, 0.3),     # target, belum terbukti
        ("hening", 42.0, 3.0),        # target, belum terbukti (broadband)
        ("percakapan", 59.0, 3.0),    # target, belum terbukti (noise berwarna)
        ("lonjakan", 82.0, 3.0),      # target, belum terbukti
        ("bising_lama", 69.0, 3.0),   # target, belum terbukti
    ],
)
def test_known_synthetic_signals_output_within_target_tolerance(
    kind: str, target_db: float, tol_db: float
) -> None:
    """Sinyal masukan dengan tingkat diketahui menghasilkan estimasi dalam toleransi target."""
    specs = load_firmware_specs()
    node = VirtualEsp32Node(
        specs=specs,
        device_id="cnms-vnode-test",
        window_seconds=1,
        report_interval_s=2,
        calibration_offset_db=120.0,
    )
    node.connect()
    payloads = node.process_audio_stage(
        kind=kind,
        target_dba=target_db,
        ts_utc=datetime(2026, 12, 7, 10, 0, 0, tzinfo=timezone.utc),
        rng=random.Random(42),
    )
    assert len(payloads) == 1
    p = payloads[0]
    MeasurementPayloadV1.model_validate(p)
    assert p["is_simulated"] is True
    assert p["lmin_dba_est"] <= p["leq_dba_est"] <= p["lmax_dba_est"]
    assert abs(p["leq_dba_est"] - target_db) <= tol_db


def test_calibration_offset_parameter_shifts_output_linearly() -> None:
    """Memastikan keluaran bergantung langsung pada calibration_offset_db dari config."""
    specs = load_firmware_specs()
    n1 = VirtualEsp32Node(specs=specs, window_seconds=1, report_interval_s=2, calibration_offset_db=115.0)
    n2 = VirtualEsp32Node(specs=specs, window_seconds=1, report_interval_s=2, calibration_offset_db=125.0)
    n1.connect()
    n2.connect()

    # Sinyal 1 kHz identik (RMS = 0.01 -> -40 dBFS) diproses dengan 2 offset berbeda
    samples = synthesize_signal_samples("nada_1khz", 2.0, specs.sample_rate_hz, 80.0, 120.0)
    from virtual_node import float_to_i2s_24in32

    frames = [float_to_i2s_24in32(s) for s in samples]
    r1 = n1.aggregator.process_i2s_frames(frames)[0]
    r2 = n2.aggregator.process_i2s_frames(frames)[0]
    assert math.isclose(r2.leq_dba_est - r1.leq_dba_est, 10.0, abs_tol=0.05)


def test_offline_ring_buffer_bounded_capacity_and_end_to_end_ingest(tmp_path: Path) -> None:
    """Uji ring buffer terbatas, LWT, restart, kirim ulang berurutan & idempotensi backend."""
    # 1. Uji batas kapasitas ring buffer
    ring = BoundedOfflineRingBuffer(capacity=3)
    for s in (1, 2, 3, 4):
        ring.push({"seq": s})
    assert len(ring) == 3
    assert ring.overflow_count == 1
    assert [x["seq"] for x in ring.peek_all()] == [2, 3, 4]

    # 2. Uji alur end-to-end virtual node -> backend DB (termasuk offline, restart, & duplikat)
    db_file = tmp_path / "vnode_e2e.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")

    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    Session = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    settings = Settings(
        app_env="test",
        database_url=db_url,
        mqtt_enabled=False,
        jwt_secret_key="pytest-vnode-secret-key-1234567890",
    )

    published_events: list[tuple[str, dict | str]] = []

    def capture_publish(topic: str, payload: dict | str) -> bool:
        published_events.append((topic, payload))
        return True

    specs = load_firmware_specs()
    node = VirtualEsp32Node(
        specs=specs,
        device_id="cnms-vnode-01",
        publish_fn=capture_publish,
        buffer_capacity=16,
        window_seconds=1,
        report_interval_s=2,
    )

    generated = run_end_to_end_demo(node, seed=42, delay_s=0.0)
    assert len(generated) == 7
    assert node.restart_count == 1
    # Pastikan seq berurutan 1..7 tanpa reset meski ada restart, sementara uptime_s ter-reset
    assert [g["seq"] for g in generated] == [1, 2, 3, 4, 5, 6, 7]
    assert generated[-1]["uptime_s"] == 2
    assert len(node.ring_buffer) == 0  # Seluruh buffer terkirim setelah pulih

    with Session() as db:
        for topic, payload in published_events:
            dev = topic.split("/")[-2]
            if topic.endswith("/measurement"):
                res = ingest_measurement_payload(db, payload, topic_device_id=dev, settings=settings)
                assert res.accepted is True
            elif topic.endswith("/status"):
                ingest_status_message(db, dev, str(payload))

        # Simulasikan kirim ulang duplikat paket buffer offline (seq=5) -> harus idempoten
        dup_res = ingest_measurement_payload(
            db, generated[4], topic_device_id="cnms-vnode-01", settings=settings
        )
        assert dup_res.accepted is True
        assert dup_res.duplicate is True

        total_rows = db.scalar(
            select(func.count(Measurement.id)).where(Measurement.device_id == "cnms-vnode-01")
        )
        assert total_rows == 7

        device = db.scalar(select(Device).where(Device.device_id == "cnms-vnode-01"))
        assert device is not None
        assert device.status == "online"

    engine.dispose()
