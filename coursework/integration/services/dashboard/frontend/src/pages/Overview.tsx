import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity, AlertTriangle, ArrowRight, Boxes, Cpu, Database, Gauge, Layers, Play, ShieldCheck, Sparkles, Target as TargetIcon, Timer, TrendingDown,
} from 'lucide-react';
import { api } from '../api';
import { researchBarOption, residualOption, rocksDonutOption, seriesOption } from '../charts';
import EChart from '../components/EChart';
import { Card, ErrorState, PageHeader, RangeBar, Spinner, StatusPill, TargetTabs } from '../components/ui';
import { useApp } from '../state';
import type { Overview, SeriesResponse, Target } from '../types';
import { cleanModelName, fmt, fmtInt, fmtSigned, TARGET_META } from '../utils';

export default function OverviewPage() {
  const { wellId, range, refreshKey } = useApp();
  const [target, setTarget] = useState<Target>('M');
  const [researchTarget, setResearchTarget] = useState<Target>('M');
  const [data, setData] = useState<Overview | null>(null);
  const [series, setSeries] = useState<SeriesResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [seriesLoading, setSeriesLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [seriesError, setSeriesError] = useState<string | null>(null);
  const [reload, setReload] = useState(0);

  useEffect(() => {
    let alive = true;
    setLoading(true);
    setError(null);
    api.overview(wellId, range.from, range.to)
      .then(d => { if (alive) { setData(d); setLoading(false); } })
      .catch((e: Error) => { if (alive) { setError(e.message); setLoading(false); } });
    return () => { alive = false; };
  }, [wellId, range.from, range.to, refreshKey, reload]);

  useEffect(() => {
    let alive = true;
    setSeriesLoading(true);
    setSeriesError(null);
    api.series(wellId, range.from, range.to, target)
      .then(d => { if (alive) { setSeries(d); setSeriesLoading(false); } })
      .catch((e: Error) => { if (alive) { setSeriesError(e.message); setSeriesLoading(false); } });
    return () => { alive = false; };
  }, [wellId, range.from, range.to, target, refreshKey, reload]);

  const targetMeta = TARGET_META[target];
  const live = useMemo(() => data?.live_metrics.find(m => m.target === target) ?? null, [data, target]);
  const research = useMemo(() => data?.research_metrics ?? [], [data]);

  const kpiM = useMemo(() => data?.live_metrics.find(m => m.target === 'M') ?? null, [data]);
  const kpiP = useMemo(() => data?.live_metrics.find(m => m.target === 'P') ?? null, [data]);

  const baselineM = research.find(r => r.target === 'M' && cleanModelName(r.model) === 'Ridge');
  const baselineP = research.find(r => r.target === 'P' && cleanModelName(r.model) === 'Ridge');

  const chartOption = useMemo(() => {
    if (!series) return null;
    const color = TARGET_META[target].color;
    const forecasts = Object.entries(series.predictions).map(([key, v]) => ({
      key, name: v.display_name, values: v.values, color,
    }));
    if (!forecasts.length) return null;
    return seriesOption(series.depths, series.actual, forecasts, target);
  }, [series, target]);

  const residual = useMemo(() => {
    if (!series) return null;
    const first = Object.values(series.predictions)[0];
    if (!first) return null;
    return residualOption(series.depths, series.actual, first.values, target);
  }, [series, target]);

  const rocksOption = useMemo(() => rocksDonutOption(data?.kpis.rocks ?? {}), [data]);
  const researchOption = useMemo(() => researchBarOption(research, researchTarget), [research, researchTarget]);

  if (loading && !data) return <div className="page"><Spinner label="Загрузка обзора…" /></div>;
  if (error && !data) return <div className="page"><ErrorState message={error} onRetry={() => setReload(r => r + 1)} /></div>;
  if (!data) return null;

  const improvement = (cur: number | null | undefined, base: number | undefined) =>
    cur !== null && cur !== undefined && base ? ((cur - base) / base) * 100 : null;

  const avgLatency = series ? Object.values(series.predictions).map(p => p.avg_latency_ms).filter((v): v is number => v !== null) : [];

  return (
    <div className="page">
      <PageHeader
        eyebrow={<><span className="live-dot" /> Скважина {data.well.name} · {data.well.field} месторождение · куст {data.well.cluster}</>}
        title="Прогноз режимных параметров бурения"
        subtitle="Интегрированная компьютерная модель: данные ГТИ и шлама, ансамбли CNN, потоковый контур MQTT → RabbitMQ → PostgreSQL → FastAPI"
        actions={
          <>
            <StatusPill tone="info">Горизонт 1 м</StatusPill>
            <Link to="/forecast" className="btn btn-primary"><Play size={15} /> Рассчитать прогноз</Link>
          </>
        }
      />

      <RangeBar />

      <div className="kpi-grid">
        <KpiCard
          label="MAE · момент M" value={kpiM?.mae ?? null} digits={3} unit="кН·м"
          icon={<TargetIcon size={18} />} tone="orange"
          delta={improvement(kpiM?.mae, baselineM?.mae)} deltaSuffix="% к Ridge"
          foot={`Ridge: ${baselineM ? fmt(baselineM.mae, 3) : '—'} кН·м`}
        />
        <KpiCard
          label="R² · момент M" value={kpiM?.r2 ?? null} digits={3} unit=""
          icon={<Gauge size={18} />} tone="orange"
          foot={`ΔR² приращения: ${fmt(kpiM?.delta_r2, 3)}`}
          badge={kpiM?.r2 != null && kpiM.r2 > 0.6 ? 'высокая точность' : undefined}
        />
        <KpiCard
          label="MAE · давление P" value={kpiP?.mae ?? null} digits={3} unit="атм"
          icon={<Activity size={18} />} tone="blue"
          delta={improvement(kpiP?.mae, baselineP?.mae)} deltaSuffix="% к Ridge"
          foot={`Ridge: ${baselineP ? fmt(baselineP.mae, 3) : '—'} атм`}
        />
        <KpiCard
          label="R² · давление P" value={kpiP?.r2 ?? null} digits={3} unit=""
          icon={<TrendingDown size={18} />} tone="blue"
          foot={`ΔR² приращения: ${fmt(kpiP?.delta_r2, 3)}`}
          badge={kpiP?.r2 != null ? 'выигрыш над Ridge незначим' : undefined}
          badgeTone="neutral"
        />
        <KpiCard
          label="Точек в интервале" value={data.kpis.measurements_in_range} digits={0} unit=""
          icon={<Database size={18} />} tone="violet"
          foot={`${fmtInt(data.kpis.predictions_in_range)} прогнозов · всего ${fmtInt(data.kpis.measurements_total)} точек`}
        />
      </div>

      <div className="overview-grid">
        <div className="col-main">
          <Card
            title="Факт и прогноз по глубине"
            subtitle={`${targetMeta.label}, ${targetMeta.unit} · интервал ${Math.round(range.from)}–${Math.round(range.to)} м`}
            icon={<Activity size={18} />}
            actions={<TargetTabs value={target} onChange={setTarget} />}
          >
            {live && (
              <div className="metric-strip">
                <div><span>MAE</span><b>{fmt(live.mae, 3)}</b></div>
                <div><span>RMSE</span><b>{fmt(live.rmse, 3)}</b></div>
                <div><span>R²</span><b>{fmt(live.r2, 3)}</b></div>
                <div><span>ΔR²</span><b>{fmt(live.delta_r2, 3)}</b></div>
                <div><span>p95 ошибки</span><b>{fmt(live.p95_abs_error, 2)}</b></div>
                <div><span>Макс. ошибка</span><b>{fmt(live.max_abs_error, 2)}</b></div>
                <div className="metric-strip-note">n = {live.n} точек</div>
              </div>
            )}
            {seriesLoading && !series ? <Spinner /> : seriesError ? <ErrorState message={seriesError} /> : chartOption ? (
              <>
                <EChart option={chartOption} height={340} />
                <div className="residual-head">
                  <span><b>Ошибка прогноза</b> (прогноз − факт)</span>
                  <span className="legend-inline">
                    <i className="lg-dot" style={{ background: '#f59e0b' }} /> завышение
                    <i className="lg-dot" style={{ background: '#3b82f6' }} /> занижение
                    <i className="lg-dot" style={{ background: '#dc2626' }} /> выход за порог {target === 'M' ? '0,5 кН·м' : '3 атм'}
                  </span>
                </div>
                {residual && <EChart option={residual} height={118} />}
              </>
            ) : (
              <div className="state-box state-empty">Для выбранного интервала прогнозов нет — они рассчитаны для 5190–5411 м.</div>
            )}
          </Card>

          <Card
            title="Сравнение моделей на контрольном интервале"
            subtitle="MAE, среднее по ансамблю 10 запусков; чем короче полоса — тем точнее"
            icon={<Layers size={18} />}
            actions={
              <div className="inline-actions">
                <TargetTabs value={researchTarget} onChange={setResearchTarget} />
                <Link to="/quality" className="btn btn-ghost btn-sm">Все метрики <ArrowRight size={14} /></Link>
              </div>
            }
          >
            <div className="research-note">
              {researchTarget === 'M'
                ? 'CNN снижает MAE относительно Ridge на 23 % (p < 0,001); TCN и MT-TCN также значимо точнее линейной модели.'
                : 'Для давления выигрыш нейросетей над Ridge статистически незначим: не хватает данных о подаче насосов и гидравлике.'}
            </div>
            <EChart option={researchOption} height={294} />
          </Card>
        </div>

        <div className="col-side">
          <Card title="Модели в контуре" subtitle={`${data.models.length} ансамбля · инференс на CPU`} icon={<Cpu size={18} />}>
            <div className="model-list">
              {data.models.map(m => {
                const mTarget = m.targets[0];
                const tm = TARGET_META[mTarget];
                const lat = series?.predictions[m.model_id]?.avg_latency_ms ?? null;
                return (
                  <div className="model-item" key={m.model_id}>
                    <div className="model-item-top">
                      <span className="model-badge" style={{ background: tm.soft, color: tm.color }}>{m.display_name}</span>
                      <StatusPill tone="ok" dot>активна</StatusPill>
                    </div>
                    <div className="model-item-desc">
                      {m.architecture} · прогноз {mTarget === 'M' ? 'момента M' : 'давления P'} · {tm.unit}
                    </div>
                    <div className="model-specs">
                      <div><span>Окно</span><b>{m.window} м</b></div>
                      <div><span>Признаков</span><b>{m.n_features}</b></div>
                      <div><span>Ансамбль</span><b>{m.n_models} × {fmtInt(m.n_params)}</b></div>
                      <div><span>Артефакт</span><b>{fmt(m.artifact_size_kb, 0)} КБ</b></div>
                    </div>
                    {lat !== null && <div className="model-latency"><Timer size={13} /> средний инференс {fmt(lat, 1)} мс</div>}
                  </div>
                );
              })}
            </div>
          </Card>

          <Card
            title="Последние отклонения"
            subtitle={`Порог: |ΔM| > ${data.anomaly_thresholds.torque_knm} кН·м или |ΔP| > ${data.anomaly_thresholds.pressure_atm} атм`}
            icon={<AlertTriangle size={18} />}
            actions={<Link to="/anomalies" className="btn btn-ghost btn-sm">Все <ArrowRight size={14} /></Link>}
          >
            {data.anomalies_top.length === 0 ? (
              <div className="state-box state-empty">Отклонений не обнаружено</div>
            ) : (
              <div className="anomaly-mini-list">
                {data.anomalies_top.slice(0, 5).map((a, i) => (
                  <Link to="/anomalies" className="anomaly-mini" key={`${a.depth_m}-${a.model_id}-${i}`}>
                    <span className={`anomaly-depth ${a.status}`}>{fmt(a.depth_m, 0)} м</span>
                    <div className="anomaly-mini-text">
                      <b>{a.torque_error !== null ? `ΔM ${fmtSigned(a.torque_error, 2)} кН·м` : `ΔP ${fmtSigned(a.pressure_error, 2)} атм`}</b>
                      <span>{a.rock ?? '—'} · {a.model_id.replace('with_lags_', '')}</span>
                    </div>
                    <span className={`dot-severity ${a.status}`} />
                  </Link>
                ))}
              </div>
            )}
            <div className="side-summary">
              <div><ShieldCheck size={14} /><span>Проверено</span><b>{data.anomaly_counts.total}</b></div>
              <div><AlertTriangle size={14} /><span>Отклонений</span><b className="text-danger">{data.anomaly_counts.deviation}</b></div>
              <div><Sparkles size={14} /><span>Доля</span><b>{fmt(data.kpis.anomalies_share_pct, 1)} %</b></div>
            </div>
          </Card>

          <Card title="Литология и качество данных" subtitle={`Интервал ${Math.round(range.from)}–${Math.round(range.to)} м`} icon={<Boxes size={18} />}>
            <EChart option={rocksOption} height={190} />
            <div className="quality-mini-grid">
              <div><span>Среднее P</span><b>{fmt(data.kpis.avg_pressure_atm, 1)} <small>атм</small></b></div>
              <div><span>Среднее M</span><b>{fmt(data.kpis.avg_torque_knm, 2)} <small>кН·м</small></b></div>
              <div><span>Средняя ROP</span><b>{fmt(data.kpis.avg_rop_mh, 1)} <small>м/ч</small></b></div>
              <div><span>Пропуски argillite</span><b>{fmt(data.kpis.argillite_missing_pct, 1)} <small>%</small></b></div>
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
}

function KpiCard({ label, value, digits, unit, icon, tone, foot, delta, deltaSuffix, badge, badgeTone = 'orange' }: {
  label: string; value: number | null; digits: number; unit: string; icon: React.ReactNode;
  tone: 'orange' | 'blue' | 'violet'; foot?: string; delta?: number | null; deltaSuffix?: string;
  badge?: string; badgeTone?: 'orange' | 'neutral' | 'ok';
}) {
  const good = delta !== null && delta !== undefined && delta < 0;
  return (
    <div className={`kpi-card kpi-${tone}`}>
      <div className="kpi-top">
        <span className="kpi-label">{label}</span>
        <span className={`kpi-icon kpi-icon-${tone}`}>{icon}</span>
      </div>
      <div className="kpi-value-row">
        <span className="kpi-value">{fmt(value, digits)}</span>
        {unit && <span className="kpi-unit">{unit}</span>}
      </div>
      <div className="kpi-foot">
        {badge && <span className={`kpi-badge kpi-badge-${badgeTone}`}>{badge}</span>}
        {delta !== null && delta !== undefined && (
          <span className={`kpi-delta ${good ? 'good' : 'bad'}`}>{fmtSigned(delta, 1)}{deltaSuffix}</span>
        )}
        {foot && <span className="kpi-foot-text">{foot}</span>}
      </div>
    </div>
  );
}
