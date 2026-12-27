"""Streamlit dashboard of the integrated drilling forecast contour.

Shows measurements, forecasts, online quality metrics (MAE/R2) and data quality
indicators stored in the canonical database.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st
from sqlalchemy import create_engine, text

_HERE = Path(__file__).resolve()
ROOT = _HERE.parent if (_HERE.parent / "common").exists() else _HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from common.settings import get_settings  # noqa: E402

st.set_page_config(page_title="Прогноз режимных параметров бурения", page_icon="🛢️", layout="wide")

TARGETS = {
    "P": {"column": "pressure_atm", "label": "Давление нагнетания P, атм", "pred_col": "pred_p"},
    "M": {"column": "torque_knm", "label": "Момент на роторе M, кН·м", "pred_col": "pred_m"},
}


@st.cache_resource
def get_engine():
    return create_engine(get_settings().database_url, pool_pre_ping=True)


def load_wells() -> pd.DataFrame:
    try:
        return pd.read_sql(text("SELECT well_id, name, field, cluster, depth_from_m, depth_to_m FROM wells ORDER BY well_id"), get_engine())
    except Exception as exc:  # noqa: BLE001
        st.error(f"Нет соединения с БД: {exc}")
        return pd.DataFrame()


def load_measurements(well_id: str) -> pd.DataFrame:
    q = text("""
        SELECT depth_m, pressure_atm, torque_knm, rop_mh, dmk_min_m, mud_density_in_g_cm3,
               temp_out_c, methane_pct, ethane_pct, argillite_pct, dominant_rock, quality_flag
        FROM measurements WHERE well_id = :well ORDER BY depth_m
    """)
    return pd.read_sql(q, get_engine(), params={"well": well_id})


def load_predictions(well_id: str) -> pd.DataFrame:
    q = text("""
        SELECT depth_m, model_id, target, predicted_value, latency_ms, created_at
        FROM predictions WHERE well_id = :well ORDER BY depth_m, model_id, target
    """)
    return pd.read_sql(q, get_engine(), params={"well": well_id})


def quality_metrics(actual: pd.Series, pred: pd.Series) -> dict:
    d = pd.DataFrame({"actual": actual, "pred": pred}).dropna()
    if d.empty:
        return {"n": 0, "mae": float("nan"), "rmse": float("nan"), "r2": float("nan")}
    err = d["pred"].to_numpy() - d["actual"].to_numpy()
    a = d["actual"].to_numpy()
    ss_tot = float(np.sum((a - a.mean()) ** 2))
    return {
        "n": int(len(d)),
        "mae": float(np.mean(np.abs(err))),
        "rmse": float(np.sqrt(np.mean(err ** 2))),
        "r2": float(1 - np.sum(err ** 2) / ss_tot) if ss_tot > 0 else float("nan"),
    }


st.title("Интегрированная компьютерная модель прогнозирования режимных параметров бурения")
st.caption("Данные ГТИ и шлама → PostgreSQL → RabbitMQ → сервис прогноза → панель мониторинга")

wells = load_wells()
if wells.empty:
    st.stop()

with st.sidebar:
    st.header("Параметры")
    well_row = wells.iloc[0]
    well_options = {f"{r.well_id} — {r.name or ''}": r.well_id for r in wells.itertuples()}
    well_label = st.selectbox("Скважина", list(well_options), index=0)
    well_id = well_options[well_label]
    meas = load_measurements(well_id)
    preds = load_predictions(well_id)
    if meas.empty:
        st.warning("В БД нет измерений. Запустите ETL.")
        st.stop()
    dmin, dmax = float(meas["depth_m"].min()), float(meas["depth_m"].max())
    depth_range = st.slider("Интервал глубин, м", dmin, dmax, (max(dmin, 4900.0), dmax), step=1.0)
    models = sorted(preds["model_id"].unique().tolist()) if not preds.empty else []
    selected_models = st.multiselect("Модели", models, default=models) if models else []
    st.button("Обновить", use_container_width=True)

meas = meas[(meas["depth_m"] >= depth_range[0]) & (meas["depth_m"] <= depth_range[1])]
preds = preds[(preds["depth_m"] >= depth_range[0]) & (preds["depth_m"] <= depth_range[1])]

# --- Data quality KPI -------------------------------------------------------
c1, c2, c3, c4 = st.columns(4)
c1.metric("Точек измерений в интервале", f"{len(meas):,}".replace(",", " "))
c2.metric("Глубина, м", f"{int(meas['depth_m'].min())}–{int(meas['depth_m'].max())}")
c3.metric("Пропуски argillite, %", f"{meas['argillite_pct'].isna().mean() * 100:.1f}")
c4.metric("Прогнозов в БД", f"{len(preds):,}".replace(",", " "))

if preds.empty:
    st.info("Прогнозов пока нет. Запустите simulator и predictor-consumer (см. README).")
    st.stop()

selected_models = selected_models or models
preds = preds[preds["model_id"].isin(selected_models)]

# --- Charts and metrics per target -----------------------------------------
for target, cfg in TARGETS.items():
    st.subheader(cfg["label"])
    sub = preds[preds["target"] == target].copy()
    relevant = [m for m in selected_models if m in set(sub["model_id"].unique())]
    if not relevant:
        st.info("Для этой цели выбранные модели прогнозов не дают.")
        continue
    chart = meas[["depth_m", cfg["column"]]].rename(columns={cfg["column"]: "Факт (ГТИ)"}).set_index("depth_m")
    cols = st.columns(len(relevant))
    for i, model_id in enumerate(relevant):
        m = (sub[sub["model_id"] == model_id][["depth_m", "predicted_value"]]
             .rename(columns={"predicted_value": f"Прогноз: {model_id}"}).set_index("depth_m"))
        chart = chart.join(m, how="left")
        qm = quality_metrics(chart["Факт (ГТИ)"], chart[f"Прогноз: {model_id}"])
        with cols[i]:
            st.markdown(f"**{model_id}**")
            k1, k2, k3 = st.columns(3)
            k1.metric("MAE", "—" if qm["n"] == 0 else f"{qm['mae']:.3f}")
            k2.metric("RMSE", "—" if qm["n"] == 0 else f"{qm['rmse']:.3f}")
            k3.metric("R²", "—" if qm["n"] == 0 or np.isnan(qm["r2"]) else f"{qm['r2']:.3f}")
    st.line_chart(chart, height=300)
    st.caption("Фактические значения ГТИ и прогнозы моделей на сетке глубин, шаг 1 м.")

with st.expander("Последние прогнозы (таблица)"):
    last = preds.sort_values(["depth_m", "model_id", "target"]).tail(30)
    st.dataframe(last, use_container_width=True, hide_index=True)

with st.expander("Показатели качества из исследовательского архива (model_metrics)"):
    try:
        mq = pd.read_sql(text("""
            SELECT scenario, split, model, target, r2, mae, rmse, stage, source
            FROM model_metrics
            WHERE source = 'final_test.csv'
            ORDER BY target, mae
        """), get_engine())
        st.dataframe(mq, use_container_width=True, hide_index=True)
    except Exception as exc:  # noqa: BLE001
        st.info(f"Таблица model_metrics недоступна: {exc}")
