import { Link } from 'react-router-dom';
import {
  Activity, ArrowUpRight, Boxes, Braces, Cloud, Code2, Cpu, Database, FileSpreadsheet, GitBranch,
  Layers, Network, Radio, Server, Settings2, ShieldCheck, Workflow,
} from 'lucide-react';
import { Card, PageHeader, StatusPill } from '../components/ui';
import { useApp } from '../state';

const PIPELINE = [
  {
    icon: <FileSpreadsheet size={20} />, step: '01', title: 'Источники данных',
    text: 'Два листа Excel: оперативный анализ ГТИ (шаг 1 м, 1974 точки) и описание шлама (397 интервалов, ~5 м). Разная гранулярность, запятые в числах, текстовые описания.',
    color: 'amber',
  },
  {
    icon: <GitBranch size={20} />, step: '02', title: 'ETL-конвейер',
    text: 'Extract → Validate → Transform → Load: очистка, присоединение литологии по глубине, извлечение преобладающей породы, канонические имена с единицами, отчёт о качестве.',
    color: 'blue',
  },
  {
    icon: <Database size={20} />, step: '03', title: 'PostgreSQL · 7 таблиц',
    text: 'wells, lithology_intervals, measurements, model_registry, predictions, model_metrics, etl_runs. Идемпотентные UPSERT, JSON-метаданные, внешние ключи.',
    color: 'cyan',
  },
  {
    icon: <Radio size={20} />, step: '04', title: 'Обмен сообщениями',
    text: 'MQTT (Mosquitto) — публикация-подписка для телеметрии; RabbitMQ (AMQP 0-9-1) — очереди predict.requests и predict.results; REST/JSON — синхронные запросы.',
    color: 'violet',
  },
  {
    icon: <Cpu size={20} />, step: '05', title: 'Компьютерная модель',
    text: 'Ансамбли CNN-P и CNN-M по 10 сетей (окно 6 м, 64 фильтра, один свёрточный слой). Конструктор признаков повторяет исследовательский data_prep.py.',
    color: 'orange',
  },
  {
    icon: <Activity size={20} />, step: '06', title: 'Мониторинг и API',
    text: 'FastAPI + OpenAPI, эта React-панель, экспорт прогнозов CNN и MT-TCN в DrillingMonitorApi. 15 автотестов pytest.',
    color: 'green',
  },
];

const ENDPOINTS = [
  { method: 'GET', path: '/health', desc: 'Состояние сервиса, БД и загруженных моделей' },
  { method: 'GET', path: '/models', desc: 'Реестр моделей, ансамбли, исследовательские метрики' },
  { method: 'POST', path: '/predict', desc: 'Прогноз P и M на одной глубине (горизонт 1 м)' },
  { method: 'POST', path: '/predict/range', desc: 'Пакетный расчёт по интервалу + MAE / RMSE / R²' },
  { method: 'GET', path: '/api/overview', desc: 'KPI, живые метрики, аномалии, модели для обзора' },
  { method: 'GET', path: '/api/series', desc: 'Ряды «факт vs прогноз» по глубине для графика' },
  { method: 'GET', path: '/api/anomalies', desc: 'Отклонения виртуального датчика по порогам' },
  { method: 'GET', path: '/api/measurements', desc: 'Канонические измерения: фильтры, сортировка, страницы' },
];

const STACK = ['Python 3.12', 'FastAPI', 'PyTorch (CPU)', 'SQLAlchemy 2', 'PostgreSQL 16', 'Mosquitto / MQTT', 'RabbitMQ / AMQP', 'Docker Compose', 'React + TypeScript', 'Vite', 'ECharts', 'pytest'];

