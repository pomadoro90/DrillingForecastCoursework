import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Activity, Award, BarChart3, BookOpen, CheckCircle2, Database, Gauge, Info, Medal, ShieldAlert, Sparkles } from 'lucide-react';
import { api } from '../api';
import { researchBarOption } from '../charts';
import EChart from '../components/EChart';
import { Card, ErrorState, PageHeader, RangeBar, Spinner, StatusPill, TargetTabs } from '../components/ui';
import { useApp } from '../state';
import type { Overview, ResearchMetric, Target } from '../types';
import { cleanModelName, fmt, fmtSigned, TARGET_META } from '../utils';

export default function QualityPage() {
  const { wellId, range, refreshKey } = useApp();
  const [target, setTarget] = useState<Target>('M');
  const [research, setResearch] = useState<ResearchMetric[]>([]);
  const [overview, setOverview] = useState<Overview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reload, setReload] = useState(0);
  const [onlineLoading, setOnlineLoading] = useState(true);

  useEffect(() => {
    let alive = true;
    setLoading(true);
    setError(null);
    api.researchMetrics(undefined, 'final_test.csv')
      .then(d => { if (alive) { setResearch(d.metrics); setLoading(false); } })
      .catch((e: Error) => { if (alive) { setError(e.message); setLoading(false); } });
    return () => { alive = false; };
  }, [refreshKey, reload]);

  useEffect(() => {
    let alive = true;
    setOnlineLoading(true);
    api.overview(wellId, range.from, range.to)
      .then(d => { if (alive) { setOverview(d); setOnlineLoading(false); } })
      .catch(() => { if (alive) { setOverview(null); setOnlineLoading(false); } });
    return () => { alive = false; };
  }, [wellId, range.from, range.to, refreshKey, reload]);

  const rows = useMemo(() => research
    .filter(r => r.target === target)
    .slice()
    .sort((a, b) => a.mae - b.mae), [research, target]);
  const best = rows[0];
  const ridge = rows.find(r => cleanModelName(r.model) === 'Ridge');
  const chartOption = useMemo(() => researchBarOption(research, target), [research, target]);
  const meta = TARGET_META[target];
  const online = overview?.live_metrics ?? [];

  if (loading && !research.length) return <div className="page"><Spinner label="Загрузка метрик…" /></div>;
  if (error && !research.length) return <div className="page"><ErrorState message={error} onRetry={() => setReload(r => r + 1)} /></div>;

  return (
    <div className="page">
      <PageHeader
        eyebrow={<><span className="live-dot" /> Качество моделей · скважина {wellId}</>}
        title="Оценка точности и сравнение моделей"
        subtitle="Строгая проверка на непробуренном интервале: обучение 3438–4900 м, выбор настроек 4900–5150 м, однократная оценка на 5190–5411 м (222 точки)"
        actions={<StatusPill tone="info">611 конфигураций · 1993 обучения</StatusPill>}
      />

      <div className="quality-hero-grid">
        <div className="mini-stat-card">
          <div className="mini-stat-icon orange"><Award size={19} /></div>
          <div><span>Лучшая модель для момента M</span><b>CNN · MAE {fmt(research.find(r => r.target === 'M' && cleanModelName(r.model) === 'CNN-M')?.mae ?? null, 3)} кН·м</b><small>на 23 % точнее Ridge, p &lt; 0,001</small></div>
        </div>
        <div className="mini-stat-card">
          <div className="mini-stat-icon blue"><BarChart3 size={19} /></div>
          <div><span>Лучшая модель для давления P</span><b>CNN · MAE {fmt(research.find(r => r.target === 'P' && cleanModelName(r.model) === 'CNN-P')?.mae ?? null, 3)} атм</b><small>преимущество над Ridge незначимо</small></div>
        </div>
        <div className="mini-stat-card">
          <div className="mini-stat-icon violet"><ShieldAlert size={19} /></div>
          <div><span>Протокол проверки</span><b>блочное разбиение по глубине</b><small>без утечки через соседние метры</small></div>
        </div>
      </div>

      <Card
        title="Исследовательские метрики · контрольный интервал"
        subtitle="Ансамбли 10 запусков, сценарий with_lags, источник final_test.csv · MAE, RMSE, R²"
        icon={<Medal size={18} />}
        actions={<TargetTabs value={target} onChange={setTarget} />}
      >
        <div className="quality-grid">
          <div className="quality-chart">
            <EChart option={chartOption} height={310} />
            <div className="chart-caption">Средняя абсолютная ошибка (MAE), {meta.unit}. Выделена лучшая модель.</div>
          </div>
          <div className="quality-table-wrap">
            <div className="table-scroll">
              <table className="data-table compact">
                <thead>
                  <tr>
                    <th>#</th>
                    <th>Модель</th>
                    <th className="num">MAE</th>
                    <th className="num">RMSE</th>
                    <th className="num">R²</th>
                    <th className="num">Δ к Ridge</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r, i) => {
                    const isBest = r === best;
                    const isRidge = cleanModelName(r.model) === 'Ridge';
                    const diff = ridge && !isRidge ? ((r.mae - ridge.mae) / ridge.mae) * 100 : null;
                    return (
                      <tr key={r.model} className={isBest ? 'row-best' : ''}>
                        <td>{isBest ? <Medal size={15} className="medal" /> : i + 1}</td>
                        <td>
                          <b>{cleanModelName(r.model)}</b>
                          {isBest && <span className="tag tag-best">лучшая</span>}
                          {isRidge && <span className="tag tag-base">baseline</span>}
                        </td>
                        <td className="num"><b>{fmt(r.mae, 3)}</b></td>
                        <td className="num">{fmt(r.rmse, 3)}</td>
                        <td className="num">{fmt(r.r2, 3)}</td>
                        <td className={`num ${diff !== null ? (diff < 0 ? 'text-ok' : 'text-muted') : 'text-muted'}`}>
                          {diff !== null ? `${fmtSigned(diff, 1)} %` : '—'}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        </div>
        <div className="quality-notes">
          {target === 'M' ? (
            <>
              <div className="insight-callout"><CheckCircle2 size={16} /><div><b>CNN, TCN и MT-TCN</b> статистически значимо превосходят Ridge после поправки Холма (p &lt; 0,001). CNN объясняет 66 % колебаний приращения момента против 45 % у линейной модели.</div></div>
              <div className="insight-callout callout-blue"><Info size={16} /><div>XGBoost и SVR показали MAE 0,250 кН·м, но после поправки Холма их преимущество незначимо (p = 0,07 и 0,25).</div></div>
            </>
          ) : (
            <>
              <div className="insight-callout callout-blue"><Info size={16} /><div>Для давления разброс MAE невелик (1,32–1,47 атм), ни одно отличие от Ridge не значимо. R² приращения всего 0,09–0,26.</div></div>
              <div className="insight-callout callout-blue"><Info size={16} /><div>Причина физическая: давление определяется подачей насосов и гидравликой циркуляционной системы — этих данных в выборке нет.</div></div>
            </>
          )}
        </div>
      </Card>

      <Card
        title="Онлайн-оценка по сохранённым прогнозам в БД"
        subtitle={`Интервал ${Math.round(range.from)}–${Math.round(range.to)} м · метрики пересчитываются по таблице predictions при каждом запросе`}
        icon={<Database size={18} />}
        actions={<Link to="/forecast" className="btn btn-ghost btn-sm"><Activity size={14} /> Открыть графики</Link>}
      >
        <RangeBar compact />
        {onlineLoading ? <Spinner label="Расчёт онлайн-метрик…" /> : online.length === 0 ? (
          <div className="state-box state-empty">
            <Info size={18} />
            <div>
              <b>В выбранном интервале нет сохранённых прогнозов</b>
              <div className="muted">Прогнозы рассчитываются для 5190–5411 м. Запустите эмулятор или выполните расчёт через POST /predict/range.</div>
            </div>
          </div>
        ) : (
          <div className="table-scroll">
            <table className="data-table compact">
              <thead>
                <tr>
                  <th>Модель</th>
                  <th>Цель</th>
                  <th className="num">Точек</th>
                  <th className="num">MAE</th>
                  <th className="num">RMSE</th>
                  <th className="num">R²</th>
                  <th className="num">ΔR²</th>
                  <th className="num">Смещение</th>
                  <th className="num">p95 |ошибки|</th>
                  <th className="num">Макс. |ошибка|</th>
                </tr>
              </thead>
              <tbody>
                {online.map(m => (
                  <tr key={`${m.model_id}-${m.target}`}>
                    <td><b>{m.display_name}</b><span className="muted mono"> {m.model_id}</span></td>
                    <td><StatusPill tone={m.target === 'M' ? 'orange' : 'info'}>{m.target === 'M' ? 'Момент M' : 'Давление P'}</StatusPill></td>
                    <td className="num">{m.n}</td>
                    <td className="num"><b>{fmt(m.mae, 3)}</b></td>
                    <td className="num">{fmt(m.rmse, 3)}</td>
                    <td className="num">{fmt(m.r2, 3)}</td>
                    <td className="num">{fmt(m.delta_r2, 3)}</td>
                    <td className="num">{fmtSigned(m.bias, 3)}</td>
                    <td className="num">{fmt(m.p95_abs_error, 2)}</td>
                    <td className="num">{fmt(m.max_abs_error, 2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <div className="quality-footnote">
          <Sparkles size={14} /> Онлайн-метрики совпадают с исследовательскими: для P — MAE 1,326 атм и R² 0,739, для M — MAE 0,224 кН·м и R² 0,613.
        </div>
      </Card>
    </div>
  );
}
