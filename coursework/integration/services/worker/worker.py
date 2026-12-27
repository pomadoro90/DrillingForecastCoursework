#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Ingestion worker: MQTT telemetry -> validation -> PostgreSQL -> RabbitMQ.

Flow for every incoming telemetry message:
  MQTT topic ``<prefix>/<well_id>/telemetry``
    -> Pydantic validation (semantic checks, units in field names)
    -> idempotent UPSERT into ``measurements``
    -> publish a prediction request ``{"well_id", "depth_m", "request_id"}``
       to RabbitMQ queue ``predict.requests``
    -> acknowledge MQTT message (QoS 1, manual ack on success only)
"""
from __future__ import annotations

import json
import logging
import os
import sys
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pika
import paho.mqtt.client as mqtt
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import Engine

_HERE = Path(__file__).resolve()
ROOT = _HERE.parent if (_HERE.parent / "common").exists() else _HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from common.db import make_engine, upsert  # noqa: E402
from common.models import Base, Measurement  # noqa: E402
from common.settings import get_settings  # noqa: E402

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"),
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("worker")


class TelemetryMessage(BaseModel):
    """Canonical telemetry payload (units are part of the field names)."""
    model_config = ConfigDict(extra="ignore")

    well_id: str = Field(default="78929GB", min_length=2, max_length=32)
    depth_m: float = Field(..., ge=0, le=12000)
    pressure_atm: float = Field(..., gt=0, le=1000)
    torque_knm: float = Field(..., ge=0, le=200)
    rop_mh: float | None = Field(default=None, ge=0, le=300)
    dmk_min_m: float | None = Field(default=None, ge=0, le=300)
    mud_density_in_g_cm3: float | None = Field(default=None, ge=0.5, le=3.0)
    mud_density_out_g_cm3: float | None = Field(default=None, ge=0.5, le=3.0)
    temp_in_c: float | None = Field(default=None, ge=-60, le=200)
    temp_out_c: float | None = Field(default=None, ge=-60, le=200)
    methane_pct: float | None = Field(default=None, ge=0, le=100)
    ethane_pct: float | None = Field(default=None, ge=0, le=100)
    propane_pct: float | None = Field(default=None, ge=0, le=100)
    butane_pct: float | None = Field(default=None, ge=0, le=100)
    pentane_pct: float | None = Field(default=None, ge=0, le=100)
    sum_hc_pct: float | None = Field(default=None, ge=0, le=100)
    gas_total_pct: float | None = Field(default=None, ge=0, le=100)
    argillite_pct: float | None = Field(default=None, ge=0, le=100)
    siltstone_pct: float | None = Field(default=None, ge=0, le=100)
    sandstone_pct: float | None = Field(default=None, ge=0, le=100)
    dominant_rock: str | None = Field(default=None, max_length=32)
    source: str = Field(default="mqtt-stream", max_length=128)

    @field_validator("depth_m")
    @classmethod
    def depth_step_is_integer_metre(cls, v: float) -> float:
        if abs(v - round(v)) > 1e-6:
            raise ValueError("depth_m must be an integer number of metres")
        return float(round(v))

    @field_validator("dominant_rock")
    @classmethod
    def known_rock_or_none(cls, v: str | None) -> str | None:
        if v is None:
            return v
        allowed = {"Алевролит", "Песчаник", "Аргиллит", "Глина", "Известняк", "Уголь"}
        return v if v in allowed else "Не определена"


class RabbitPublisher:
    """Thread-safe publisher with automatic reconnect."""

    def __init__(self, url: str, queue: str):
        self.url = url
        self.queue = queue
        self._lock = threading.Lock()
        self._conn: pika.BlockingConnection | None = None
        self._ch = None

    def _connect(self) -> None:
        params = pika.URLParameters(self.url)
        params.heartbeat = 30
        self._conn = pika.BlockingConnection(params)
        self._ch = self._conn.channel()
        self._ch.queue_declare(queue=self.queue, durable=True)

    def publish(self, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        with self._lock:
            for attempt in (1, 2):
                try:
                    if self._conn is None or self._conn.is_closed:
                        self._connect()
                    self._conn.process_data_events(time_limit=0)
                    self._ch.basic_publish(
                        exchange="", routing_key=self.queue, body=body,
                        properties=pika.BasicProperties(
                            delivery_mode=2, content_type="application/json",
                            message_id=payload.get("request_id"),
                        ),
                    )
                    return
                except Exception:  # noqa: BLE001
                    self._conn, self._ch = None, None
                    if attempt == 2:
                        raise
                    time.sleep(0.5)

    def close(self) -> None:
        with self._lock:
            if self._conn is not None and not self._conn.is_closed:
                self._conn.close()
            self._conn, self._ch = None, None


def ingest_message(engine: Engine, publisher: Any, payload: dict[str, Any],
                   well_exists: bool = True) -> dict[str, Any]:
    """Validate and persist one telemetry message; returns request payload."""
    msg = TelemetryMessage.model_validate(payload)
    if not well_exists:
        raise ValueError(f"Unknown well_id: {msg.well_id}")
    row = {
        "well_id": msg.well_id, "depth_m": msg.depth_m,
        "pressure_atm": msg.pressure_atm, "torque_knm": msg.torque_knm,
        "rop_mh": msg.rop_mh, "dmk_min_m": msg.dmk_min_m,
        "mud_density_in_g_cm3": msg.mud_density_in_g_cm3,
        "mud_density_out_g_cm3": msg.mud_density_out_g_cm3,
        "temp_in_c": msg.temp_in_c, "temp_out_c": msg.temp_out_c,
        "methane_pct": msg.methane_pct, "ethane_pct": msg.ethane_pct,
        "propane_pct": msg.propane_pct, "butane_pct": msg.butane_pct,
        "pentane_pct": msg.pentane_pct, "sum_hc_pct": msg.sum_hc_pct,
        "gas_total_pct": msg.gas_total_pct,
        "argillite_pct": msg.argillite_pct, "siltstone_pct": msg.siltstone_pct,
        "sandstone_pct": msg.sandstone_pct, "dominant_rock": msg.dominant_rock,
        "quality_flag": "stream", "source": msg.source,
        "ingested_at": datetime.now(timezone.utc),
    }
    with engine.begin() as conn:
        upsert(conn, Measurement, [row], ["well_id", "depth_m"])
    request = {
        "well_id": msg.well_id, "depth_m": msg.depth_m,
        "request_id": uuid.uuid4().hex[:16],
        "requested_at": datetime.now(timezone.utc).isoformat(),
    }
    publisher.publish(request)
    return request


class Ingestor:
    def __init__(self, engine: Engine, publisher: Any, mqtt_host: str, mqtt_port: int,
                 topic_prefix: str, well_ids: set[str]):
        self.engine = engine
        self.publisher = publisher
        self.well_ids = well_ids
        self.topic = f"{topic_prefix}/+/telemetry"
        self.processed = 0
        self.errors = 0
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"drilling-worker-{os.getpid()}")
        self.client.user_data_set(self)
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message
        self.client.connect(mqtt_host, mqtt_port, keepalive=60)
        self.client.reconnect_delay_set(min_delay=1, max_delay=30)

    @staticmethod
    def _on_connect(client, _userdata, _flags, reason_code, _properties=None):
        client.subscribe(f"{_userdata.topic}", qos=1)
        log.info("Connected to MQTT (rc=%s), subscribed to %s", reason_code, _userdata.topic)

    @staticmethod
    def _on_message(client, userdata, msg):
        ing: Ingestor = userdata
        t0 = time.perf_counter()
        try:
            payload = json.loads(msg.payload.decode("utf-8"))
            well_id = str(payload.get("well_id", ""))
            ingest_message(ing.engine, ing.publisher, payload, well_exists=well_id in ing.well_ids)
            ing.processed += 1
            log.info("Ingested well=%s depth=%s in %.1f ms", well_id, payload.get("depth_m"),
                     (time.perf_counter() - t0) * 1000)
        except Exception as exc:  # noqa: BLE001
            ing.errors += 1
            log.warning("Rejected message on %s: %s; payload=%s", msg.topic, exc, msg.payload[:200])
        # In paho-mqtt 2.x, returning normally in on_message acknowledges QoS1 message automatically.

    def start(self) -> None:
        self.client.loop_forever(retry_first_connection=True)


def main() -> None:
    settings = get_settings()
    engine = make_engine(settings.database_url)
    Base.metadata.create_all(engine)
    with engine.connect() as conn:
        from sqlalchemy import select
        from common.models import Well
        well_ids = {r[0] for r in conn.execute(select(Well.well_id)).all()}
    publisher = RabbitPublisher(settings.rabbitmq_url, settings.request_queue)
    ing = Ingestor(engine, publisher, settings.mqtt_host, settings.mqtt_port,
                   settings.mqtt_topic_prefix, well_ids)
    try:
        ing.start()
    except KeyboardInterrupt:
        log.info("Worker stopped: processed=%d errors=%d", ing.processed, ing.errors)
    finally:
        publisher.close()
        engine.dispose()


if __name__ == "__main__":
    main()
