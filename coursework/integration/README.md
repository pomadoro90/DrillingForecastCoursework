# Интеграционный контур: запуск, API и проверка

Контур реализует интегрированную компьютерную модель прогнозирования режимных параметров бурения:
`телеметрия (MQTT) → worker → PostgreSQL → RabbitMQ → predictor-consumer → predictor (CNN-ансамбли) → predictions → панель/API`.
Дополнительно доступен синхронный REST-сценарий: `POST /predict`, `POST /predict/range`.

## Состав сервисов

| Сервис | Образ / сборка | Назначение | Порты |
|---|---|---|---|
| `postgres` | `postgres:16-alpine` | Каноническая БД (7 таблиц), инициализация `db/schema.sql` | 5432 |
| `mosquitto` | `eclipse-mosquitto:2` | MQTT-брокер (публикация-подписка), тема `drilling/<well_id>/telemetry` | 1883 |
| `rabbitmq` | `rabbitmq:3.13-management-alpine` | Очереди `predict.requests`, `predict.results` | 5672, 15672 |
| `etl` | `services/etl/Dockerfile` | Одноразовая загрузка Excel (2 листа) и метрик в БД | — |
| `predictor` | `services/predictor/Dockerfile` | FastAPI: `/health`, `/models`, `/predict`, `/predict/range`, Swagger | 8000 |
| `predictor-consumer` | тот же образ | Чтение `predict.requests`, расчёт, запись `predictions`, событие в `predict.results` | — |
| `worker` | `services/worker/Dockerfile` | Приём MQTT, Pydantic-валидация, UPSERT в `measurements`, публикация задания | — |
| `simulator` | `services/simulator/Dockerfile` | Профиль `demo`: воспроизведение 5190–5411 м из canonical CSV | — |
| `dashboard` | `services/dashboard/Dockerfile` (React/Vite → nginx) | Веб-панель DrillingForecast: обзор и KPI, интерактивные графики «факт vs прогноз» (ECharts), качество моделей, аномалии, данные ГТИ, раздел о системе; nginx проксирует `/api`, `/predict`, `/docs` на `predictor` | 8501 |

## Запуск

```bash
cp .env.example .env        # можно оставить значения по умолчанию
docker compose up -d --build
docker compose ps
docker compose logs -f predictor worker predictor-consumer
```

Ожидаемый порядок: `postgres` (healthy) → `etl` завершается с кодом 0 → `predictor`, `predictor-consumer`, `worker` запускаются; `dashboard` доступна на <http://localhost:8501>.

Демонстрация потокового сценария (после того как worker подписался на MQTT):

```bash
docker compose run --rm simulator
# или: docker compose --profile demo up simulator
```

Эмулятор публикует 222 пометровых сообщения (5190–5411 м) с задержкой 50 мс; worker сохраняет их и ставит задания; consumer рассчитывает P и M и записывает 444 прогноза; панель показывает график и MAE/R². По завершении можно проверить:

```bash
curl -s http://localhost:8000/health
curl -s -X POST http://localhost:8000/predict/range \
  -H "Content-Type: application/json" \
  -d '{"well_id":"78929GB","from_depth_m":5190,"to_depth_m":5411,"persist":true}'
```

> Если порты 5432/1883/5672/8000/8501/15672 заняты, измените их в `docker-compose.yml` или остановите локальные службы.

## REST API

### `GET /health`
```json
{"status":"ok","database":"up","models_loaded":2,"default_model_ids":["with_lags_CNN-P","with_lags_CNN-M"],"well_id":"78929GB","measurements_in_db":1974}
```

### `GET /models`
Список загруженных моделей с числом сетей в ансамбле, числом признаков, размером окна, числом параметров и исследовательскими метриками из `model_metrics` (source=`final_test.csv`).

### `POST /predict`
Запрос прогноза на одной глубине (глубина должна существовать в `measurements`):

```bash
curl -s -X POST http://localhost:8000/predict -H "Content-Type: application/json" \
  -d '{"well_id":"78929GB","depth_m":5266}'
```
```json
{
  "well_id": "78929GB", "depth_m": 5266.0, "horizon_m": 1, "request_id": "...",
  "predictions": [
    {"model_id": "with_lags_CNN-P", "display_name": "CNN-P", "target": "P", "value": 267.34, "unit": "atm", "latency_ms": 13.2},
    {"model_id": "with_lags_CNN-M", "display_name": "CNN-M", "target": "M", "value": 20.83, "unit": "kN*m", "latency_ms": 9.7}
  ],
  "total_latency_ms": 22.9
}
```

