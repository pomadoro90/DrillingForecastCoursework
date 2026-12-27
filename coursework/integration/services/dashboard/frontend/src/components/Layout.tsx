import { useState, type ReactNode } from 'react';
import { NavLink, Outlet, useLocation } from 'react-router-dom';
import {
  Activity, AlertTriangle, BookOpen, ChevronRight, Database, Gauge, LayoutDashboard,
  Menu, RefreshCw, ShieldCheck, Table2, X,
} from 'lucide-react';
import { useApp } from '../state';
import { StatusPill } from './ui';

const NAV: { to: string; label: string; hint: string; icon: ReactNode }[] = [
  { to: '/', label: 'Обзор', hint: 'Ключевые показатели', icon: <LayoutDashboard size={18} /> },
  { to: '/forecast', label: 'Прогноз и факт', hint: 'Графики и расчёт', icon: <Activity size={18} /> },
  { to: '/quality', label: 'Качество моделей', hint: 'Метрики и сравнение', icon: <Gauge size={18} /> },
  { to: '/anomalies', label: 'Аномалии', hint: 'Отклонения от прогноза', icon: <AlertTriangle size={18} /> },
  { to: '/data', label: 'Данные ГТИ', hint: 'Канонические измерения', icon: <Table2 size={18} /> },
  { to: '/about', label: 'О системе', hint: 'Архитектура и API', icon: <BookOpen size={18} /> },
];

const TITLES: Record<string, { title: string; crumb: string }> = {
  '/': { title: 'Обзор', crumb: 'Мониторинг и аналитика' },
  '/forecast': { title: 'Прогноз и факт', crumb: 'Диагностика по глубине' },
  '/quality': { title: 'Качество моделей', crumb: 'Оценка точности' },
  '/anomalies': { title: 'Аномалии', crumb: 'Виртуальный датчик' },
  '/data': { title: 'Данные ГТИ', crumb: 'Каноническая база' },
  '/about': { title: 'О системе', crumb: 'Архитектура и интерфейсы' },
};

function BrandMark() {
  return (
    <svg className="brand-mark" viewBox="0 0 48 48" aria-hidden="true">
      <defs>
        <linearGradient id="bm" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#60a5fa" />
          <stop offset="1" stopColor="#2563eb" />
        </linearGradient>
      </defs>
      <rect x="1" y="1" width="46" height="46" rx="13" fill="rgba(96,165,250,.12)" stroke="rgba(147,197,253,.3)" />
      <path d="M24 9 11 39h6l7-19 7 19h6L24 9Z" fill="url(#bm)" />
      <path d="M17 32.5h14M20.5 26h7" stroke="#e2e8f0" strokeWidth="2.2" strokeLinecap="round" />
      <circle cx="24" cy="19" r="2.7" fill="#fb923c" />
    </svg>
  );
}

export default function Layout() {
  const { well, health, refresh, refreshKey, globalError, loadingWells } = useApp();
  const [open, setOpen] = useState(false);
  const location = useLocation();
  const meta = TITLES[location.pathname] ?? TITLES['/'];
  const online = health?.status === 'ok';

  return (
    <div className="app-shell">
      <aside className={`sidebar ${open ? 'open' : ''}`}>
        <div className="sidebar-top">
          <div className="brand">
            <BrandMark />
            <div>
              <div className="brand-name">Drilling<span>Forecast</span></div>
              <div className="brand-sub">Интегрированная модель</div>
            </div>
          </div>
          <button className="icon-btn sidebar-close" onClick={() => setOpen(false)} aria-label="Закрыть меню">
            <X size={18} />
          </button>
        </div>

        <div className="sidebar-section-title">Навигация</div>
        <nav className="nav">
          {NAV.map(item => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === '/'}
              className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}
              onClick={() => setOpen(false)}
            >
              <span className="nav-icon">{item.icon}</span>
              <span className="nav-text">
                <span className="nav-label">{item.label}</span>
                <span className="nav-hint">{item.hint}</span>
              </span>
              <ChevronRight size={15} className="nav-chevron" />
            </NavLink>
          ))}
        </nav>

        <div className="sidebar-spacer" />

        {well && (
          <div className="well-card">
            <div className="well-card-head">
              <span className="well-dot" />
              <span>Активная скважина</span>
            </div>
            <div className="well-name">{well.name}</div>
            <div className="well-meta">{well.field ?? 'Приобское'} · куст {well.cluster ?? '618'}</div>
            <div className="well-stats">
              <div><b>{Math.round(well.depth_from_m)}–{Math.round(well.depth_to_m)}</b><span>глубина, м</span></div>
              <div><b>{well.measurements.toLocaleString('ru-RU')}</b><span>точек ГТИ</span></div>
            </div>
          </div>
        )}

        <div className="sidebar-status">
          <div className={`status-row ${online ? 'online' : 'offline'}`}>
            <span className="status-dot" />
            <div>
              <b>{online ? 'API онлайн' : 'API недоступен'}</b>
              <span>{online ? `${health?.models_loaded ?? 0} модели · PostgreSQL` : 'проверьте predictor'}</span>
            </div>
            <ShieldCheck size={16} />
          </div>
        </div>
      </aside>

      {open && <div className="sidebar-backdrop" onClick={() => setOpen(false)} />}

      <div className="main-wrap">
        <header className="topbar">
          <div className="topbar-left">
            <button className="icon-btn menu-btn" onClick={() => setOpen(true)} aria-label="Открыть меню">
              <Menu size={20} />
            </button>
            <div className="crumbs">
              <span className="crumb-root">DrillingForecast</span>
              <ChevronRight size={13} />
              <span>{meta.crumb}</span>
            </div>
          </div>
          <div className="topbar-right">
            {online && <StatusPill tone="ok" dot>Контур активен</StatusPill>}
            <button className="btn btn-ghost btn-sm" onClick={refresh} disabled={loadingWells} title="Обновить данные">
              <RefreshCw size={15} className={loadingWells ? 'spin' : ''} />
              <span>Обновить</span>
            </button>
            <div className="topbar-avatar" title="Инженер-технолог">ИТ</div>
          </div>
        </header>

        {globalError && (
          <div className="global-error">
            <AlertTriangle size={16} />
            <span>{globalError}. Убедитесь, что запущены сервисы <code>predictor</code> и <code>postgres</code>.</span>
          </div>
        )}

        <main className="content" key={`${location.pathname}-${refreshKey}`}>
          <Outlet />
        </main>

        <footer className="footer">
          <span>Интегрированная компьютерная модель прогнозирования режимных параметров бурения</span>
          <span className="footer-sep">·</span>
          <span>Курсовая работа · Интегрированные системы · 2026</span>
          <span className="footer-sep">·</span>
          <span>Данные: скважина 78929ГБ, Приобское месторождение</span>
        </footer>
      </div>
    </div>
  );
}
