# -*- coding: utf-8 -*-
from PIL import Image, ImageDraw, ImageFont
import math

W, H = 1800, 1220
img = Image.new("RGB", (W, H), "white")
d = ImageDraw.Draw(img)
F_TITLE = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 26)
F_H = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 18)
F_B = ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", 16)
F_S = ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", 14)
F_L = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 13)

BLUE, GOLD, GREEN, DARK = "#2f5d8a", "#a8792a", "#2e7d4f", "#10263b"

d.text((W // 2, 24), "Интегрированная архитектура прогнозирования режимных параметров бурения", font=F_TITLE, fill=DARK, anchor="mm")


def band(x0, y0, x1, y1, color, border, title):
    d.rounded_rectangle([x0, y0, x1, y1], radius=14, fill=color, outline=border, width=2)
    d.text((x0 + 16, y0 + 14), title, font=F_H, fill=border)


def box(x0, y0, x1, y1, lines, fill="#ffffff", border=BLUE, fs=F_B, color=DARK, bold_first=True):
    d.rounded_rectangle([x0, y0, x1, y1], radius=10, fill=fill, outline=border, width=2)
    n = len(lines)
    line_h = fs.size + 7
    y = (y0 + y1) / 2 - (n - 1) * line_h / 2
    for i, line in enumerate(lines):
        f = F_L if (i == 0 and bold_first) else fs
        d.text(((x0 + x1) / 2, y + i * line_h), line, font=f, fill=color, anchor="mm")


def arrow(x0, y0, x1, y1, color=BLUE, width=3, dashed=False, head=12):
    dx, dy = x1 - x0, y1 - y0
    length = math.hypot(dx, dy)
    ux, uy = dx / length, dy / length
    ex, ey = x1 - ux * head, y1 - uy * head
    if dashed:
        seg, gap, pos = 10, 7, 0.0
        while pos < length - head:
            s = pos / length
            e = min((pos + seg) / length, (length - head) / length)
            d.line([(x0 + dx * s, y0 + dy * s), (x0 + dx * e, y0 + dy * e)], fill=color, width=width)
            pos += seg + gap
    else:
        d.line([(x0, y0), (ex, ey)], fill=color, width=width)
    px, py = -uy, ux
    d.polygon([(x1, y1), (ex + px * head * 0.55, ey + py * head * 0.55), (ex - px * head * 0.55, ey - py * head * 0.55)], fill=color)


def path(points, color=BLUE, width=3, dashed=False, arrow_end=True):
    for i in range(len(points) - 1):
        x0, y0 = points[i]; x1, y1 = points[i + 1]
        last = (i == len(points) - 2)
        if last and arrow_end:
            arrow(x0, y0, x1, y1, color=color, width=width, dashed=dashed)
        else:
            if dashed:
                arrow(x0, y0, x1, y1, color=color, width=width, dashed=True, head=1)
            else:
                d.line([(x0, y0), (x0 + (x1 - x0) * 0.999, y0 + (y1 - y0) * 0.999)], fill=color, width=width)


def label(x, y, text, color="#1c3f5e", bg="white"):
    bbox = d.textbbox((x, y), text, font=F_S, anchor="mm")
    d.rounded_rectangle([bbox[0] - 4, bbox[1] - 2, bbox[2] + 4, bbox[3] + 2], radius=4, fill=bg)
    d.text((x, y), text, font=F_S, fill=color, anchor="mm")


# Bands
band(40, 55, 1760, 228, "#fdf6e7", GOLD, "Уровни 0–2 (ISA-95 / IEC 62264): полевые устройства, ПЛК, станция ГТИ")
band(40, 252, 1760, 838, "#eef5fc", BLUE, "Уровень 3: интеграционный контур (Docker Compose) — ядро интегрированной модели")
band(40, 862, 1760, 1150, "#eef8f0", GREEN, "Уровень 4: мониторинг, анализ и принятие решений")

# L0-L2
box(70, 108, 350, 205, ["Датчики ГТИ", "P, M, ROP, ДМК,", "плотность, t°, газ"])
box(400, 128, 620, 192, ["ПЛК /", "буровая установка"])
box(670, 108, 1000, 205, ["SCADA / станция ГТИ", "первичная обработка,", "OPC UA / MQTT (проект)"])
box(1280, 108, 1730, 205, ["Эмулятор скважины", "simulator.py: replay 5190–5411 м,", "MQTT JSON, QoS 1"])
arrow(350, 156, 400, 156); arrow(620, 160, 670, 160)

# L3 boxes
box(70, 305, 370, 435, ["Исследовательский архив", "data.xlsx (2 листа: ГТИ и шлам)", ".pt-модели, метрики, код"], fill="#fff8e8", border=GOLD)
box(430, 315, 680, 425, ["etl.py", "Extract → Validate →", "Transform → Load"])
box(70, 510, 370, 625, ["Mosquitto :1883", "MQTT-брокер", "публикация-подписка"])
box(430, 510, 700, 625, ["worker.py", "Pydantic-валидация →", "UPSERT → событие"])
box(750, 510, 1040, 625, ["RabbitMQ :5672", "predict.requests", "predict.results"])
box(1080, 510, 1360, 625, ["predictor-consumer", "очередь → feature window", "→ расчёт и запись"])
box(1080, 305, 1360, 425, ["predictor", "FastAPI :8000, OpenAPI", "CNN-ансамбли (10 seeds)"])
box(1420, 320, 1715, 660, ["PostgreSQL 16", "wells", "lithology_intervals", "measurements (1974)", "model_registry", "predictions", "model_metrics (82)", "etl_runs"])

# Arrows in L3
arrow(370, 370, 430, 370); label(400, 350, "Excel", bg="#eef5fc")
path([(680, 390), (718, 390), (718, 464), (1420, 464)]); label(1040, 464, "SQL UPSERT (1974 + 397 строк)", bg="#eef5fc")

# Emulator -> Mosquitto elbow
path([(1270, 205), (1270, 238), (55, 238), (55, 568), (70, 568)], arrow_end=True)
label(760, 240, "MQTT JSON, QoS 1: drilling/78929GB/telemetry", bg="#eef5fc")
arrow(370, 568, 430, 568); label(400, 548, "MQTT", bg="#eef5fc")
arrow(700, 568, 750, 568); label(725, 548, "AMQP", bg="#eef5fc")
arrow(1040, 568, 1080, 568)
arrow(1220, 510, 1220, 425)
path([(1360, 568), (1392, 568), (1392, 505), (1450, 505)])
label(1180, 645, "predictions UPSERT", bg="#eef5fc")
arrow(1360, 365, 1420, 365); label(1390, 345, "SQL", bg="#eef5fc")


# L4 boxes
box(240, 905, 790, 1035, ["Веб-панель DrillingForecast :8501", "React + ECharts: факт vs прогноз, MAE / RMSE / R²,", "аномалии, качество данных, экспорт CSV"])
box(1010, 905, 1440, 1035, ["DrillingMonitorApi", "ASP.NET Core + Angular: измерения ГТИ,", "прогнозы CNN и MT-TCN (3888 строк seed)"])
box(620, 1070, 1280, 1130, ["Инженер-технолог, геолог, аналитик: браузер панели / DrillingMonitorApi"], fs=F_S)

# L3 -> L4 arrows
path([(1510, 660), (1510, 790), (515, 790), (515, 905)]); label(560, 790, "SQL: факт + прогноз", bg="#eef8f0")
path([(1700, 660), (1700, 790), (1225, 790), (1225, 905)]); label(1215, 790, "SQL: измерения", bg="#eef8f0")
path([(1110, 425), (1110, 760), (690, 760), (690, 905)], dashed=True); label(880, 760, "REST /predict, /predict/range", bg="#eef8f0")
path([(1350, 425), (1350, 850), (1400, 850), (1400, 905)], dashed=True); label(1410, 820, "REST API", bg="#eef8f0")
arrow(790, 970, 1010, 970, dashed=True); label(900, 950, "REST /predict/range", bg="#eef8f0")
path([(515, 1035), (515, 1052), (760, 1052), (760, 1070)], color=GREEN)
path([(1225, 1035), (1225, 1052), (1060, 1052), (1060, 1070)], color=GREEN)

d.text((60, 1168), "Сплошные линии — потоковый сценарий (MQTT / AMQP); штриховые — синхронные REST-вызовы, чтение БД и проектные интеграции.", font=F_S, fill="#444444")
d.text((60, 1191), "OPC UA и WITSML показаны как направления развития; в прототипе используется MQTT-эмулятор телеметрии.", font=F_S, fill="#444444")

from pathlib import Path
out_path = Path(__file__).resolve().parents[2] / "docs" / "figures" / "01_architecture.png"
img.save(out_path)
print("saved", out_path, img.size)



