# Курсовая работа: «Разработка интегрированной компьютерной модели прогнозирования режимных параметров бурения»

Дисциплина: **Проектирование автоматизированных систем управления. Интегрированные системы** (РГУ нефти и газа имени И.М. Губкина, кафедра АСУ, 2026).

## Что это

Исследовательская часть (данные ГТИ и шлама, сравнение моделей, перебор 611 конфигураций и статистическая проверка) уже была выполнена ранее. В этой курсовой работе она доведена до **интегрированной системы**:

- разнородные данные (`data.xlsx`: Табл.1 ГТИ с шагом 1 м и Табл.2 описание шлама с шагом ~5 м) сводятся ETL-конвейером в каноническую схему PostgreSQL;
- компьютерная модель (ансамбли CNN-P и CNN-M по 10 сетей, а также эталонные MT-CNN/TCN) оформлена как сервис `predictor` (FastAPI + RabbitMQ consumer);
- обмен данными построен по гибридной схеме: **MQTT** (публикация-подписка) для потока телеметрии, **RabbitMQ/AMQP** для очередей заданий и событий, **REST/JSON** для синхронных запросов;
- развёрнут полный контур в **Docker Compose** (PostgreSQL, Mosquitto, RabbitMQ, ETL, predictor, consumer, worker, dashboard, simulator);
- подготовлен обновлённый файл прогнозов для интеграции лучших моделей (**CNN** и **MT-TCN**) в приложение `DrillingMonitorApi` — [`monitor_integration/forecasts.csv`](../monitor_integration/forecasts.csv) (+864 строки, всего 3888 строк по 9 моделям); интеграция проверена локально на копии приложения, сам репозиторий `DrillingMonitorApi` не изменялся;
- подготовлены отчёт, задание, 9 рисунков и 15 автотестов.

## Структура

```
coursework/
├── README.md                      # этот файл
├── docs/
│   ├── Курсовая_работа.docx       # пояснительная записка (39 с., 9 встроенных рисунков, 6 таблиц)
│   ├── Курсовая_работа.pdf        # версия для просмотра
│   ├── Задание_на_КР.docx         # задание по шаблону кафедры
│   ├── report.md                  # исходный текст отчёта
│   ├── report.html                # HTML-версия для конвертации
│   └── figures/                   # рисунки 1–9 и скриншоты веб-панели
├── presentation/
│   ├── Презентация_к_защите.pptx  # презентация к семинару (15 слайдов, 16:9, заметки)
│   ├── Презентация_к_защите.pdf   # PDF-версия
│   ├── Речь_к_выступлению.md      # речь, тайминг, ответы на вопросы
│   ├── build_presentation.py      # сборка PPTX (python-pptx)
│   ├── build_assets.py            # графики для слайдов
│   ├── assets/                    # диаграммы и скриншоты панели
│   └── demo/
│       ├── DrillingForecast_demo.mp4  # демо-видео функционала (2:15, 1080p, озвучка)
│       ├── demo_poster.jpg            # постер видео
│       ├── demo_scenes.py             # сценарий и озвучка сцен
│       ├── record_demo.js             # запись экрана через CDP
│       ├── assemble_demo.py           # сборка MP4 (H.264 + AAC)
│       └── intro.html, final.html     # заставка и финальный слайд
├── diagrams/                      # исходники Mermaid (*.mmd)
├── data/
│   ├── raw/data.xlsx              # исходные данные (скважина 78929ГБ, 3438–5411 м)
│   ├── canonical/                 # результат ETL: measurements.csv, lithology_intervals.csv,
│   │                              # data_quality_report.json, etl_report.md
│   └── metrics/                   # final_test.csv, reference_metrics_summary.csv,
│                                  # comparisons_test.csv, champion_forecasts_summary.json,
│                                  # integration_benchmark.json
├── models/
│   ├── with_lags_CNN-P.pt         # развёрнутый ансамбль CNN-P (10 seeds, P)
│   ├── with_lags_CNN-M.pt         # развёрнутый ансамбль CNN-M (10 seeds, M)
│   ├── reference/                 # эталонные чекпоинты исследовательского прогона (6 шт.)
│   └── README.md                  # происхождение и метрики артефактов
└── integration/
    ├── docker-compose.yml         # 9 сервисов, 3 брокера/БД, тома, health-check
    ├── .env.example
    ├── db/schema.sql              # DDL PostgreSQL (генерируется из SQLAlchemy)
    ├── common/                    # схема БД, настройки, upsert
    ├── services/
    │   ├── etl/                   # Excel (2 листа) → каноническая БД
    │   ├── predictor/             # FastAPI, конструктор признаков, ансамбли, consumer
    │   ├── worker/                # MQTT → валидация → БД → RabbitMQ
    │   ├── simulator/             # эмулятор телеметрии по canonical CSV
    │   └── dashboard/             # Веб-панель DrillingForecast (React + ECharts)
    ├── scripts/                   # dump_schema, export_champion_forecasts, benchmark_local,
    │                              # build_ensemble_checkpoint
    ├── tests/                     # 15 pytest-тестов
    └── README.md                  # инструкция по запуску и API
```

