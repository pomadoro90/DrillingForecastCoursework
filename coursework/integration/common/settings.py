"""Environment-driven settings shared by the integration services."""
from __future__ import annotations

import os
from dataclasses import dataclass, field


def _database_url() -> str:
    url = os.getenv("DATABASE_URL", "postgresql+psycopg://drilling:drilling@postgres:5432/drilling")
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    elif url.startswith("postgres://"):
        url = "postgresql+psycopg://" + url[len("postgres://"):]
    return url


@dataclass
class Settings:
    database_url: str = field(default_factory=_database_url)
    models_dir: str = field(default_factory=lambda: os.getenv("MODELS_DIR", "/models"))
    default_model_ids: tuple[str, ...] = field(
        default_factory=lambda: tuple(
            x.strip()
            for x in os.getenv("DEFAULT_MODEL_IDS", "with_lags_CNN-P,with_lags_CNN-M").split(",")
            if x.strip()
        )
    )
    rabbitmq_url: str = field(default_factory=lambda: os.getenv("RABBITMQ_URL", "amqp://drilling:drilling@rabbitmq:5672/%2F"))
    mqtt_host: str = field(default_factory=lambda: os.getenv("MQTT_HOST", "mosquitto"))
    mqtt_port: int = field(default_factory=lambda: int(os.getenv("MQTT_PORT", "1883")))
    mqtt_topic_prefix: str = field(default_factory=lambda: os.getenv("MQTT_TOPIC_PREFIX", "drilling"))
    request_queue: str = field(default_factory=lambda: os.getenv("PREDICT_REQUEST_QUEUE", "predict.requests"))
    result_queue: str = field(default_factory=lambda: os.getenv("PREDICT_RESULT_QUEUE", "predict.results"))
    well_id: str = field(default_factory=lambda: os.getenv("WELL_ID", "78929GB"))


def get_settings() -> Settings:
    return Settings()
