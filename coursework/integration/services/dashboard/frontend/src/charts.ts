import type { EChartsOption } from 'echarts';
import type { ResearchMetric, Target } from './types';
import { cleanModelName, fmt, TARGET_META } from './utils';

const INK = '#0f1f33';
const MUTED = '#64748b';
const GRID = '#eef2f7';
const FONT = 'Inter, "Segoe UI", system-ui, -apple-system, sans-serif';

export function seriesOption(
  depths: number[],
  actual: (number | null)[],
  forecasts: { key: string; name: string; values: (number | null)[]; color: string }[],
  target: Target,
): EChartsOption {
  const meta = TARGET_META[target];
  const main = forecasts[0];
  const axisFormatter = (v: number) => fmt(v, target === 'P' ? 0 : 1);
  const series: any[] = [
    {
      name: 'Факт (ГТИ)',
      type: 'line',
      data: actual,
      showSymbol: false,
      symbol: 'circle',
      symbolSize: 6,
      smooth: 0.15,
      lineStyle: { width: 2.4, color: INK },
      itemStyle: { color: INK },
      emphasis: { focus: 'series' },
      z: 3,
    },
    ...forecasts.map((f, idx) => ({
      name: `Прогноз · ${f.name}`,
      type: 'line',
      data: f.values,
      showSymbol: false,
      symbol: 'circle',
      symbolSize: 6,
      smooth: 0.15,
      lineStyle: { width: idx === 0 ? 2.4 : 2, color: f.color, type: idx === 0 ? 'solid' : 'dashed' },
      itemStyle: { color: f.color },
      areaStyle: idx === 0 ? {
        color: {
          type: 'linear', x: 0, y: 0, x2: 0, y2: 1,
          colorStops: [
            { offset: 0, color: f.color + '26' },
            { offset: 1, color: f.color + '02' },
          ],
        },
      } : undefined,
      emphasis: { focus: 'series' },
      z: 2,
    })),
  ];

  return {
    animationDuration: 450,
    textStyle: { fontFamily: FONT },
    color: [INK, ...forecasts.map(f => f.color)],
    grid: { left: 58, right: 22, top: 44, bottom: 64 },
    legend: {
      top: 2, right: 4, icon: 'roundRect', itemWidth: 14, itemHeight: 4, itemGap: 18,
      textStyle: { color: '#475569', fontSize: 12, fontFamily: FONT },
    },
    tooltip: {
      trigger: 'axis',
      backgroundColor: 'rgba(11,22,38,.94)',
      borderWidth: 0,
      padding: [10, 14],
      textStyle: { color: '#e2e8f0', fontSize: 12, fontFamily: FONT },
      axisPointer: { type: 'line', lineStyle: { color: '#94a3b8', type: 'dashed' } },
      formatter: (params: any) => {
        const arr = Array.isArray(params) ? params : [params];
        const i = arr[0]?.dataIndex;
        const depth = depths[i];
        const fact = actual[i];
        const lines = [`<div style="font-weight:600;margin-bottom:6px">Глубина ${fmt(depth, 0)} м</div>`];
        lines.push(`<div style="display:flex;justify-content:space-between;gap:18px"><span style="color:#94a3b8">Факт ГТИ</span><b>${fact === null ? '—' : fmt(fact, 2)} ${meta.unit}</b></div>`);
        forecasts.forEach((f, idx) => {
          const p = arr.find((x: any) => x.seriesIndex === idx + 1)?.value ?? f.values[i];
          if (p === null || p === undefined) return;
          const err = fact !== null && fact !== undefined ? (p as number) - (fact as number) : null;
          lines.push(`<div style="display:flex;justify-content:space-between;gap:18px;margin-top:3px"><span style="color:${f.color}">${f.name}</span><b>${fmt(p as number, 2)} ${meta.unit}</b></div>`);
          if (err !== null) {
            const color = Math.abs(err) > (target === 'M' ? 0.3 : 2) ? '#fca5a5' : '#86efac';
            lines.push(`<div style="display:flex;justify-content:space-between;gap:18px;color:${color};font-size:11px"><span>отклонение</span><span>${err >= 0 ? '+' : '−'}${fmt(Math.abs(err), 2)}</span></div>`);
          }
        });
        return lines.join('');
      },
    },
    xAxis: {
      type: 'category',
      data: depths.map(d => String(Math.round(d))),
      boundaryGap: false,
      name: 'Глубина, м',
      nameLocation: 'middle',
      nameGap: 30,
      nameTextStyle: { color: MUTED, fontSize: 11 },
      axisLine: { lineStyle: { color: '#cbd5e1' } },
      axisTick: { show: false },
      axisLabel: { color: MUTED, fontSize: 11, interval: Math.max(0, Math.floor(depths.length / 9) - 1) },
    },
    yAxis: {
      type: 'value',
      scale: true,
      name: meta.unit,
      nameTextStyle: { color: MUTED, fontSize: 11, padding: [0, 0, 0, 0] },
      axisLabel: { color: MUTED, fontSize: 11, formatter: axisFormatter },
      splitLine: { lineStyle: { color: GRID } },
    },
    dataZoom: [
      { type: 'inside', filterMode: 'none' },
      {
        type: 'slider', height: 16, bottom: 12, borderColor: 'transparent',
        backgroundColor: '#f1f5f9', fillerColor: 'rgba(47,111,237,.14)',
        handleStyle: { color: '#2f6fed', borderColor: '#2f6fed' },
        dataBackground: { lineStyle: { color: '#cbd5e1' }, areaStyle: { color: '#e2e8f0' } },
        selectedDataBackground: { lineStyle: { color: '#2f6fed' }, areaStyle: { color: '#bfdbfe' } },
        textStyle: { color: MUTED, fontSize: 10 },
      },
    ],
    series,
  };
}

