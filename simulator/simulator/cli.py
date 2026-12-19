"""Antarmuka baris perintah (CLI) untuk menjalankan simulator CNMS."""

import argparse
import logging
import os

from simulator.publisher import MqttScenarioPublisher, run_continuous_loop, run_once
from simulator.scenarios import build_scenarios


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Mem-parsing argumen CLI simulator."""
    parser = argparse.ArgumentParser(
        description="Simulator DATA DUMMY CNMS (is_simulated=true) ke broker MQTT."
    )
    parser.add_argument(
        "--scenario",
        choices=["all", "normal", "spike", "sustained", "outage_recovery", "frozen_invalid"],
        default="all",
        help="Skenario yang dijalankan pada mode once (default: all).",
    )
    parser.add_argument(
        "--mode",
        choices=["once", "loop"],
        default="once",
        help="once = jalankan skenario uji sekali jalan; loop = streaming berkelanjutan.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Seed acak deterministik agar hasil dapat diulang (default: 42).",
    )
    parser.add_argument(
        "--broker",
        default=os.getenv("MQTT_HOST", "localhost"),
        help="Alamat broker MQTT (default: env MQTT_HOST atau localhost).",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.getenv("MQTT_PORT", "1883")),
        help="Port broker MQTT (default: env MQTT_PORT atau 1883).",
    )
    parser.add_argument(
        "--topic-prefix",
        default=os.getenv("MQTT_TOPIC_PREFIX", "cnms/v1"),
        help="Prefix topik MQTT (default: cnms/v1).",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=0.2,
        help="Jeda antar pesan dalam detik (default: 0.2).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Cetak pesan ke stdout tanpa menyambung ke broker MQTT.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Entrypoint utama CLI simulator."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    args = parse_args(argv)

    with MqttScenarioPublisher(
        broker=args.broker,
        port=args.port,
        username=os.getenv("MQTT_USERNAME", ""),
        password=os.getenv("MQTT_PASSWORD", ""),
        dry_run=args.dry_run,
    ) as publisher:
        if args.mode == "loop":
            run_continuous_loop(
                publisher=publisher,
                seed=args.seed,
                topic_prefix=args.topic_prefix,
                delay_seconds=args.delay,
            )
            return 0

        bundles = build_scenarios(
            scenario=args.scenario,
            seed=args.seed,
            topic_prefix=args.topic_prefix,
        )
        all_events = [ev for bundle in bundles for ev in bundle.events]
        sent = run_once(publisher, all_events, delay_seconds=args.delay)
        logging.getLogger("cnms.simulator").info(
            "Selesai menerbitkan %d pesan DATA DUMMY (seed=%d, scenario=%s).",
            sent,
            args.seed,
            args.scenario,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
