"""Shared pytest fixtures: paths, SQLite copy of the canonical database, API client."""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest

INTEGRATION = Path(__file__).resolve().parents[1]
COURSEWORK = INTEGRATION.parent
PREDICTOR = INTEGRATION / "services" / "predictor"
WORKER = INTEGRATION / "services" / "worker"
ETL = INTEGRATION / "services" / "etl"
for p in (str(INTEGRATION), str(PREDICTOR), str(WORKER), str(ETL)):
    if p not in sys.path:
        sys.path.insert(0, p)

DATA_CANONICAL = COURSEWORK / "data" / "canonical"
DATA_RAW = COURSEWORK / "data" / "raw" / "data.xlsx"
DATA_METRICS = COURSEWORK / "data" / "metrics"
MODELS_DIR = COURSEWORK / "models"


@pytest.fixture(scope="session")
def template_db(tmp_path_factory) -> Path:
    """Run the real ETL once into a template SQLite database."""
    from etl import run_etl

    db_path = tmp_path_factory.mktemp("template_db") / "template.db"
    url = f"sqlite:///{db_path.as_posix()}"
    res = run_etl(str(DATA_RAW), url, None, str(DATA_METRICS), load_db=True)
    assert res["rows_measurements"] == 1974
    assert res["rows_lithology"] == 397
    return db_path


@pytest.fixture()
def db_url(template_db, tmp_path) -> str:
    """Fresh copy of the canonical database for every test."""
    dst = tmp_path / "test.db"
    shutil.copyfile(template_db, dst)
    return f"sqlite:///{dst.as_posix()}"


@pytest.fixture()
def engine(db_url):
    from common.db import make_engine

    eng = make_engine(db_url)
    yield eng
    eng.dispose()


@pytest.fixture()
def settings(db_url):
    from common.settings import Settings

    return Settings(
        database_url=db_url,
        models_dir=str(MODELS_DIR),
        default_model_ids=("with_lags_CNN-P", "with_lags_CNN-M"),
    )


@pytest.fixture()
def client(settings):
    from fastapi.testclient import TestClient

    from app.main import create_app

    with TestClient(create_app(settings)) as c:
        yield c