export function residualOption(depths: number[], actual: (number | null)[], pred: (number | null)[], target: Target): EChartsOption {
  const errs = depths.map((_, i) => {
    const a = actual[i], p = pred[i];
    return a !== null && a !== undefined && p !== null && p !== undefined ? +(p - a).toFixed(3) : null;
  });
  const badThreshold = target === 'M' ? 0.5 : 3;
  return {
    animationDuration: 350,
    textStyle: { fontFamily: FONT },
    grid: { left: 58, right: 22, top: 16, bottom: 30 },
    tooltip: {
      trigger: 'axis',
      backgroundColor: 'rgba(11,22,38,.94)', borderWidth: 0,
      textStyle: { color: '#e2e8f0', fontSize: 12, fontFamily: FONT },
      formatter: (params: any) => {
        const p = Array.isArray(params) ? params[0] : params;
        const v = p.value;
        if (v === null || v === undefined) return '';
        return `<b>${fmt(depths[p.dataIndex], 0)} м</b><br/>Ошибка прогноза: ${v >= 0 ? '+' : '−'}${fmt(Math.abs(v), 2)} ${TARGET_META[target].unit}`;
      },
    },
    xAxis: {
      type: 'category', data: depths.map(d => String(Math.round(d))), boundaryGap: true,
      axisLine: { lineStyle: { color: '#cbd5e1' } }, axisTick: { show: false },
      axisLabel: { color: MUTED, fontSize: 10, interval: Math.max(0, Math.floor(depths.length / 10) - 1) },
    },
    yAxis: {
      type: 'value',
      axisLabel: { color: MUTED, fontSize: 10 },
      splitLine: { lineStyle: { color: GRID } },
      name: `Δ, ${TARGET_META[target].unit}`,
      nameTextStyle: { color: MUTED, fontSize: 10 },
    },
    series: [{
      type: 'bar',
      data: errs.map(v => ({
        value: v,
        itemStyle: {
          color: v === null ? 'transparent' : Math.abs(v) > badThreshold ? '#dc2626' : v >= 0 ? '#f59e0b' : '#3b82f6',
          borderRadius: v !== null && v >= 0 ? [3, 3, 0, 0] : [0, 0, 3, 3],
        },
      })),
      barMaxWidth: 7,
      markLine: {
        silent: true, symbol: 'none',
        lineStyle: { color: '#ef4444', type: 'dashed', width: 1 },
        label: { formatter: `порог ${String(badThreshold).replace('.', ',')}`, color: '#ef4444', fontSize: 10, position: 'insideEndTop' },
        data: [{ yAxis: badThreshold }, { yAxis: -badThreshold }],
      },
    }],
  };
}

export function researchBarOption(metrics: ResearchMetric[], target: Target): EChartsOption {
  const rows = metrics
    .filter(m => m.target === target)
    .slice()
    .sort((a, b) => b.mae - a.mae); // horizontal bars: smallest at top
  const best = Math.min(...rows.map(r => r.mae));
  const color = TARGET_META[target].color;
  return {
    animationDuration: 450,
    textStyle: { fontFamily: FONT },
    grid: { left: 128, right: 56, top: 8, bottom: 24 },
    tooltip: {
      trigger: 'axis', axisPointer: { type: 'shadow' },
      backgroundColor: 'rgba(11,22,38,.94)', borderWidth: 0,
      textStyle: { color: '#e2e8f0', fontSize: 12, fontFamily: FONT },
      formatter: (params: any) => {
        const p = Array.isArray(params) ? params[0] : params;
        const r = rows[p.dataIndex];
        return `<b>${cleanModelName(r.model)}</b><br/>MAE: ${fmt(r.mae, 3)} ${TARGET_META[target].unit}<br/>RMSE: ${fmt(r.rmse, 3)}<br/>R²: ${fmt(r.r2, 3)}`;
      },
    },
    xAxis: {
      type: 'value',
      axisLabel: { color: MUTED, fontSize: 10, formatter: (v: number) => fmt(v, 1) },
      splitLine: { lineStyle: { color: GRID } },
    },
    yAxis: {
      type: 'category',
      data: rows.map(r => cleanModelName(r.model)),
      axisLine: { show: false }, axisTick: { show: false },
      axisLabel: {
        color: (value: any) => {
          const i = rows.findIndex(r => cleanModelName(r.model) === value);
          return rows[i] && Math.abs(rows[i].mae - best) < 1e-9 ? color : '#475569';
        },
        fontSize: 11,
      },
    },
    series: [{
      type: 'bar',
      data: rows.map(r => ({
        value: +r.mae.toFixed(3),
        itemStyle: { color: Math.abs(r.mae - best) < 1e-9 ? color : '#cbd5e1', borderRadius: [0, 5, 5, 0] },
      })),
      barWidth: 14,
      label: {
        show: true, position: 'right', color: '#475569', fontSize: 11,
        formatter: (p: any) => fmt(p.value, 3),
      },
    }],
  };
}

