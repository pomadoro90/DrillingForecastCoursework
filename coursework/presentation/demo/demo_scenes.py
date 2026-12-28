# -*- coding: utf-8 -*-
"""Scene script and narration for the DrillingForecast demo video.

Generates neural Russian voice-over with edge-tts (ru-RU-SvetlanaNeural) and
writes durations to timings.json. Run:
    python coursework/presentation/demo/demo_scenes.py
"""
from __future__ import annotations

import asyncio
import json
import subprocess
import wave
from pathlib import Path

import edge_tts
import imageio_ffmpeg

HERE = Path(__file__).resolve().parent
AUDIO = HERE / "audio"
AUDIO.mkdir(exist_ok=True)
VOICE = "ru-RU-SvetlanaNeural"
RATE = "+6%"
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()

SCENES = [
    {
        "id": "01_intro", "step": "DrillingForecast", "min_duration": 6.5,
        "caption": "Демонстрация функционала · интегрированная модель прогнозирования",
        "narration": "Это демонстрация интегрированной компьютерной модели прогнозирования режимных параметров бурения — проекта DrillingForecast.",
        "action_duration": 2.0,
    },
    {
        "id": "02_overview", "step": "01 · Обзор", "min_duration": 15.0,
        "caption": "KPI, интерактивный график «факт vs прогноз», ошибка по глубине",
        "narration": "Открываем обзор. Здесь ключевые метрики: средняя абсолютная ошибка и коэффициент детерминации для момента и давления, число точек и прогнозов. Ниже — интерактивный график факт-прогноз: его можно масштабировать, переключать параметр и видеть ошибку по глубине.",
        "action_duration": 13.0,
    },
    {
        "id": "03_forecast", "step": "02 · Прогноз и факт", "min_duration": 16.0,
        "caption": "График с dataZoom, таблица, экспорт CSV и расчёт прогноза на глубине",
        "narration": "Переходим к разделу «Прогноз и факт». Можно навести курсор на график, посмотреть таблицу с сортировкой, выгрузить её в CSV или рассчитать прогноз на произвольной глубине. Например, на глубине пять тысяч триста метров модель возвращает давление и момент за десятки миллисекунд и сохраняет результат в базу.",
        "action_duration": 14.0,
    },
    {
        "id": "04_quality", "step": "03 · Качество моделей", "min_duration": 13.5,
        "caption": "Рейтинг моделей по MAE и онлайн-метрики по сохранённым прогнозам",
        "narration": "В разделе «Качество моделей» — рейтинг всех исследованных моделей по средней абсолютной ошибке и переключение на давление. Для момента CNN значимо лучше Ridge, а для давления выигрыш незначим — это видно и в онлайн-метриках по сохранённым прогнозам.",
        "action_duration": 11.5,
    },
    {
        "id": "05_anomalies", "step": "04 · Аномалии", "min_duration": 13.5,
        "caption": "Виртуальный датчик: настраиваемые пороги, статистика и журнал отклонений",
        "narration": "Страница «Аномалии» — это виртуальный датчик. Пороги по моменту и давлению настраиваются, а журнал показывает, где фактические показания ГТИ расходятся с прогнозом. Например, если снизить порог по моменту до трёх десятых, число отклонений сразу пересчитывается.",
        "action_duration": 11.5,
    },
    {
        "id": "06_data", "step": "05 · Данные ГТИ", "min_duration": 12.5,
        "caption": "1 974 точки: поиск, фильтры, сортировка, пагинация и экспорт CSV",
        "narration": "В разделе «Данные ГТИ» — все тысяча девятьсот семьдесят четыре точки скважины. Работают поиск, фильтры по породе и качеству, сортировка по столбцам, пагинация и экспорт отфильтрованного набора в CSV.",
        "action_duration": 10.5,
    },
    {
        "id": "07_about", "step": "06 · О системе", "min_duration": 11.5,
        "caption": "Архитектура, конвейер данных, API и состояние сервисов",
        "narration": "И последний раздел — «О системе»: архитектура, конвейер обработки данных, список API-эндпоинтов и состояние сервисов. Весь контур разворачивается одной командой Docker Compose.",
        "action_duration": 9.5,
    },
    {
        "id": "08_final", "step": "DrillingForecast", "min_duration": 7.0,
        "caption": "Репозиторий: github.com/pomadoro90/DrillingForecastCoursework",
        "narration": "Проект доступен на GitHub: репозиторий Drilling Forecast Coursework. Спасибо за внимание!",
        "action_duration": 2.0,
    },
]


def wav_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / float(w.getframerate())


async def synth(text: str, mp3: Path) -> None:
    voices = [VOICE, "ru-RU-DmitryNeural", "ru-RU-DariyaNeural"]
    last_exc: Exception | None = None
    for attempt in range(8):
        voice = voices[attempt % len(voices)] if attempt >= 3 else VOICE
        try:
            comm = edge_tts.Communicate(text, voice, rate=RATE)
            await comm.save(str(mp3))
            return
        except Exception as exc:  # noqa: BLE001 - network hiccups of the TTS endpoint
            last_exc = exc
            print(f"  TTS retry {attempt + 1} for {mp3.name}: {type(exc).__name__}")
            await asyncio.sleep(2.0 + attempt * 1.5)
    raise RuntimeError(f"TTS failed for {mp3.name}: {last_exc}")


def main() -> None:
    async def run() -> None:
        for sc in SCENES:
            mp3 = AUDIO / f"{sc['id']}.mp3"
            wav = AUDIO / f"{sc['id']}.wav"
            await synth(sc["narration"], mp3)
            # convert to 48k stereo wav for uniform concatenation
            subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(mp3), "-ar", "48000", "-ac", "2", str(wav)], check=True)
            dur = wav_duration(wav)
            sc["audio_duration"] = round(dur, 3)
            sc["target_duration"] = round(max(sc["min_duration"], dur + 0.8), 2)
            print(sc["id"], "audio", sc["audio_duration"], "target", sc["target_duration"], flush=True)
            await asyncio.sleep(1.0)
    asyncio.run(run())
    (HERE / "timings.json").write_text(json.dumps(SCENES, ensure_ascii=False, indent=2), encoding="utf-8")
    print("total target:", round(sum(s["target_duration"] for s in SCENES), 1), "s")


if __name__ == "__main__":
    main()
