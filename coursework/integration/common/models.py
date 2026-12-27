"""Canonical data model of the integrated drilling forecast contour.

The schema is intentionally dialect-agnostic: it is used with PostgreSQL in
Docker Compose and with SQLite for local unit/integration tests.
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Well(Base):
    __tablename__ = "wells"

    well_id = Column(String(32), primary_key=True)
    name = Column(String(64), nullable=False)
    field = Column(String(64), nullable=True)
    cluster = Column(String(16), nullable=True)
    customer = Column(String(128), nullable=True)
    depth_from_m = Column(Float, nullable=True)
    depth_to_m = Column(Float, nullable=True)
    source = Column(String(128), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class LithologyInterval(Base):
    __tablename__ = "lithology_intervals"
    __table_args__ = (
        UniqueConstraint("well_id", "depth_from_m", "depth_to_m", name="uq_lithology_interval"),
        {"comment": "Интервалы литологического описания шлама (Табл.2 исходного файла)"},
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    well_id = Column(String(32), ForeignKey("wells.well_id", ondelete="CASCADE"), nullable=False, index=True)
    depth_from_m = Column(Float, nullable=False)
    depth_to_m = Column(Float, nullable=False)
    argillite_pct = Column(Float, nullable=True)
    siltstone_pct = Column(Float, nullable=True)
    sandstone_pct = Column(Float, nullable=True)
    dominant_rock = Column(String(32), nullable=True)
    description = Column(Text, nullable=True)


class Measurement(Base):
    __tablename__ = "measurements"
    __table_args__ = (
        {"comment": "Канонические поточечные данные ГТИ и шлама, шаг 1 м"},
    )

    well_id = Column(String(32), ForeignKey("wells.well_id", ondelete="CASCADE"), primary_key=True)
    depth_m = Column(Float, primary_key=True)

    # Целевые режимные параметры
    pressure_atm = Column(Float, nullable=False)  # P, давление нагнетания
    torque_knm = Column(Float, nullable=False)  # M, момент на роторе

    # Режим и раствор (ГТИ)
    rop_mh = Column(Float, nullable=True)
    dmk_min_m = Column(Float, nullable=True)
    mud_density_in_g_cm3 = Column(Float, nullable=True)
    mud_density_out_g_cm3 = Column(Float, nullable=True)
    temp_in_c = Column(Float, nullable=True)
    temp_out_c = Column(Float, nullable=True)

    # Газовый каротаж
    methane_pct = Column(Float, nullable=True)  # C1
    ethane_pct = Column(Float, nullable=True)  # C2
    propane_pct = Column(Float, nullable=True)  # C3
    butane_pct = Column(Float, nullable=True)  # C4
    pentane_pct = Column(Float, nullable=True)  # C5
    sum_hc_pct = Column(Float, nullable=True)
    gas_total_pct = Column(Float, nullable=True)

    # Шлам (присоединяется по глубине из lithology_intervals)
    argillite_pct = Column(Float, nullable=True)
    siltstone_pct = Column(Float, nullable=True)
    sandstone_pct = Column(Float, nullable=True)
    dominant_rock = Column(String(32), nullable=True)

    # Служебные поля
    quality_flag = Column(String(32), default="ok", nullable=False)
    source = Column(String(128), nullable=True)
    ingested_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class ModelRegistry(Base):
    __tablename__ = "model_registry"

    model_id = Column(String(64), primary_key=True)
    display_name = Column(String(64), nullable=False)
    task = Column(String(16), nullable=False)  # P | M | PM
    architecture = Column(String(32), nullable=True)
    scenario = Column(String(32), nullable=True)
    artifact = Column(String(256), nullable=True)
    version = Column(String(32), nullable=False, default="1.0")
    description = Column(Text, nullable=True)
    extra = Column(JSON, nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    registered_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class Prediction(Base):
    __tablename__ = "predictions"
    __table_args__ = (
        UniqueConstraint("well_id", "depth_m", "model_id", "target", name="uq_prediction"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    well_id = Column(String(32), ForeignKey("wells.well_id", ondelete="CASCADE"), nullable=False, index=True)
    depth_m = Column(Float, nullable=False, index=True)
    model_id = Column(String(64), ForeignKey("model_registry.model_id", ondelete="CASCADE"), nullable=False)
    target = Column(String(4), nullable=False)  # P | M
    predicted_value = Column(Float, nullable=False)
    unit = Column(String(16), nullable=False)
    horizon_m = Column(Integer, nullable=False, default=1)
    latency_ms = Column(Float, nullable=True)
    request_id = Column(String(64), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class ModelMetric(Base):
    __tablename__ = "model_metrics"
    __table_args__ = (
        UniqueConstraint("model", "target", "scenario", "split", "source", name="uq_model_metric"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    model = Column(String(64), nullable=False)
    target = Column(String(4), nullable=False)
    scenario = Column(String(32), nullable=False)
    split = Column(String(16), nullable=False)
    r2 = Column(Float, nullable=True)
    mae = Column(Float, nullable=True)
    rmse = Column(Float, nullable=True)
    n = Column(Integer, nullable=True)
    stage = Column(String(32), nullable=True)
    source = Column(String(128), nullable=False)


class EtlRun(Base):
    __tablename__ = "etl_runs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    started_at = Column(DateTime(timezone=True), nullable=False)
    finished_at = Column(DateTime(timezone=True), nullable=False)
    status = Column(String(16), nullable=False)
    rows_measurements = Column(Integer, nullable=False, default=0)
    rows_lithology = Column(Integer, nullable=False, default=0)
    rows_metrics = Column(Integer, nullable=False, default=0)
    details = Column(JSON, nullable=True)