export function rocksDonutOption(rocks: Record<string, number>): EChartsOption {
  const data = Object.entries(rocks).map(([name, value]) => ({ name, value }));
  const palette = ['#2f6fed', '#06b6d4', '#f59e0b', '#8b5cf6'];
  return {
    animationDuration: 450,
    textStyle: { fontFamily: FONT },
    tooltip: {
      trigger: 'item', backgroundColor: 'rgba(11,22,38,.94)', borderWidth: 0,
      textStyle: { color: '#e2e8f0', fontSize: 12, fontFamily: FONT },
      formatter: (p: any) => `<b>${p.name}</b><br/>${p.value} м · ${p.percent}%`,
    },
    legend: {
      bottom: 0, icon: 'circle', itemWidth: 9, itemHeight: 9, itemGap: 16,
      textStyle: { color: '#475569', fontSize: 12, fontFamily: FONT },
    },
    series: [{
      type: 'pie', radius: ['56%', '78%'], center: ['50%', '44%'], avoidLabelOverlap: true,
      itemStyle: { borderColor: '#fff', borderWidth: 3, borderRadius: 6 },
      label: { show: false }, emphasis: { scale: true, scaleSize: 4 },
      data: data.map((d, i) => ({ ...d, itemStyle: { color: palette[i % palette.length] } })),
    }],
  };
}

export function anomalyBarOption(items: { depth_m: number; torque_abs_error: number; pressure_abs_error: number }[],
                                 target: Target, threshold: number): EChartsOption {
  const sorted = items.slice().sort((a, b) => a.depth_m - b.depth_m);
  const color = TARGET_META[target].color;
  return {
    animationDuration: 350,
    textStyle: { fontFamily: FONT },
    grid: { left: 52, right: 18, top: 18, bottom: 34 },
    tooltip: {
      trigger: 'axis', backgroundColor: 'rgba(11,22,38,.94)', borderWidth: 0,
      textStyle: { color: '#e2e8f0', fontSize: 12, fontFamily: FONT },
      formatter: (params: any) => {
        const p = Array.isArray(params) ? params[0] : params;
        return `<b>${fmt(p.name, 0)} м</b><br/>|Ошибка|: ${fmt(p.value, 2)} ${TARGET_META[target].unit}`;
      },
    },
    xAxis: {
      type: 'category', data: sorted.map(d => String(Math.round(d.depth_m))),
      axisLine: { lineStyle: { color: '#cbd5e1' } }, axisTick: { show: false },
      axisLabel: { color: MUTED, fontSize: 10, interval: Math.max(0, Math.floor(sorted.length / 10) - 1) },
      name: 'Глубина, м', nameLocation: 'middle', nameGap: 24, nameTextStyle: { color: MUTED, fontSize: 10 },
    },
    yAxis: {
      type: 'value', axisLabel: { color: MUTED, fontSize: 10 }, splitLine: { lineStyle: { color: GRID } },
    },
    series: [{
      type: 'bar', barMaxWidth: 18,
      data: sorted.map(d => ({
        value: +(target === 'M' ? d.torque_abs_error : d.pressure_abs_error).toFixed(3),
        itemStyle: {
          color: (target === 'M' ? d.torque_abs_error : d.pressure_abs_error) > threshold ? '#ef4444' : color,
          borderRadius: [4, 4, 0, 0], opacity: 0.88,
        },
      })),
      markLine: {
        silent: true, symbol: 'none',
        lineStyle: { color: '#ef4444', type: 'dashed', width: 1.2 },
        label: { formatter: `порог ${String(threshold).replace('.', ',')}`, color: '#ef4444', fontSize: 10, position: 'insideEndTop' },
        data: [{ yAxis: threshold }],
      },
    }],
  };
}
