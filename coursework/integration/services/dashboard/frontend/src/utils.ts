import type { DepthRange, RangePreset, ResearchMetric, Target } from './types';

export const PRESETS: { id: RangePreset; label: string; short: string; from?: number; to?: number }[] = [
  { id: 'control', label: 'Контрольный', short: '5190–5411', from: 5190, to: 5411 },
  { id: 'val', label: 'Валидационный', short: '4940–5149', from: 4940, to: 5149 },
  { id: 'all', label: 'Весь ствол', short: '3438–5411', from: 3438, to: 5411 },
  { id: 'custom', label: 'Свой интервал', short: 'вручную' },
];

export const DEFAULT_RANGE: DepthRange = { from: 5190, to: 5411, preset: 'control' };

export const TARGET_META: Record<Target, { label: string; short: string; unit: string; color: string; soft: string }> = {
  M: { label: 'Крутящий момент на роторе', short: 'Момент M', unit: 'кН·м', color: '#f97316', soft: '#fff7ed' },
  P: { label: 'Давление нагнетания', short: 'Давление P', unit: 'атм', color: '#2f6fed', soft: '#eef4ff' },
};

export function fmt(v: number | null | undefined, digits = 2): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '—';
  return v.toLocaleString('ru-RU', { minimumFractionDigits: digits, maximumFractionDigits: digits });
}

export function fmtInt(v: number | null | undefined): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '—';
  return Math.round(v).toLocaleString('ru-RU');
}

export function fmtSigned(v: number | null | undefined, digits = 2): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '—';
  const s = fmt(Math.abs(v), digits);
  return `${v >= 0 ? '+' : '−'}${s}`;
}

export function cleanModelName(name: string): string {
  return name
    .replace(' (лучшая др. базовая)', '')
    .replace('Naive Y(t-1)', 'Naive')
    .replace('LinearRegression', 'Linear');
}

export function prettyModel(name: string): string {
  if (name === 'MT-TCN') return 'MT-TCN';
  if (name.startsWith('with_lags_')) return name.replace('with_lags_', '');
  if (name.startsWith('no_lags_')) return name.replace('no_lags_', '') + ' (без лагов)';
  return name;
}

export function deltaR2(actual: (number | null)[], pred: (number | null)[]): number | null {
  const pairs: [number, number][] = [];
  for (let i = 1; i < actual.length; i++) {
    const a0 = actual[i - 1], a1 = actual[i], p1 = pred[i];
    if (a0 !== null && a1 !== null && p1 !== null) pairs.push([a1 - a0, p1 - a0]);
  }
  if (pairs.length < 3) return null;
  const mean = pairs.reduce((s, [a]) => s + a, 0) / pairs.length;
  let sse = 0, sst = 0;
  for (const [a, p] of pairs) {
    sse += (a - p) ** 2;
    sst += (a - mean) ** 2;
  }
  return sst > 0 ? 1 - sse / sst : null;
}

export function exportCsv(filename: string, rows: (string | number | null | undefined)[][]) {
  const csv = rows.map(r => r.map(cell => {
    const s = cell === null || cell === undefined ? '' : String(cell);
    return /[";\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  }).join(';')).join('\n');
  const blob = new Blob(['\uFEFF' + csv], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export function rankMetrics(metrics: ResearchMetric[], target: Target): ResearchMetric[] {
  return metrics
    .filter(m => m.target === target)
    .slice()
    .sort((a, b) => a.mae - b.mae);
}

export function sleep(ms: number) {
  return new Promise(resolve => setTimeout(resolve, ms));
}

export interface ComputedMetrics {
  n: number; mae: number | null; rmse: number | null; r2: number | null; deltaR2: number | null;
  bias: number | null; p95: number | null; maxAbs: number | null;
}

export function computeMetrics(actual: (number | null)[], pred: (number | null)[]): ComputedMetrics {
  const pairs: [number, number][] = [];
  for (let i = 0; i < actual.length; i++) {
    const a = actual[i], p = pred[i];
    if (a !== null && a !== undefined && p !== null && p !== undefined) pairs.push([a, p]);
  }
  if (!pairs.length) return { n: 0, mae: null, rmse: null, r2: null, deltaR2: null, bias: null, p95: null, maxAbs: null };
  const errs = pairs.map(([a, p]) => p - a);
  const abs = errs.map(Math.abs);
  const mae = errs.reduce((s, v) => s + Math.abs(v), 0) / errs.length;
  const rmse = Math.sqrt(errs.reduce((s, v) => s + v * v, 0) / errs.length);
  const bias = errs.reduce((s, v) => s + v, 0) / errs.length;
  const meanA = pairs.reduce((s, [a]) => s + a, 0) / pairs.length;
  const sst = pairs.reduce((s, [a]) => s + (a - meanA) ** 2, 0);
  const sse = errs.reduce((s, v) => s + v * v, 0);
  const sortedAbs = abs.slice().sort((a, b) => a - b);
  const p95 = sortedAbs[Math.min(sortedAbs.length - 1, Math.floor(sortedAbs.length * 0.95))];
  return {
    n: pairs.length, mae, rmse, bias,
    r2: sst > 0 ? 1 - sse / sst : null,
    deltaR2: deltaR2(actual, pred),
    p95, maxAbs: Math.max(...abs),
  };
}
