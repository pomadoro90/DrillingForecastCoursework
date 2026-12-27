import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity, AlertTriangle, ArrowLeft, ArrowRight, Calculator, CheckCircle2, Download, Info, Loader2,
  PlayCircle, SlidersHorizontal, Timer, TrendingUp,
} from 'lucide-react';
import { api } from '../api';
import { residualOption, seriesOption } from '../charts';
import EChart from '../components/EChart';
import { Card, EmptyState, ErrorState, PageHeader, RangeBar, Spinner, StatusPill, TargetTabs } from '../components/ui';
import { useApp } from '../state';
import type { PredictResponse, SeriesResponse, Target } from '../types';
import { computeMetrics, exportCsv, fmt, fmtInt, fmtSigned, TARGET_META } from '../utils';

interface PointRow {
  depth: number;
  rock: string | null;
  actual: number | null;
  pred: number | null;
  error: number | null;
  absError: number | null;
  status: 'deviation' | 'attention' | 'normal';
}

export default function ForecastPage() {
  const { wellId, range, refreshKey, well } = useApp();
  const [target, setTarget] = useState<Target>('M');
  const [series, setSeries] = useState<SeriesResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reload, setReload] = useState(0);

  const [depthInput, setDepthInput] = useState('5266');
  const [predictRes, setPredictRes] = useState<PredictResponse | null>(null);
  const [predicting, setPredicting] = useState(false);
  const [predictError, setPredictError] = useState<string | null>(null);

  const [page, setPage] = useState(1);
  const [sortMode, setSortMode] = useState<'depth' | 'error'>('depth');
  const [onlyAlerts, setOnlyAlerts] = useState(false);
  const pageSize = 12;

  useEffect(() => {
    let alive = true;
    setLoading(true);
    setError(null);
    api.series(wellId, range.from, range.to, target)
      .then(d => { if (alive) { setSeries(d); setLoading(false); setPage(1); } })
      .catch((e: Error) => { if (alive) { setError(e.message); setLoading(false); } });
    return () => { alive = false; };
  }, [wellId, range.from, range.to, target, refreshKey, reload]);

  const meta = TARGET_META[target];
  const modelEntry = series ? Object.entries(series.predictions)[0] : null;
  const modelId = modelEntry?.[0] ?? '';
  const modelData = modelEntry?.[1] ?? null;

  const chartOption = useMemo(() => {
    if (!series || !modelEntry) return null;
    return seriesOption(series.depths, series.actual, [{
      key: modelEntry[0], name: modelEntry[1].display_name,
      values: modelEntry[1].values, color: TARGET_META[target].color,
    }], target);
  }, [series, modelEntry, target]);

  const residual = useMemo(() => {
    if (!series || !modelData) return null;
    return residualOption(series.depths, series.actual, modelData.values, target);
  }, [series, modelData, target]);

  const metrics = useMemo(() => computeMetrics(series?.actual ?? [], modelData?.values ?? []), [series, modelData]);

  const rows = useMemo<PointRow[]>(() => {
    if (!series || !modelData) return [];
    const devT = target === 'M' ? 0.5 : 3;
    const attT = target === 'M' ? 0.3 : 2;
    const out: PointRow[] = [];
    for (let i = 0; i < series.depths.length; i++) {
      const a = series.actual[i], p = modelData.values[i];
      if (p === null || p === undefined) continue;
      const err = a !== null && a !== undefined ? p - a : null;
      const abs = err !== null ? Math.abs(err) : null;
      const status: PointRow['status'] = abs === null ? 'normal' : abs > devT ? 'deviation' : abs > attT ? 'attention' : 'normal';
      out.push({ depth: series.depths[i], rock: series.rocks?.[i] ?? null, actual: a, pred: p, error: err, absError: abs, status });
    }
    if (sortMode === 'error') out.sort((a, b) => (b.absError ?? -1) - (a.absError ?? -1));
    return out;
  }, [series, modelData, target, sortMode]);

  const visibleRows = useMemo(() => rows.filter(r => !onlyAlerts || r.status !== 'normal'), [rows, onlyAlerts]);
  const pages = Math.max(1, Math.ceil(visibleRows.length / pageSize));
  const pageRows = visibleRows.slice((page - 1) * pageSize, page * pageSize);
  const alertCount = rows.filter(r => r.status === 'deviation').length;
  const attentionCount = rows.filter(r => r.status === 'attention').length;

  const runPredict = async () => {
    const d = Number(depthInput.replace(',', '.'));
    if (!Number.isFinite(d)) { setPredictError('Введите корректную глубину'); return; }
    setPredicting(true);
    setPredictError(null);
    try {
      const res = await api.predict(wellId, d);
      setPredictRes(res);
    } catch (e) {
      setPredictError((e as Error).message);
      setPredictRes(null);
    } finally {
      setPredicting(false);
    }
  };

  const downloadCsv = () => {
    const header = ['Глубина, м', 'Порода', 'Факт', 'Прогноз', 'Ошибка', '|Ошибка|', 'Статус'];
    const data = visibleRows.map(r => [r.depth, r.rock ?? '', r.actual, r.pred, r.error, r.absError, r.status]);
    exportCsv(`forecast_${target}_${Math.round(range.from)}-${Math.round(range.to)}.csv`, [header, ...data]);
  };

  return (
    <div className="page">
      <PageHeader
        eyebrow={<><span className="live-dot" /> Прогноз и факт · {well?.name ?? wellId}</>}
        title="Диагностика прогноза по глубине"
        subtitle="Сравнение фактических показаний ГТИ с прогнозом ансамблевой CNN-модели, анализ ошибок и расчёт прогноза в реальном времени"
        actions={<StatusPill tone="info">горизонт 1 м · шаг 1 м</StatusPill>}
      />

      <RangeBar />

      <div className="forecast-toolbar card">
        <TargetTabs value={target} onChange={setTarget} />
        <div className="toolbar-divider" />
        <div className="forecast-live-form">
          <div className="live-form-label"><Calculator size={15} /> Расчёт прогноза на глубине</div>
          <div className="live-form-row">
            <input
              className="input" type="number" min={well?.depth_from_m ?? 3438} max={well?.depth_to_m ?? 5411}
              value={depthInput} onChange={e => setDepthInput(e.target.value)}
              onKeyDown={e => e.key === 'Enter' && runPredict()}
            />
            <span className="muted">м</span>
            <button className="btn btn-primary" onClick={runPredict} disabled={predicting}>
              {predicting ? <Loader2 size={15} className="spin" /> : <PlayCircle size={15} />} Рассчитать
            </button>
          </div>
        </div>
        {predictRes && (
          <div className="predict-result">
            <div className="predict-result-head">
              <CheckCircle2 size={15} /> Прогноз на {fmt(predictRes.depth_m, 0)} м
              <span className="predict-time"><Timer size={12} /> {fmt(predictRes.total_latency_ms, 1)} мс</span>
            </div>
            <div className="predict-values">
              {predictRes.predictions.map(p => (
                <div key={p.target} className={`predict-chip predict-${p.target}`}>
                  <span>{p.target === 'M' ? 'M' : 'P'}</span>
                  <b>{fmt(p.value, p.target === 'M' ? 2 : 1)}</b>
                  <small>{p.target === 'M' ? 'кН·м' : 'атм'}</small>
                </div>
              ))}
            </div>
          </div>
        )}
        {predictError && (
          <div className="predict-error"><AlertTriangle size={15} /> {predictError}</div>
        )}
      </div>

      {loading && !series ? <Spinner label="Загрузка прогнозов…" /> : error && !series ? (
        <ErrorState message={error} onRetry={() => setReload(r => r + 1)} />
      ) : series && !modelData ? (
        <Card>
          <EmptyState
            title="Для выбранного интервала прогнозов нет"
            hint="Прогнозы в базе рассчитаны для контрольного интервала 5190–5411 м. Выберите его в переключателе интервалов или запустите расчёт на странице «Данные»."
          />
        </Card>
      ) : series && modelData ? (
        <>
          <div className="metric-strip metric-strip-card">
            <div><span>Модель</span><b className="metric-model" style={{ color: meta.color }}>{modelData.display_name}</b></div>
            <div><span>MAE</span><b>{fmt(metrics.mae, 3)} <small>{meta.unit}</small></b></div>
            <div><span>RMSE</span><b>{fmt(metrics.rmse, 3)}</b></div>
            <div><span>R²</span><b>{fmt(metrics.r2, 3)}</b></div>
            <div><span>ΔR² приращения</span><b>{fmt(metrics.deltaR2, 3)}</b></div>
            <div><span>Смещение</span><b>{fmtSigned(metrics.bias, 3)}</b></div>
            <div><span>p95 / макс. ошибка</span><b>{fmt(metrics.p95, 2)} / {fmt(metrics.maxAbs, 2)}</b></div>
            <div><span>Точек</span><b>{metrics.n}</b></div>
          </div>

          <Card
            title={`${meta.label}, ${meta.unit}`}
            subtitle={`Факт ГТИ и прогноз · ${Math.round(range.from)}–${Math.round(range.to)} м · средний инференс ${fmt(modelData.avg_latency_ms, 1)} мс`}
            icon={<Activity size={18} />}
            actions={
              <div className="inline-actions">
                <StatusPill tone="orange">отклонений: {alertCount}</StatusPill>
                <StatusPill tone="warn">внимание: {attentionCount}</StatusPill>
              </div>
            }
          >
            {chartOption && <EChart option={chartOption} height={360} />}
            <div className="residual-head">
              <span><b>Ошибка прогноза</b> (прогноз − факт) по глубине</span>
              <span className="legend-inline">
                <i className="lg-dot" style={{ background: '#f59e0b' }} /> завышение
                <i className="lg-dot" style={{ background: '#3b82f6' }} /> занижение
                <i className="lg-dot" style={{ background: '#dc2626' }} /> порог {target === 'M' ? '0,5 кН·м' : '3 атм'}
              </span>
            </div>
            {residual && <EChart option={residual} height={130} />}
          </Card>

          <div className="forecast-bottom-grid">
            <Card
              title="Таблица прогнозов"
              subtitle={`${modelData.display_name} · ${visibleRows.length} строк`}
              icon={<SlidersHorizontal size={18} />}
              actions={
                <div className="inline-actions">
                  <label className="check-label">
                    <input type="checkbox" checked={onlyAlerts} onChange={e => { setOnlyAlerts(e.target.checked); setPage(1); }} />
                    только отклонения
                  </label>
                  <select className="input input-sm" value={sortMode} onChange={e => { setSortMode(e.target.value as 'depth' | 'error'); setPage(1); }}>
                    <option value="depth">по глубине</option>
                    <option value="error">по |ошибке|</option>
                  </select>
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
                      <th className="num">Факт, {meta.unit}</th>
                      <th className="num">Прогноз, {meta.unit}</th>
                      <th className="num">Ошибка</th>
                      <th className="num">|Ошибка|</th>
                      <th>Статус</th>
                    </tr>
                  </thead>
                  <tbody>
                    {pageRows.map(r => (
                      <tr key={r.depth} className={r.status === 'deviation' ? 'row-danger' : r.status === 'attention' ? 'row-warn' : ''}>
                        <td><b>{fmt(r.depth, 0)}</b></td>
                        <td>{r.rock ? <span className="rock-tag">{r.rock}</span> : '—'}</td>
                        <td className="num">{fmt(r.actual, 2)}</td>
                        <td className="num">{fmt(r.pred, 2)}</td>
                        <td className={`num ${r.error !== null && r.error > 0 ? 'text-warn' : 'text-info'}`}>{fmtSigned(r.error, 2)}</td>
                        <td className="num"><b>{fmt(r.absError, 2)}</b></td>
                        <td><StatusPill tone={r.status === 'deviation' ? 'danger' : r.status === 'attention' ? 'warn' : 'ok'}>{r.status === 'deviation' ? 'отклонение' : r.status === 'attention' ? 'внимание' : 'норма'}</StatusPill></td>
                      </tr>
                    ))}
                    {!pageRows.length && <tr><td colSpan={7}><div className="state-box state-empty">Нет строк по выбранному фильтру</div></td></tr>}
                  </tbody>
                </table>
              </div>
              <div className="table-footer">
                <span className="muted">Стр. {page} из {pages} · всего {visibleRows.length}</span>
                <div className="pager">
                  <button className="btn btn-ghost btn-sm" disabled={page <= 1} onClick={() => setPage(p => p - 1)}><ArrowLeft size={14} /></button>
                  <button className="btn btn-ghost btn-sm" disabled={page >= pages} onClick={() => setPage(p => p + 1)}><ArrowRight size={14} /></button>
                </div>
              </div>
            </Card>

            <Card title="Как читать график" subtitle="Практическая интерпретация" icon={<Info size={18} />}>
              <ul className="insight-list">
                <li><b>Факт (тёмная линия)</b> — показания станции ГТИ на каждом метре проходки.</li>
                <li><b>Прогноз (цветная линия)</b> — среднее 10 независимо обученных сетей CNN, окно 6 м, горизонт 1 м.</li>
                <li><b>Ошибка</b> — разность «прогноз − факт». Для момента порог отклонения 0,5 кН·м, для давления — 3 атм.</li>
                <li><b>ΔR² приращения</b> показывает, насколько модель предсказывает изменение параметра за метр сверх правила «будет как было».</li>
              </ul>
              <div className="insight-callout">
                <TrendingUp size={16} />
                <div>
                  <b>Момент M:</b> CNN снижает MAE на 23 % относительно Ridge (0,224 против 0,290 кН·м) и значимо точнее линейной модели.
                </div>
              </div>
              <div className="insight-callout callout-blue">
                <Info size={16} />
                <div>
                  <b>Давление P:</b> выигрыш нейросети над Ridge незначим — не хватает данных о подаче насосов и гидравлике.
                </div>
              </div>
              <Link to="/anomalies" className="btn btn-ghost btn-sm" style={{ marginTop: 8 }}><AlertTriangle size={14} /> Перейти к аномалиям</Link>
            </Card>
          </div>
        </>
      ) : null}
    </div>
  );
}