## Ключевые результаты

| Показатель | Значение |
|---|---|
| Данные | скв. 78929ГБ (Приобское, куст 618), 3438–5411 м, шаг 1 м, **1974 точки**, **397 интервалов** шлама |
| Целевые параметры | давление нагнетания **P** (атм) и момент на роторе **M** (кН·м) |
| Ансамбль CNN-P (развёрнут) | MAE **1,326 атм**, RMSE 1,766, R² **0,739** (222 точки test) |
| Ансамбль CNN-M (развёрнут) | MAE **0,224 кН·м**, RMSE 0,302, R² **0,613** (222 точки test) |
| Лучшее по статье для M | CNN: MAE 0,224, R² 0,61; Ridge: 0,290, R² 0,37 (выигрыш 23 %, p < 0,001) |
| Для P | выигрыш нейросетей над Ridge незначим (1,32–1,47 против 1,37 атм) — нет данных о насосах |
| Задержка прогноза точки | 11,3 мс в среднем, 14,3 мс p95 (2 ансамбля × 10 сетей, CPU) |
| Пакетный прогноз | 222 глубины / 444 прогноза за 2,53 с |
| ETL | 12,3 с (1974 + 397 + 82 записей) |
| `DrillingMonitorApi` | 3888 строк прогнозов = 9 моделей × 432 точки (val+test), включая CNN и MT-TCN |

## Быстрый старт (Docker)

```bash
cd coursework/integration
cp .env.example .env              # при необходимости поправьте порты/пароли
docker compose up -d --build      # postgres, mosquitto, rabbitmq, etl, predictor, consumer, worker, dashboard
docker compose run --rm simulator # демонстрация потока: 5190–5411 м по MQTT → RabbitMQ → прогнозы
```

- Панель мониторинга: <http://localhost:8501>
- Swagger API: <http://localhost:8000/docs>
- RabbitMQ Management: <http://localhost:15672> (drilling / drilling)
- Проверка: `curl http://localhost:8000/health`

> Сквозной сценарий проверен в Docker Compose: `etl` загрузил 1974 точки / 397 интервалов / 82 метрики, `simulator` опубликовал 222 сообщения, `worker` принял все 222, `predictor-consumer` сохранил 444 прогноза и опубликовал 222 события, панель и API ответили. Подробности — в разделе 3.3.2 отчёта.

## Локальная проверка (без Docker)

```bash
cd coursework/integration
pip install -r tests/requirements-dev.txt
pip install --index-url https://download.pytorch.org/whl/cpu torch
pytest tests -q                    # 15 тестов: ETL, признаки, инференс, REST API, worker, consumer, BFF /api/*
python scripts/benchmark_local.py  # замеры задержек и пропускной способности
```

## Документы

- **Отчёт**: [`docs/Курсовая_работа.docx`](docs/Курсовая_работа.docx) / [`docs/Курсовая_работа.pdf`](docs/Курсовая_работа.pdf) / [`docs/report.md`](docs/report.md)
- **Задание**: [`docs/Задание_на_КР.docx`](docs/Задание_на_КР.docx)
- **Инструкция по интеграционному контуру**: [`integration/README.md`](integration/README.md)
- **Модели и метрики**: [`models/README.md`](models/README.md)

## Что нужно заполнить перед сдачей

В титульном листе, задании и шапке отчёта стоят плейсхолдеры: `[ФИО студента]`, `[номер группы]`, `[ФИО руководителя]`, `[уч. степень, должность]`. Их нужно заменить реальными данными (в `docs/Курсовая_работа.docx` — через поиск/замену, в `docs/Задание_на_КР.docx` — в соответствующих ячейках).

## Происхождение данных

Исходные данные и результаты перебора моделей взяты из исследовательского архива автора (`data.xlsx`, `experiments/`, `final_test.csv`, эталонные чекпоинты). Развёрнутые ансамбли `with_lags_CNN-P.pt` и `with_lags_CNN-M.pt` переобучены по конфигурациям победителей (`spec_json` задач `155b4f37…` и `6fc8b7a8…`) на тех же разбиениях и упакованы из 10 seed-запусков (100–109); подробности — в `models/README.md`.
