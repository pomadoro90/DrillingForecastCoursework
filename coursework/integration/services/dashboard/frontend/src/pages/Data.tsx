import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowDown, ArrowLeft, ArrowRight, ArrowUp, ArrowUpDown, Database, Download, Filter, Info,
  RefreshCw, RotateCcw, Search, Table2, X,
} from 'lucide-react';
import { api } from '../api';
import { Card, EmptyState, ErrorState, PageHeader, Spinner, StatusPill } from '../components/ui';
import { useApp } from '../state';
import type { MeasurementsResponse } from '../types';
import { exportCsv, fmt } from '../utils';

type SortKey = 'depth_m' | 'pressure_atm' | 'torque_knm' | 'rop_mh' | 'dmk_min_m' | 'mud_density_in_g_cm3' | 'temp_out_c' | 'methane_pct' | 'argillite_pct';

const COLUMNS: { key: SortKey | null; label: string; unit?: string; num?: boolean }[] = [
  { key: 'depth_m', label: 'Глубина', unit: 'м', num: true },
  { key: 'pressure_atm', label: 'P', unit: 'атм', num: true },
  { key: 'torque_knm', label: 'M', unit: 'кН·м', num: true },
  { key: 'rop_mh', label: 'ROP', unit: 'м/ч', num: true },
  { key: 'dmk_min_m', label: 'ДМК', unit: 'мин/м', num: true },
  { key: 'mud_density_in_g_cm3', label: 'ρ', unit: 'г/см³', num: true },
  { key: 'temp_out_c', label: 'T', unit: '°C', num: true },
  { key: 'methane_pct', label: 'C1', unit: '%', num: true },
  { key: 'argillite_pct', label: 'Арг.', unit: '%', num: true },
  { key: null, label: 'Порода' },
  { key: null, label: 'Флаг' },
];