Коды ошибок: `404` — неизвестная скважина/глубина; `400` — неизвестный `model_id`; `422` — недостаточно истории для окна (например, глубина 3438 м в начале блока).

### `POST /predict/range`
Пакетный расчёт по интервалу глубин с расчётом MAE/RMSE/R² по фактическим значениям:

```bash
curl -s -X POST http://localhost:8000/predict/range -H "Content-Type: application/json" \
  -d '{"well_id":"78929GB","from_depth_m":5190,"to_depth_m":5411,"persist":true}'
```
Возвращает `depths_predicted`, `predictions_written`, `duration_ms`, `metrics` (по модели и цели). Повторный вызов идемпотентен (UPSERT по `(well_id, depth_m, model_id, target)`).

### Аналитические эндпоинты панели (`/api/*`)

Веб-панель DrillingForecast (React + TypeScript + ECharts, собирается Vite и раздаётся nginx) обращается к BFF-эндпоинтам сервиса `predictor`:

| Метод | Путь | Назначение |
|---|---|---|
| GET | `/api/wells` | Список скважин, число измерений/прогнозов, доступные модели |
| GET | `/api/overview?well_id=&from_depth=&to_depth=` | KPI, живые метрики по сохранённым прогнозам, исследовательские метрики, модели, топ аномалий |
| GET | `/api/series?well_id=&target=M&from_depth=&to_depth=` | Ряды «факт vs прогноз» и породы по глубине для графиков |
| GET | `/api/model-metrics?source=final_test.csv` | Метрики исследовательских экспериментов (MAE, RMSE, R²) |
| GET | `/api/anomalies?well_id=&model_id=&torque_threshold=0.5&pressure_threshold=3` | Отклонения виртуального датчика, статусы и сводка |
| GET | `/api/measurements?well_id=&rock=&flag=&search=&page=&page_size=&sort=&order=` | Канонические измерения ГТИ: фильтры, сортировка, пагинация |

Страницы панели: **Обзор** (`/`), **Прогноз и факт** (`/forecast`), **Качество моделей** (`/quality`), **Аномалии** (`/anomalies`), **Данные ГТИ** (`/data`), **О системе** (`/about`). Nginx проксирует `/api/`, `/predict`, `/models`, `/health`, `/docs`, `/openapi.json` на `predictor:8000` и отдаёт SPA по всем остальным маршрутам.

Разработка фронтенда без пересборки контейнера:

```bash
cd services/dashboard/frontend
npm install
npm run dev        # http://localhost:5173, проксирует API на http://localhost:8000
```

## Формат сообщений

**MQTT** (топик `drilling/78929GB/telemetry`, QoS 1, JSON):

```json
{
  "well_id": "78929GB", "depth_m": 5266,
  "pressure_atm": 267.678, "torque_knm": 19.2879,
  "rop_mh": 7.26199, "dmk_min_m": 8.2622,
  "mud_density_in_g_cm3": 1.37, "mud_density_out_g_cm3": 1.37,
  "temp_in_c": 36.37, "temp_out_c": 43.68,
  "methane_pct": 0.0233, "ethane_pct": 0.008, "propane_pct": 0.001,
  "butane_pct": 0.001, "pentane_pct": 0.0004,
  "sum_hc_pct": 0.0337, "gas_total_pct": 0.04044,
  "argillite_pct": null, "siltstone_pct": 40.0, "sandstone_pct": 60.0,
  "dominant_rock": "Песчаник", "source": "simulator"
}
```

Валидация (`worker.py`, Pydantic): `depth_m` — целое число метров; `pressure_atm` > 0; `torque_knm` ≥ 0; плотность 0,5–3,0; доли и газы 0–100; `dominant_rock` из справочника (иначе «Не определена»). Сообщение с ошибкой отклоняется и не ставит задание.

