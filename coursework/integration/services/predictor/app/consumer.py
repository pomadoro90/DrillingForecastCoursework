"""RabbitMQ consumer: turns prediction requests into stored forecasts.

Queue ``predict.requests`` (durable) receives messages like
``{"well_id": "78929GB", "depth_m": 5266, "request_id": "..."}`` from the
ingestion worker. For every message the consumer builds features from the DB,
runs the default model(s), stores predictions and publishes an event to
``predict.results`` (used by dashboards / alerting).
"""
from __future__ import annotations

import json
import logging
import os
import time
from datetime import datetime, timezone

import pika

from common.db import make_engine
from common.models import Base
from common.settings import get_settings

from .features import InsufficientHistoryError
from .model import ModelRegistry
from .repository import Repository
from .service import ForecastService, MeasurementNotFoundError, UnknownModelError

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"),
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("predictor.consumer")


def process_message(service: ForecastService, body: bytes) -> dict:
    payload = json.loads(body.decode("utf-8"))
    well_id = str(payload.get("well_id", "78929GB"))
    depth_m = float(payload["depth_m"])
    request_id = payload.get("request_id")
    res = service.predict(well_id, depth_m, payload.get("model_ids"), request_id, persist=True)
    return {
        "status": "ok", "well_id": well_id, "depth_m": depth_m, "request_id": res.get("request_id"),
        "predictions": res["predictions"], "total_latency_ms": res["total_latency_ms"],
        "processed_at": datetime.now(timezone.utc).isoformat(),
    }


def main() -> None:
    settings = get_settings()
    engine = make_engine(settings.database_url)
    Base.metadata.create_all(engine)
    registry = ModelRegistry.from_dir(settings.models_dir)
    repo = Repository(engine)
    if registry.models:
        repo.register_models(list(registry.models.values()))
    service = ForecastService(repo, registry, settings.default_model_ids)

    while True:
        try:
            params = pika.URLParameters(settings.rabbitmq_url)
            params.heartbeat = 30
            params.blocked_connection_timeout = 300
            connection = pika.BlockingConnection(params)
            channel = connection.channel()
            channel.queue_declare(queue=settings.request_queue, durable=True)
            channel.queue_declare(queue=settings.result_queue, durable=True)
            channel.basic_qos(prefetch_count=1)
            log.info("Connected to RabbitMQ, consuming %s", settings.request_queue)

            def on_message(ch, method, _properties, body: bytes) -> None:
                t0 = time.perf_counter()
                try:
                    result = process_message(service, body)
                except (MeasurementNotFoundError, InsufficientHistoryError, UnknownModelError) as exc:
                    log.warning("Prediction skipped for %s: %s", body[:200], exc)
                    result = {
                        "status": "skipped", "reason": str(exc),
                        "processed_at": datetime.now(timezone.utc).isoformat(),
                    }
                    try:
                        result.update(json.loads(body.decode("utf-8")))
                    except Exception:  # noqa: BLE001
                        pass
                except Exception as exc:  # noqa: BLE001
                    log.exception("Transient error, requeue message")
                    ch.basic_nack(delivery_tag=method.delivery_tag, requeue=True)
                    time.sleep(1.0)
                    return
                ch.basic_publish(
                    exchange="", routing_key=settings.result_queue,
                    body=json.dumps(result, ensure_ascii=False).encode("utf-8"),
                    properties=pika.BasicProperties(delivery_mode=2, content_type="application/json"),
                )
                ch.basic_ack(delivery_tag=method.delivery_tag)
                log.debug("Processed %s in %.1f ms", body[:160], (time.perf_counter() - t0) * 1000)

            channel.basic_consume(queue=settings.request_queue, on_message_callback=on_message, auto_ack=False)
            channel.start_consuming()
        except KeyboardInterrupt:
            log.info("Consumer stopped by user")
            break
        except Exception as exc:  # noqa: BLE001
            log.warning("RabbitMQ connection lost (%s); reconnecting in 5 s", exc)
            time.sleep(5)


if __name__ == "__main__":
    main()