export default function DataPage() {
  const { wellId, refreshKey } = useApp();
  const [data, setData] = useState<MeasurementsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reload, setReload] = useState(0);

  const [rock, setRock] = useState('');
  const [flag, setFlag] = useState('');
  const [searchInput, setSearchInput] = useState('');
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);
  const [sort, setSort] = useState<SortKey>('depth_m');
  const [order, setOrder] = useState<'asc' | 'desc'>('asc');
  const [exporting, setExporting] = useState(false);
  const pageSize = 15;

  useEffect(() => {
    const t = window.setTimeout(() => { setSearch(searchInput.trim()); setPage(1); }, 350);
    return () => window.clearTimeout(t);
  }, [searchInput]);

  useEffect(() => { setPage(1); }, [rock, flag, wellId]);

  useEffect(() => {
    let alive = true;
    setLoading(true);
    setError(null);
    api.measurements({ wellId, rock: rock || undefined, flag: flag || undefined, search: search || undefined, page, pageSize, sort, order })
      .then(d => { if (alive) { setData(d); setLoading(false); } })
      .catch((e: Error) => { if (alive) { setError(e.message); setLoading(false); } });
    return () => { alive = false; };
  }, [wellId, rock, flag, search, page, sort, order, refreshKey, reload]);

  const toggleSort = (key: SortKey) => {
    if (sort === key) setOrder(o => (o === 'asc' ? 'desc' : 'asc'));
    else { setSort(key); setOrder(key === 'depth_m' ? 'asc' : 'desc'); }
    setPage(1);
  };

  const resetFilters = () => { setRock(''); setFlag(''); setSearchInput(''); setPage(1); };

  const pageButtons = useMemo(() => {
    const total = data?.pages ?? 1;
    const cur = page;
    const start = Math.max(1, Math.min(cur - 2, total - 4));
    const end = Math.min(total, start + 4);
    const arr: number[] = [];
    for (let i = start; i <= end; i++) arr.push(i);
    return arr;
  }, [data?.pages, page]);

  const exportAll = useCallback(async () => {
    if (!data) return;
    setExporting(true);
    try {
      const all: MeasurementsResponse['items'] = [];
      let p = 1;
      let pages = data.pages;
      while (p <= pages) {
        const res = await api.measurements({
          wellId, rock: rock || undefined, flag: flag || undefined, search: search || undefined,
          page: p, pageSize: 200, sort, order,
        });
        all.push(...res.items);
        pages = res.pages;
        p += 1;
      }
      const header = ['Глубина, м', 'P, атм', 'M, кН·м', 'ROP, м/ч', 'ДМК, мин/м', 'Плотность, г/см3', 'T выхода, °C',
        'Метан, %', 'Этан, %', 'Аргиллит, %', 'Алевролит, %', 'Песчаник, %', 'Порода', 'Флаг', 'Источник'];
      const rows = all.map(r => [r.depth_m, r.pressure_atm, r.torque_knm, r.rop_mh, r.dmk_min_m, r.mud_density_in_g_cm3,
        r.temp_out_c, r.methane_pct, r.ethane_pct, r.argillite_pct, r.siltstone_pct, r.sandstone_pct, r.dominant_rock, r.quality_flag, r.source]);
      exportCsv(`measurements_${wellId}.csv`, [header, ...rows]);
    } finally {
      setExporting(false);
    }
  }, [data, wellId, rock, flag, search, sort, order]);

  const hasFilters = Boolean(rock || flag || search);

  return (
    <div className="page">
      <PageHeader
        eyebrow={<><span className="live-dot" /> Каноническая база · measurements</>}
        title="Данные ГТИ и литологии"
        subtitle="Пометровая запись скважины 78929ГБ: показания станции ГТИ, раствор, газовый каротаж и присоединённое описание шлама"
        actions={<Link to="/about" className="btn btn-ghost"><Database size={15} /> О схеме данных</Link>}
      />

      <div className="data-kpi-grid">
        <div className="stat-tile"><span className="stat-icon blue"><Table2 size={18} /></span><div><span>Всего в базе</span><b>{data?.total_all ?? '—'}</b><small>точек с шагом 1 м</small></div></div>
        <div className="stat-tile"><span className="stat-icon violet"><Filter size={18} /></span><div><span>По фильтру</span><b>{data?.total ?? '—'}</b><small>{hasFilters ? 'отфильтровано' : 'без фильтров'}</small></div></div>
        <div className="stat-tile"><span className="stat-icon cyan"><ArrowUpDown size={18} /></span><div><span>Диапазон глубин</span><b>{fmt(data?.range.min_depth, 0)}–{fmt(data?.range.max_depth, 0)}</b><small>метров</small></div></div>
        <div className="stat-tile"><span className="stat-icon green"><Info size={18} /></span><div><span>Страниц</span><b>{data?.pages ?? '—'}</b><small>по {pageSize} строк</small></div></div>
      </div>

      <Card pad={false} className="data-card">
        <div className="data-filters">
          <div className="search-box">
            <Search size={16} />
            <input className="input search-input" placeholder="Поиск: порода, глубина или значение…" value={searchInput}
                   onChange={e => setSearchInput(e.target.value)} />
            {searchInput && <button className="icon-btn clear-btn" onClick={() => setSearchInput('')}><X size={14} /></button>}
          </div>
          <select className="input filter-select" value={rock} onChange={e => setRock(e.target.value)}>
            <option value="">Все породы</option>
            {(data?.rocks ?? []).map(r => <option key={r} value={r}>{r}</option>)}
          </select>
          <select className="input filter-select" value={flag} onChange={e => setFlag(e.target.value)}>
            <option value="">Все флаги качества</option>
            <option value="ok">ok — без примечаний</option>
            <option value="note">note — есть примечание</option>
            <option value="stream">stream — из потока</option>
          </select>
          {hasFilters && <button className="btn btn-ghost btn-sm" onClick={resetFilters}><RotateCcw size={14} /> Сбросить</button>}
          <div className="filters-spacer" />
          <button className="btn btn-ghost btn-sm" onClick={() => setReload(r => r + 1)}><RefreshCw size={14} className={loading ? 'spin' : ''} /> Обновить</button>
          <button className="btn btn-primary btn-sm" onClick={exportAll} disabled={exporting || !data?.total}>
            <Download size={14} /> {exporting ? 'Экспорт…' : 'Экспорт CSV'}
          </button>
        </div>

        {error && !data ? <div style={{ padding: 16 }}><ErrorState message={error} onRetry={() => setReload(r => r + 1)} /></div> : !data && loading ? <Spinner /> : data && data.total === 0 ? (
          <EmptyState title="Ничего не найдено" hint="Измените поисковый запрос или сбросьте фильтры." />
        ) : data ? (
          <>
            <div className={`table-scroll ${loading ? 'table-loading' : ''}`}>
              <table className="data-table compact measurements-table">
                <thead>
                  <tr>
                    {COLUMNS.map(c => (
                      <th key={c.label} className={c.num ? 'num' : ''}>
                        {c.key ? (
                          <button className={`th-sort ${sort === c.key ? 'active' : ''}`} onClick={() => toggleSort(c.key as SortKey)}>
                            {c.label}{c.unit && <span className="th-unit">{c.unit}</span>}
                            {sort === c.key ? (order === 'asc' ? <ArrowUp size={12} /> : <ArrowDown size={12} />) : <ArrowUpDown size={12} className="sort-idle" />}
                          </button>
                        ) : (
                          <span>{c.label}</span>
                        )}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {data.items.map(r => (
                    <tr key={r.depth_m}>
                      <td className="num"><b>{fmt(r.depth_m, 0)}</b></td>
                      <td className="num">{fmt(r.pressure_atm, 1)}</td>
                      <td className="num">{fmt(r.torque_knm, 2)}</td>
                      <td className="num">{fmt(r.rop_mh, 1)}</td>
                      <td className="num">{fmt(r.dmk_min_m, 2)}</td>
                      <td className="num">{fmt(r.mud_density_in_g_cm3, 2)}</td>
                      <td className="num">{fmt(r.temp_out_c, 1)}</td>
                      <td className="num">{fmt(r.methane_pct, 3)}</td>
                      <td className="num">{r.argillite_pct === null ? <span className="null-val">null</span> : fmt(r.argillite_pct, 0)}</td>
                      <td>{r.dominant_rock ? <span className={`rock-tag ${r.dominant_rock === 'Песчаник' ? 'sand' : 'silt'}`}>{r.dominant_rock}</span> : '—'}</td>
                      <td>{r.quality_flag === 'note' ? <StatusPill tone="warn">note</StatusPill> : r.quality_flag === 'stream' ? <StatusPill tone="info">stream</StatusPill> : <StatusPill tone="ok">ok</StatusPill>}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="table-footer data-footer">
              <span className="muted">
                Показано {(page - 1) * pageSize + 1}–{Math.min(page * pageSize, data.total)} из {data.total}
                {hasFilters && ` (всего ${data.total_all})`}
              </span>
              <div className="pager">
                <button className="btn btn-ghost btn-sm" disabled={page <= 1} onClick={() => setPage(1)} title="В начало">«</button>
                <button className="btn btn-ghost btn-sm" disabled={page <= 1} onClick={() => setPage(p => p - 1)}><ArrowLeft size={14} /></button>
                {pageButtons.map(p => (
                  <button key={p} className={`page-btn ${p === page ? 'active' : ''}`} onClick={() => setPage(p)}>{p}</button>
                ))}
                <button className="btn btn-ghost btn-sm" disabled={page >= data.pages} onClick={() => setPage(p => p + 1)}><ArrowRight size={14} /></button>
                <button className="btn btn-ghost btn-sm" disabled={page >= data.pages} onClick={() => setPage(data.pages)} title="В конец">»</button>
              </div>
            </div>
          </>
        ) : null}
      </Card>

      <div className="data-note">
        <Info size={15} />
        <span>Пропуски доли аргиллита сохранены как <code>NULL</code> и не заполняются в ETL: модель-потребитель заменяет их медианой обучающего интервала и добавляет признак <code>argillite_missing</code>. Флаг <code>note</code> означает наличие примечания технолога в исходном журнале.</span>
      </div>
    </div>
  );
}
