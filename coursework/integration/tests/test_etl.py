"""ETL tests: heterogeneous Excel workbook -> canonical tables and metrics."""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from common.models import EtlRun, LithologyInterval, Measurement, ModelMetric, Well


def test_etl_loads_canonical_rows(engine):
    with Session(engine) as s:
        well = s.get(Well, "78929GB")
        assert well is not None
        assert well.cluster == "618"
        assert well.customer == "РН-Юганскнефтегаз"
        assert well.depth_from_m == 3438 and well.depth_to_m == 5411

        assert s.execute(select(func.count()).select_from(Well)).scalar() == 1
        assert s.execute(select(func.count()).select_from(Measurement)).scalar() == 1974
        assert s.execute(select(func.count()).select_from(LithologyInterval)).scalar() == 397
        assert s.execute(select(func.count()).select_from(ModelMetric)).scalar() == 82
        assert s.execute(select(func.count()).select_from(EtlRun)).scalar() == 1

        m = s.get(Measurement, ("78929GB", 3438.0))
        assert m is not None
        assert abs(m.pressure_atm - 238.072) < 1e-6
        assert abs(m.torque_knm - 4.81252) < 1e-6
        assert m.dominant_rock == "Алевролит"
        assert m.argillite_pct == 30.0
        # 56 rows have a technologist note in the source log
        notes = s.execute(select(func.count()).select_from(Measurement)
                          .where(Measurement.quality_flag == "note")).scalar()
        assert notes == 56
        # argillite is missing in 1335 metres and must stay NULL in the canonical table
        missing = s.execute(select(func.count()).select_from(Measurement)
                            .where(Measurement.argillite_pct.is_(None))).scalar()
        assert missing == 1335


def test_etl_is_idempotent(db_url, engine):
    from sqlalchemy import func, select
    from sqlalchemy.orm import Session

    from conftest import DATA_METRICS, DATA_RAW
    from etl import run_etl

    res = run_etl(str(DATA_RAW), db_url, None, str(DATA_METRICS), load_db=True)
    assert res["rows_measurements"] == 1974
    with Session(engine) as s:
        assert s.execute(select(func.count()).select_from(Well)).scalar() == 1
        assert s.execute(select(func.count()).select_from(Measurement)).scalar() == 1974
        assert s.execute(select(func.count()).select_from(LithologyInterval)).scalar() == 397
        assert s.execute(select(func.count()).select_from(ModelMetric)).scalar() == 82
