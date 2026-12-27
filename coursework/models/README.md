# Модели и артефакты

## Развёрнутые ансамбли (в корне `coursework/models/`)

| Файл | Модель | Цель | Ансамбль | Признаков | Окно | Параметров в сети | Размер | SHA-256 (начало) |
|---|---|---|---:|---:|---:|---:|---:|---|
| `with_lags_CNN-P.pt` | CNN-P | P, атм | 10 seeds | 15 | 6 м | 5121 | 237,6 КБ | `1B5535615A47C2F5` |
| `with_lags_CNN-M.pt` | CNN-M | M, кН·м | 10 seeds | 18 | 6 м | 6081 | 275,3 КБ | `68160008FCCE25B8` |

Обе модели — победители автоматического перебора в сценарии `with_lags` (выбор по val, проверка на test):

- **CNN-P** — конфигурация задачи `155b4f37ab68411e`: `window=6`, `hidden=64`, `layers=1`, `kernel=5`, `dropout=0.1`, `lr=0.003`, `weight_decay=1e-4`, `loss=mse`, `noise=0.1`, `roll=3`, `n_lags=3`, `drop=["depth","rho_in","t_out"]`;
- **CNN-M** — конфигурация задачи `6fc8b7a8f62d07d6`: те же параметры, но `drop=[]` (все 18 признаков, включая глубину, плотность и температуру).

Ансамбли переобучены в текущем окружении (Python 3.12, PyTorch CPU) для seed 100–109 по той же процедуре `train_cnn`, что и в исследовательском архиве, и упакованы скриптом `integration/scripts/build_ensemble_checkpoint.py` в формат:

```python
{"state_dicts": [...10 state_dict...], "features": [...], "x_mean": ..., "x_std": ...,
 "y_mean": ..., "y_std": ..., "targets": ["P"|"M"], "window": 6, "ensemble_sources": [...]}
```

### Метрики на контрольном интервале 5190–5411 м (222 точки)

| Цель | MAE | RMSE | R² | Метрики статьи (final_test.csv) |
|---|---:|---:|---:|---|
| P (CNN-P) | 1,326 атм | 1,766 | 0,739 | MAE 1,324; RMSE 1,766; R² 0,739 |
| M (CNN-M) | 0,224 кН·м | 0,302 | 0,613 | MAE 0,224; RMSE 0,304; R² 0,608 |

Небольшое расхождение в третьем знаке для M (0,613 против 0,608) объясняется переобучением в другой версии PyTorch и недетерминированностью CPU-операций. Для P MAE/RMSE/\(R^2\) совпадают с точностью до 0,002.

## Эталонные чекпоинты (`reference/`)

Скопированы из исследовательского архива (`experiments/reference/models/`) без изменений:

- `with_lags_CNN-P.pt`, `with_lags_CNN-M.pt`, `with_lags_MT-CNN.pt`;
- `no_lags_CNN-P.pt`, `no_lags_CNN-M.pt`, `no_lags_MT-CNN.pt`.

Это модели с параметрами по умолчанию (окно 16 м, `hidden=32`, `layers=2`, `kernel=3`). Они используются в тесте `test_features.py::test_reference_seed0_metrics_reproduced`, который проверяет точное воспроизведение метрик seed 0 из `experiments/reference/metrics_all_runs.csv` (расхождение < 0,002). Для развёртывания в сервисе эталонные модели не используются, поскольку их качество ниже tuned-ансамблей (например, для M эталонная CNN-M на test имеет отрицательный \(R^2\)).

## Как воспроизведён инференс

`integration/services/predictor/app/features.py` и `model.py` повторяют `data_prep.py` и `models.py`:

- история ограничивается текущим блоком глубины: `train` 3438–4900, `val` 4900–5150, `test` ≥ 5150;
- лаги целевых параметров: `Y.shift(1..3)`; скользящие статистики целей: `Y.shift(1).rolling(w).mean()/std()`;
- `argillite` заполняется медианой train, Добавляется `argillite_missing`; породы — one-hot по категориям train; доминирующая порода при пропуске заполняется первой категорией;
- z-нормировка — сохранёнными `x_mean/x_std`; обратное преобразование цели — `y_mean/y_std`;
- окно длины `window` подаётся в сеть; для ансамбля выходы усредняются.

## Проверка

```bash
cd coursework/integration
pytest tests/test_features.py -q
# test_reference_seed0_metrics_reproduced — эталонные чекпоинты == seed 0
# test_tuned_ensembles_reproduce_champion_quality — tuned ансамбли == качество статьи
```