export default function AboutPage() {
  const { health } = useApp();
  return (
    <div className="page">
      <PageHeader
        eyebrow={<><span className="live-dot" /> О системе · интегрированная компьютерная модель</>}
        title="Архитектура и интерфейсы"
        subtitle="Как устроен интеграционный контур: от двух листов Excel и потока телеметрии до ансамблей CNN, REST API и этой панели мониторинга"
        actions={<><StatusPill tone="ok" dot>контур активен</StatusPill><a className="btn btn-primary" href="/docs" target="_blank" rel="noreferrer"><Braces size={15} /> Swagger API <ArrowUpRight size={14} /></a></>}
      />

      <div className="about-hero">
        <Card title="Развёрнутая архитектура" subtitle="Уровни ISA-95 / IEC 62264, компоненты и протоколы обмена" icon={<Layers size={18} />} pad={false}>
          <div className="architecture-wrap">
            <img src="/architecture.png" alt="Архитектура интегрированной компьютерной модели" />
          </div>
        </Card>
        <div className="about-side">
          <Card title="Контур в цифрах" icon={<Gauge2 />}>
            <div className="about-stats">
              <div><b>9</b><span>сервисов в Docker Compose</span></div>
              <div><b>7</b><span>таблиц канонической БД</span></div>
              <div><b>2 × 10</b><span>сетей в ансамблях CNN</span></div>
              <div><b>15</b><span>автотестов pytest</span></div>
              <div><b>1 974</b><span>точки ГТИ · 397 интервалов</span></div>
              <div><b>11,3 мс</b><span>средний инференс точки</span></div>
            </div>
          </Card>
          <Card title="Стек технологий" icon={<Code2 size={18} />}>
            <div className="chips">
              {STACK.map(s => <span className="chip" key={s}>{s}</span>)}
            </div>
          </Card>
        </div>
      </div>

      <Card title="Конвейер обработки данных" subtitle="От сырых таблиц до мониторинга — шесть шагов интеграции" icon={<Workflow size={18} />}>
        <div className="pipeline">
          {PIPELINE.map(p => (
            <div className="pipeline-step" key={p.step}>
              <div className="pipeline-top">
                <span className={`pipeline-icon ${p.color}`}>{p.icon}</span>
                <span className="pipeline-num">{p.step}</span>
              </div>
              <h4>{p.title}</h4>
              <p>{p.text}</p>
            </div>
          ))}
        </div>
      </Card>

      <div className="about-bottom">
        <Card title="Основные интерфейсы" subtitle="Все эндпоинты доступны через Swagger и проксируются панелью" icon={<Network size={18} />} pad={false}>
          <div className="table-scroll">
            <table className="data-table compact endpoints-table">
              <thead><tr><th>Метод</th><th>Путь</th><th>Назначение</th></tr></thead>
              <tbody>
                {ENDPOINTS.map(e => (
                  <tr key={e.method + e.path}>
                    <td><span className={`http-method ${e.method.toLowerCase()}`}>{e.method}</span></td>
                    <td><code>{e.path}</code></td>
                    <td>{e.desc}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>

        <div className="about-side">
          <Card title="Запуск контура" icon={<Server size={18} />}>
            <pre className="code-block">{`cd coursework/integration
docker compose up -d --build
docker compose run --rm simulator`}</pre>
            <div className="about-links">
              <a className="btn btn-ghost btn-sm" href="http://localhost:8000/docs" target="_blank" rel="noreferrer"><Braces size={14} /> Swagger API</a>
              <a className="btn btn-ghost btn-sm" href="http://localhost:15672" target="_blank" rel="noreferrer"><Boxes size={14} /> RabbitMQ UI</a>
              <Link className="btn btn-ghost btn-sm" to="/data"><Database size={14} /> Данные ГТИ</Link>
            </div>
          </Card>
          <Card title="Состояние сервиса" icon={<ShieldCheck size={18} />}>
            <div className="health-rows">
              <div><span>Статус API</span><StatusPill tone={health?.status === 'ok' ? 'ok' : 'danger'} dot>{health?.status === 'ok' ? 'ok' : 'недоступен'}</StatusPill></div>
              <div><span>База данных</span><StatusPill tone={health?.database === 'up' ? 'ok' : 'danger'}>{health?.database === 'up' ? 'PostgreSQL · up' : 'down'}</StatusPill></div>
              <div><span>Модели</span><b>{health?.models_loaded ?? '—'} ансамбля</b></div>
              <div><span>Скважина по умолчанию</span><code>{health?.well_id ?? '78929GB'}</code></div>
              <div><span>Измерений в БД</span><b>{health?.measurements_in_db ?? '—'}</b></div>
            </div>
          </Card>
        </div>
      </div>

      <div className="about-footer-note">
        <Cpu size={15} /> Модели: {health?.default_model_ids.map(id => <code key={id}>{id}</code>)} · артефакты .pt загружаются из каталога <code>/models</code> · REST API на FastAPI, документация OpenAPI доступна по адресу <a href="/docs" target="_blank" rel="noreferrer">/docs</a>.
      </div>
    </div>
  );
}

function Gauge2() {
  return <Settings2 size={18} />;
}
