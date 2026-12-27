#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Well telemetry simulator: replays canonical measurements over MQTT.

Each depth point is published as JSON to ``<prefix>/<well_id>/telemetry``.
The worker ingests it into PostgreSQL and enqueues a prediction request.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

import pandas as pd
import paho.mqtt.client as mqtt

TELEMETRY_FIELDS = [
    "pressure_atm", "torque_knm", "rop_mh", "dmk_min_m",
    "mud_density_in_g_cm3", "mud_density_out_g_cm3", "temp_in_c", "temp_out_c",
    "methane_pct", "ethane_pct", "propane_pct", "butane_pct", "pentane_pct",
    "sum_hc_pct", "gas_total_pct",
    "argillite_pct", "siltstone_pct", "sandstone_pct", "dominant_rock",
]


def build_payload(row: pd.Series, well_id: str) -> dict:
    payload: dict = {"well_id": well_id, "depth_m": float(row["depth_m"])}
    for field in TELEMETRY_FIELDS:
        if field not in row or pd.isna(row[field]):
            payload[field] = None
        elif field == "dominant_rock":
            payload[field] = str(row[field])
        else:
            payload[field] = float(row[field])
    payload["source"] = "simulator"
    return payload


def main() -> None:
    ap = argparse.ArgumentParser(description="Replay drilling telemetry over MQTT")
    ap.add_argument("--csv", default=os.getenv("TELEMETRY_CSV", "/data/canonical/measurements.csv"))
    ap.add_argument("--well-id", default=os.getenv("WELL_ID", "78929GB"))
    ap.add_argument("--start", type=float, default=5190.0)
    ap.add_argument("--end", type=float, default=5411.0)
    ap.add_argument("--delay", type=float, default=float(os.getenv("SIM_DELAY_S", "0.05")))
    ap.add_argument("--host", default=os.getenv("MQTT_HOST", "mosquitto"))
    ap.add_argument("--port", type=int, default=int(os.getenv("MQTT_PORT", "1883")))
    ap.add_argument("--topic-prefix", default=os.getenv("MQTT_TOPIC_PREFIX", "drilling"))
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--warmup", type=float, default=float(os.getenv("SIM_WARMUP_S", "3.0")),
                    help="seconds to wait after MQTT connect so the worker can subscribe")
    ap.add_argument("--loop", action="store_true", help="repeat the replay after reaching the end")
    ap.add_argument("--dry-run", action="store_true", help="print first payloads and exit")
    args = ap.parse_args()

    df = pd.read_csv(args.csv)
    if "well_id" in df.columns:
        df = df[df["well_id"] == args.well_id]
    df = df[(df["depth_m"] >= args.start) & (df["depth_m"] <= args.end)].sort_values("depth_m")
    if args.limit:
        df = df.head(args.limit)
    if df.empty:
        raise SystemExit(f"No telemetry rows for well {args.well_id} in [{args.start}, {args.end}]")

    if args.dry_run:
        for _, row in df.head(3).iterrows():
            print(json.dumps(build_payload(row, args.well_id), ensure_ascii=False))
        print(f"Total rows to publish: {len(df)}")
        return

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"drilling-simulator-{os.getpid()}")
    client.connect(args.host, args.port, keepalive=60)
    client.loop_start()
    if args.warmup > 0:
        print(f"Waiting {args.warmup:.1f} s for subscribers...", flush=True)
        time.sleep(args.warmup)
    topic = f"{args.topic_prefix}/{args.well_id}/telemetry"
    sent = 0
    try:
        while True:
            for _, row in df.iterrows():
                payload = build_payload(row, args.well_id)
                info = client.publish(topic, json.dumps(payload, ensure_ascii=False), qos=1)
                info.wait_for_publish(timeout=10)
                sent += 1
                if sent <= 3 or sent % 25 == 0 or sent == len(df):
                    print(f"[{sent}/{len(df)}] depth={payload['depth_m']:.0f} m -> {topic}", flush=True)
                time.sleep(args.delay)
            if not args.loop:
                break
            time.sleep(max(args.delay, 0.1))
    except KeyboardInterrupt:
        pass
    finally:
        client.loop_stop()
        client.disconnect()
        print(f"Simulator finished: {sent} messages published")


if __name__ == "__main__":
    main()