**RabbitMQ**:
- `predict.requests` — `{"well_id": "78929GB", "depth_m": 5266, "request_id": "…", "requested_at": "…"}`;
- `predict.results` — `{"status": "ok|skipped", "well_id", "depth_m", "predictions": [...], "total_latency_ms", "processed_at"}`.

## Каноническая схема

`db/schema.sql` генерируется командой `python scripts/dump_schema.py` из `common/models.py`:
`wells`, `lithology_intervals`, `measurements`, `model_registry`, `predictions`, `model_metrics`, `etl_runs`.
Локально те же таблицы создаются в SQLite (используется в pytest и бенчмарке).

## Модели

`predictor` при старте сканирует `MODELS_DIR` (`/models` в контейнере, `../models` локально) и загружает все `*.pt`:
- `with_lags_CNN-P.pt` — ансамбль 10 сетей (P), 15 признаков, окно 6 м;
- `with_lags_CNN-M.pt` — ансамбль 10 сетей (M), 18 признаков, окно 6 м.

Чекпоинт содержит `state_dicts` (или `state_dict`), `features`, `x_mean`, `x_std`, `y_mean`, `y_std`, `targets`, `window`. Конструктор признаков (`app/features.py`) повторяет `data_prep.py`: лаги 1–3 м, rolling 3 м, заполнение `argillite` медианой train и индикатор `argillite_missing`, one-hot пород, z-нормировка; история ограничена текущим блоком глубины (3438/4900/5150). Эталонные чекпоинты лежат в `../models/reference/` и используются в тесте на точное совпадение с seed 0.

## Переменные окружения

| Переменная | По умолчанию | Назначение |
|---|---|---|
| `DATABASE_URL` | `postgresql+psycopg://drilling:drilling@postgres:5432/drilling` | Подключение к БД (поддерживается SQLite для тестов) |
| `MODELS_DIR` | `/models` | Каталог `.pt`-артефактов |
| `DEFAULT_MODEL_IDS` | `with_lags_CNN-P,with_lags_CNN-M` | Модели, используемые по умолчанию |
| `WELL_ID` | `78929GB` | Скважина по умолчанию |
| `MQTT_HOST`, `MQTT_PORT`, `MQTT_TOPIC_PREFIX` | `mosquitto`, `1883`, `drilling` | MQTT |
| `RABBITMQ_URL`, `PREDICT_REQUEST_QUEUE`, `PREDICT_RESULT_QUEUE` | `amqp://drilling:drilling@rabbitmq:5672/%2F`, `predict.requests`, `predict.results` | RabbitMQ |
| `SIM_DELAY_S`, `SIM_WARMUP_S` | `0.05`, `3.0` | Задержка и прогрев эмулятора |

## Тесты и бенчмарк (без Docker)

```bash
cd coursework/integration
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r tests/requirements-dev.txt
pip install --index-url https://download.pytorch.org/whl/cpu torch
pytest tests -q
```

Покрытие: ETL (состав строк, пропуски, примечания, идемпотентность), конструктор признаков (блочные границы, точное воспроизведение seed 0 и tuned-ансамблей), REST API (health/models/predict/range/ошибки/идемпотентность), worker (валидация, запись, публикация), consumer (сохранение прогнозов). Результаты замеров — `../data/metrics/integration_benchmark.json`.

## Безопасность (что сделать для промышленного контура)

- MQTT: TLS на 8883, отключить `allow_anonymous`, `password_file`/ACL;
- RabbitMQ: отдельный vhost, TLS, минимальные права;
- API: JWT/Keycloak, RBAC, HTTPS через reverse proxy, rate limiting;
- PostgreSQL: отдельные роли, шифрование резервных копий, аудит;
- секреты — в Docker secrets/Vault, а не в `.env`;
- наблюдаемость: Prometheus/Grafana, structured logs, alerting.

## Устранение неполадок

- **`etl` завершился ошибкой** — проверьте, что файл `../data/raw/data.xlsx` существует и смонтирован; логи `docker compose logs etl`.
- **`prediction skipped`** в consumer — глубина вне загруженного интервала или недостаточно истории (первые метры блока); это штатное поведение.
- **Панель пуста** — выполните `docker compose run --rm simulator`, затем обновите страницу.
- **Конфликт портов** — измените публикацию портов в `docker-compose.yml`.
