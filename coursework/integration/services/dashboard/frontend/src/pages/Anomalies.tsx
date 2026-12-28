import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity, AlertOctagon, AlertTriangle, ArrowLeft, ArrowRight, CheckCircle2, Download, Gauge, Info,
  ShieldAlert, SlidersHorizontal,
} from 'lucide-react';
import { api } from '../api';
import { anomalyBarOption } from '../charts';
import EChart from '../components/EChart';
import { Card, ErrorState, PageHeader, RangeBar, Spinner, StatusPill, TargetTabs } from '../components/ui';
import { useApp } from '../state';
import type { AnomaliesResponse, AnomalyRow, Target } from '../types';
import { exportCsv, fmt, fmtSigned, TARGET_META } from '../utils';

export default function AnomaliesPage() {
  const { wellId, well, range, refreshKey } = useApp();
  const [target, setTarget] = useState<Target>('M');
  const [modelId, setModelId] = useState('with_lags_CNN-M');
  const [torqueT, setTorqueT] = useState(0.5);
  const [pressureT, setPressureT] = useState(3.0);
  const [torqueText, setTorqueText] = useState('0.5');
  const [pressureText, setPressureText] = useState('3');
  const [onlyAlerts, setOnlyAlerts] = useState(true);
  const [page, setPage] = useState(1);
  const [data, setData] = useState<AnomaliesResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reload, setReload] = useState(0);
  const pageSize = 12;

  const meta = TARGET_META[target];
  const modelsForTarget = useMemo(() => {
    if (!well) return [{ model_id: `with_lags_CNN-${target}`, display_name: `CNN-${target}` }];
    const matching = well.models.filter(m => m.model_id.endsWith(`-${target}`));
    return matching.length ? matching : well.models;
  }, [well, target]);

  useEffect(() => {
    if (!modelsForTarget.some(m => m.model_id === modelId)) {
      setModelId(modelsForTarget[0]?.model_id ?? `with_lags_CNN-${target}`);
    }
  }, [modelsForTarget, modelId, target]);

  useEffect(() => {
    let alive = true;
    const timer = window.setTimeout(() => {
      setLoading(true);
      setError(null);
      api.anomalies(wellId, range.from, range.to, modelId, torqueT, pressureT, false)
        .then(d => { if (alive) { setData(d); setLoading(false); setPage(1); } })
        .catch((e: Error) => { if (alive) { setError(e.message); setLoading(false); } });
    }, 250);
    return () => { alive = false; window.clearTimeout(timer); };
  }, [wellId, range.from, range.to, modelId, torqueT, pressureT, refreshKey, reload]);

  const allRows = data?.items ?? [];
  const rows = useMemo(() => onlyAlerts ? allRows.filter(r => r.status !== 'normal') : allRows, [allRows, onlyAlerts]);
  const pages = Math.max(1, Math.ceil(rows.length / pageSize));
  const pageRows = rows.slice((page - 1) * pageSize, page * pageSize);
  const counts = data?.counts;

  const chartItems = useMemo(() => {
    if (!data) return [];
    // For chart, show rows where the selected target has a prediction
    return data.items.filter(r => target === 'M' ? r.torque_pred !== null : r.pressure_pred !== null);
  }, [data, target]);
  const chartOption = useMemo(
    () => anomalyBarOption(chartItems, target, target === 'M' ? torqueT : pressureT),
    [chartItems, target, torqueT, pressureT],
  );

  const downloadCsv = () => {
    const header = ['Глубина, м', 'Порода', 'Модель', 'M факт', 'M прогноз', 'ΔM', 'P факт', 'P прогноз', 'ΔP', 'Статус'];
    const body = rows.map(r => [r.depth_m, r.rock ?? '', r.model_id, r.torque_fact, r.torque_pred, r.torque_error,
      r.pressure_fact, r.pressure_pred, r.pressure_error, r.status]);
    exportCsv(`anomalies_${modelId}_${Math.round(range.from)}-${Math.round(range.to)}.csv`, [header, ...body]);
  };

  const share = counts && counts.total ? (100 * counts.deviation / counts.total) : 0;

  return (
    <div className="page">
      <PageHeader
        eyebrow={<><span className="live-dot" /> Аномалии · виртуальный датчик</>}
        title="Отклонения фактических замеров от прогноза"
        subtitle="Расхождение прогноза с показаниями ГТИ — повод обратить внимание на смену породы, износ долота, затяжки или неисправность датчика"
        actions={<Link to="/forecast" className="btn btn-ghost"><Activity size={15} /> Графики прогноза</Link>}
      />

      <RangeBar />

      <Card pad={false} className="anomaly-controls-card">
        <div className="anomaly-controls">
          <TargetTabs value={target} onChange={t => { setTarget(t); setOnlyAlerts(true); }} />
          <div className="control-group">
            <label className="control-label">Модель</label>
            <select className="input" value={modelId} onChange={e => setModelId(e.target.value)}>
              {modelsForTarget.map(m => <option key={m.model_id} value={m.model_id}>{m.display_name} · {m.model_id}</option>)}
            </select>
          </div>
          <div className="control-group">
            <label className="control-label">Порог |ΔM|, кН·м</label>
            <input className="input input-threshold" type="number" step={0.1} min={0.1} max={5} value={torqueText}
                   onChange={e => {
                     const raw = e.target.value.replace(',', '.');
                     setTorqueText(raw);
                     const n = Number(raw);
                     if (Number.isFinite(n) && n > 0) setTorqueT(n);
                   }}
                   onBlur={() => setTorqueText(String(torqueT))} />
          </div>
          <div className="control-group">
            <label className="control-label">Порог |ΔP|, атм</label>
            <input className="input input-threshold" type="number" step={0.5} min={0.5} max={30} value={pressureText}
                   onChange={e => {
                     const raw = e.target.value.replace(',', '.');
                     setPressureText(raw);
                     const n = Number(raw);
                     if (Number.isFinite(n) && n > 0) setPressureT(n);
                   }}
                   onBlur={() => setPressureText(String(pressureT))} />
          </div>
          <label className="check-label anomaly-check">
            <input type="checkbox" checked={onlyAlerts} onChange={e => { setOnlyAlerts(e.target.checked); setPage(1); }} />
            только отклонения и внимание
          </label>
        </div>
      </Card>

      {error && <ErrorState message={error} onRetry={() => setReload(r => r + 1)} />}

      {counts && (
        <div className="anomaly-stats">
          <div className="stat-tile"><span className="stat-icon blue"><Gauge size={18} /></span><div><span>Проверено прогнозов</span><b>{counts.total}</b><small>{modelId.replace('with_lags_', '')} · {Math.round(range.from)}–{Math.round(range.to)} м</small></div></div>
          <div className="stat-tile"><span className="stat-icon red"><AlertOctagon size={18} /></span><div><span>Отклонения</span><b className="text-danger">{counts.deviation}</b><small>{fmt(share, 1)} % от проверенных · M: {counts.torque_deviations}, P: {counts.pressure_deviations}</small></div></div>
          <div className="stat-tile"><span className="stat-icon amber"><AlertTriangle size={18} /></span><div><span>Внимание</span><b className="text-warn">{counts.attention}</b><small>60–100 % от порога</small></div></div>
          <div className="stat-tile"><span className="stat-icon green"><CheckCircle2 size={18} /></span><div><span>Норма</span><b className="text-ok">{counts.normal}</b><small>в пределах порогов</small></div></div>
        </div>
      )}

      <Card
        title={`Ошибка прогноза по глубине · ${meta.short}, ${meta.unit}`}
        subtitle={`Порог отклонения: ${target === 'M' ? `${fmt(torqueT, 1)} кН·м` : `${fmt(pressureT, 1)} атм`} · красные столбцы — выход за порог`}
        icon={<SlidersHorizontal size={18} />}
      >
        {loading && !data ? <Spinner label="Поиск аномалий…" /> : chartItems.length ? (
          <EChart option={chartOption} height={250} />
        ) : (
          <div className="state-box state-empty">Для выбранной модели и цели нет прогнозов — выберите контрольный интервал 5190–5411 м.</div>
        )}
      </Card>

      <Card
        title="Журнал отклонений"
        subtitle={counts ? `Показано ${rows.length} из ${counts.total} проверенных точек` : '—'}
        icon={<ShieldAlert size={18} />}
        actions={
          <div className="inline-actions">
            <StatusPill tone="danger">отклонение &gt; порога</StatusPill>
            <StatusPill tone="warn">внимание &gt; 60 % порога</StatusPill>
            <button className="btn btn-ghost btn-sm" onClick={downloadCsv}><Download size={14} /> CSV</button>
          </div>
        }
        pad={false}
      >
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>Глубина, м</th>
                <th>Порода</th>
                <th className="num">M факт</th>
                <th className="num">M прогноз</th>
                <th className="num">ΔM, кН·м</th>
                <th className="num">P факт</th>
                <th className="num">P прогноз</th>
                <th className="num">ΔP, атм</th>
                <th>Статус</th>
              </tr>
            </thead>
            <tbody>
              {pageRows.map((r: AnomalyRow) => (
                <tr key={`${r.depth_m}-${r.status}`} className={r.status === 'deviation' ? 'row-danger' : r.status === 'attention' ? 'row-warn' : ''}>
                  <td><b>{fmt(r.depth_m, 0)}</b></td>
                  <td>{r.rock ? <span className="rock-tag">{r.rock}</span> : '—'}</td>
                  <td className="num">{fmt(r.torque_fact, 2)}</td>
                  <td className="num">{fmt(r.torque_pred, 2)}</td>
                  <td className={`num ${r.torque_abs_error > torqueT ? 'text-danger bold' : ''}`}>{fmtSigned(r.torque_error, 2)}</td>
                  <td className="num">{fmt(r.pressure_fact, 1)}</td>
                  <td className="num">{fmt(r.pressure_pred, 1)}</td>
                  <td className={`num ${r.pressure_abs_error > pressureT ? 'text-danger bold' : ''}`}>{fmtSigned(r.pressure_error, 2)}</td>
                  <td><StatusPill tone={r.status === 'deviation' ? 'danger' : r.status === 'attention' ? 'warn' : 'ok'}>{r.status === 'deviation' ? 'отклонение' : r.status === 'attention' ? 'внимание' : 'норма'}</StatusPill></td>
                </tr>
              ))}
              {!pageRows.length && (
                <tr><td colSpan={9}><div className="state-box state-empty"><Info size={18} /><div><b>Отклонений не обнаружено</b><div className="muted">Попробуйте снизить пороги или снять фильтр «только отклонения».</div></div></div></td></tr>
              )}
            </tbody>
          </table>
        </div>
        <div className="table-footer">
          <span className="muted">Стр. {page} из {pages} · {rows.length} записей</span>
          <div className="pager">
            <button className="btn btn-ghost btn-sm" disabled={page <= 1} onClick={() => setPage(p => p - 1)}><ArrowLeft size={14} /></button>
            <button className="btn btn-ghost btn-sm" disabled={page >= pages} onClick={() => setPage(p => p + 1)}><ArrowRight size={14} /></button>
          </div>
        </div>
      </Card>
    </div>
  );
}
