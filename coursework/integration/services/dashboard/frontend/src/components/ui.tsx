import { useEffect, useState, type ReactNode } from 'react';
import { AlertTriangle, ArrowDownRight, ArrowUpRight, CalendarRange, CheckCircle2, Info, RefreshCw } from 'lucide-react';
import { useApp } from '../state';
import type { Target } from '../types';
import { PRESETS, TARGET_META } from '../utils';

export function StatusPill({ tone = 'neutral', children, dot = false }: {
  tone?: 'ok' | 'warn' | 'danger' | 'info' | 'neutral' | 'orange';
  children: ReactNode; dot?: boolean;
}) {
  return (
    <span className={`pill pill-${tone}`}>
      {dot && <span className="pill-dot" />}
      {children}
    </span>
  );
}

export function PageHeader({ eyebrow, title, subtitle, actions }: {
  eyebrow?: ReactNode; title: string; subtitle?: ReactNode; actions?: ReactNode;
}) {
  return (
    <div className="page-header">
      <div>
        {eyebrow && <div className="eyebrow">{eyebrow}</div>}
        <h1>{title}</h1>
        {subtitle && <p className="page-subtitle">{subtitle}</p>}
      </div>
      {actions && <div className="page-actions">{actions}</div>}
    </div>
  );
}

export function Card({ title, subtitle, icon, actions, children, className = '', pad = true }: {
  title?: ReactNode; subtitle?: ReactNode; icon?: ReactNode; actions?: ReactNode;
  children: ReactNode; className?: string; pad?: boolean;
}) {
  return (
    <section className={`card ${className}`}>
      {(title || actions) && (
        <header className="card-head">
          <div className="card-head-left">
            {icon && <span className="card-icon">{icon}</span>}
            <div>
              {title && <h3>{title}</h3>}
              {subtitle && <div className="card-subtitle">{subtitle}</div>}
            </div>
          </div>
          {actions && <div className="card-actions">{actions}</div>}
        </header>
      )}
      <div className={pad ? 'card-body' : ''}>{children}</div>
    </section>
  );
}

export function Spinner({ label = 'Загрузка данных…' }: { label?: string }) {
  return (
    <div className="state-box">
      <span className="spinner" />
      <span>{label}</span>
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="error-box">
      <AlertTriangle size={18} />
      <div className="error-text">
        <b>Не удалось получить данные</b>
        <span>{message}</span>
      </div>
      {onRetry && (
        <button className="btn btn-ghost btn-sm" onClick={onRetry}>
          <RefreshCw size={14} /> Повторить
        </button>
      )}
    </div>
  );
}

export function EmptyState({ title, hint }: { title: string; hint?: string }) {
  return (
    <div className="state-box state-empty">
      <Info size={20} />
      <div>
        <b>{title}</b>
        {hint && <div className="muted">{hint}</div>}
      </div>
    </div>
  );
}

export function RangeBar({ compact = false }: { compact?: boolean }) {
  const { range, setRange, well } = useApp();
  const minD = Math.floor(well?.depth_from_m ?? 3438);
  const maxD = Math.ceil(well?.depth_to_m ?? 5411);
  const [from, setFrom] = useState(String(range.from));
  const [to, setTo] = useState(String(range.to));
  const [showCustom, setShowCustom] = useState(range.preset === 'custom');

  useEffect(() => {
    setFrom(String(range.from));
    setTo(String(range.to));
    if (range.preset !== 'custom') setShowCustom(false);
  }, [range.from, range.to, range.preset]);

  const applyCustom = () => {
    let f = Math.round(Number(from));
    let t = Math.round(Number(to));
    if (!Number.isFinite(f)) f = minD;
    if (!Number.isFinite(t)) t = maxD;
    f = Math.max(minD, Math.min(maxD, f));
    t = Math.max(minD, Math.min(maxD, t));
    if (f > t) [f, t] = [t, f];
    setRange({ from: f, to: t, preset: 'custom' });
    setShowCustom(false);
  };

  return (
    <div className={`range-bar ${compact ? 'range-compact' : ''}`}>
      <div className="range-presets">
        <span className="range-label"><CalendarRange size={14} /> Интервал глубин</span>
        {PRESETS.filter(p => p.id !== 'custom').map(p => (
          <button
            key={p.id}
            className={`seg-btn ${range.preset === p.id ? 'active' : ''}`}
            onClick={() => setRange({ from: p.from!, to: p.to!, preset: p.id })}
            title={`${p.label}, ${p.short} м`}
          >
            {p.label} <span className="seg-sub">{p.short}</span>
          </button>
        ))}
        <button
          className={`seg-btn ${showCustom || range.preset === 'custom' ? 'active' : ''}`}
          onClick={() => setShowCustom(v => !v)}
        >
          Свой
        </button>
      </div>
      {showCustom && (
        <div className="range-custom">
          <span className="muted">от</span>
          <input className="input input-sm" type="number" value={from} min={minD} max={maxD}
                 onChange={e => setFrom(e.target.value)} onKeyDown={e => e.key === 'Enter' && applyCustom()} />
          <span className="muted">до</span>
          <input className="input input-sm" type="number" value={to} min={minD} max={maxD}
                 onChange={e => setTo(e.target.value)} onKeyDown={e => e.key === 'Enter' && applyCustom()} />
          <span className="muted">м</span>
          <button className="btn btn-primary btn-sm" onClick={applyCustom}>Применить</button>
        </div>
      )}
      <div className="range-current">
        <span className="range-badge">{Math.round(range.from)}–{Math.round(range.to)} м</span>
        {range.from < 5190 && range.from < range.to && (
          <span className="range-hint" title="Прогнозы в БД рассчитаны для интервала 5190–5411 м">
            прогноз доступен с 5190 м
          </span>
        )}
      </div>
    </div>
  );
}

export function TargetTabs({ value, onChange }: { value: Target; onChange: (t: Target) => void }) {
  return (
    <div className="target-tabs">
      {(['M', 'P'] as Target[]).map(t => (
        <button key={t} className={`target-tab ${value === t ? 'active' : ''}`} onClick={() => onChange(t)}>
          <span className="target-dot" style={{ background: TARGET_META[t].color }} />
          <span>
            <b>{t === 'M' ? 'Момент M' : 'Давление P'}</b>
            <small>{TARGET_META[t].unit}</small>
          </span>
        </button>
      ))}
    </div>
  );
}

export function MetricDelta({ value, suffix = '', invert = false, digits = 1 }: {
  value: number | null; suffix?: string; invert?: boolean; digits?: number;
}) {
  if (value === null || !Number.isFinite(value)) return null;
  const good = invert ? value > 0 : value >= 0;
  const Icon = value >= 0 ? ArrowUpRight : ArrowDownRight;
  return (
    <span className={`delta ${good ? 'delta-good' : 'delta-bad'}`}>
      <Icon size={13} />
      {Math.abs(value).toFixed(digits)}{suffix}
    </span>
  );
}

export function RefreshButton({ onClick, loading }: { onClick: () => void; loading?: boolean }) {
  return (
    <button className="btn btn-ghost" onClick={onClick} disabled={loading}>
      <RefreshCw size={15} className={loading ? 'spin' : ''} /> Обновить
    </button>
  );
}

export function OkLine({ children }: { children: ReactNode }) {
  return <div className="ok-line"><CheckCircle2 size={15} /> {children}</div>;
}
