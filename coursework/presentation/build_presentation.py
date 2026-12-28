# -*- coding: utf-8 -*-
"""Build the seminar presentation (PPTX) for the course work.

Design: 16:9, editorial/technical style matching the DrillingForecast web panel.
Requires python-pptx. Run from repository root:
    python coursework/presentation/build_presentation.py
"""
from __future__ import annotations

from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt
from lxml import etree

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"
ROOT = HERE.parents[1]
FIG = ROOT / "coursework" / "docs" / "figures"
OUT_PPTX = HERE / "Презентация_к_защите.pptx"

# ---------- Palette ----------
NAVY = RGBColor(0x0B, 0x16, 0x26)
NAVY_2 = RGBColor(0x12, 0x25, 0x3E)
INK = RGBColor(0x0F, 0x1F, 0x33)
MUTED = RGBColor(0x64, 0x74, 0x8B)
MUTED_LIGHT = RGBColor(0x8F, 0xA3, 0xBD)
LINE = RGBColor(0xE2, 0xE8, 0xF0)
SOFT = RGBColor(0xF3, 0xF5, 0xF9)
CARD = RGBColor(0xF8, 0xFA, 0xFC)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
BLUE = RGBColor(0x2F, 0x6F, 0xED)
BLUE_SOFT = RGBColor(0xEE, 0xF4, 0xFF)
ORANGE = RGBColor(0xF9, 0x73, 0x16)
ORANGE_SOFT = RGBColor(0xFF, 0xF7, 0xED)
GREEN = RGBColor(0x16, 0xA3, 0x4A)
GREEN_SOFT = RGBColor(0xEC, 0xFD, 0xF3)
RED = RGBColor(0xDC, 0x26, 0x26)
RED_SOFT = RGBColor(0xFE, 0xF2, 0xF2)
CYAN = RGBColor(0x08, 0x91, 0xB2)
PURPLE = RGBColor(0x7C, 0x3A, 0xED)
LIGHT_TEXT = RGBColor(0xCB, 0xD5, 0xE1)
PALE_BLUE = RGBColor(0x93, 0xC5, 0xFD)

BODY = "Segoe UI"
MONO = "Consolas"
TOTAL = 15


# ---------- Low-level helpers ----------
def rgb_hex(c: RGBColor) -> str:
    return str(c)


def set_fonts(run, name: str):
    rPr = run._r.get_or_add_rPr()
    for tag in ("a:latin", "a:cs", "a:ea"):
        el = rPr.find(qn(tag))
        if el is None:
            el = etree.SubElement(rPr, qn(tag))
        el.set("typeface", name)


def para(tf, content, size=12, color=INK, bold=False, font=BODY, align=PP_ALIGN.LEFT,
         space_after=0, space_before=0, line_spacing=1.0, first=False, italic=False,
         bullet=None, bullet_color=None, indent=0.20):
    p = tf.paragraphs[0] if first else tf.add_paragraph()
    p.alignment = align
    if space_after:
        p.space_after = Pt(space_after)
    if space_before:
        p.space_before = Pt(space_before)
    p.line_spacing = line_spacing
    if bullet:
        pPr = p._p.get_or_add_pPr()
        marL = int(Inches(indent))
        pPr.set("marL", str(marL))
        pPr.set("indent", str(-marL))
        buClr = etree.SubElement(pPr, qn("a:buClr"))
        srgb = etree.SubElement(buClr, qn("a:srgbClr"))
        srgb.set("val", rgb_hex(bullet_color or BLUE))
        buFont = etree.SubElement(pPr, qn("a:buFont"))
        buFont.set("typeface", "Arial")
        buChar = etree.SubElement(pPr, qn("a:buChar"))
        buChar.set("char", bullet)
    if isinstance(content, list) and content and isinstance(content[0], list):
        content = content[0]
    runs = content if isinstance(content, list) else [(content, {})]
    for text, opts in runs:
        r = p.add_run()
        r.text = text
        f = r.font
        name = opts.get("font", font)
        f.name = name
        set_fonts(r, name)
        f.size = Pt(opts.get("size", size))
        f.bold = opts.get("bold", bold)
        f.italic = opts.get("italic", italic)
        f.color.rgb = opts.get("color", color)
    return p


def text(slide, x, y, w, h, content, size=12, color=INK, bold=False, font=BODY,
         align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, line_spacing=1.0, space_after=0,
         italic=False, margins=(0, 0, 0, 0)):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.margin_left, tf.margin_right, tf.margin_top, tf.margin_bottom = [Inches(m) for m in margins]
    tf.vertical_anchor = anchor
    para(tf, content, size=size, color=color, bold=bold, font=font, align=align,
         line_spacing=line_spacing, space_after=space_after, italic=italic, first=True)
    return box


def bullets(slide, x, y, w, h, items, size=12, color=INK, bullet_color=BLUE, line_spacing=1.08,
            space_after=8, bullet="•", font=BODY):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, item in enumerate(items):
        para(tf, item, size=size, color=color, font=font, space_after=space_after,
             line_spacing=line_spacing, first=(i == 0), bullet=bullet, bullet_color=bullet_color)
    return box


def shape(slide, kind, x, y, w, h, fill=None, line=None, lw=0.75, radius=None, dash=None):
    shp = slide.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill is None:
        shp.fill.background()
    else:
        shp.fill.solid()
        shp.fill.fore_color.rgb = fill
    if line is None:
        shp.line.fill.background()
    else:
        shp.line.color.rgb = line
        shp.line.width = Pt(lw)
        if dash:
            shp.line.dash_style = dash
    shp.shadow.inherit = False
    if radius is not None and kind == MSO_SHAPE.ROUNDED_RECTANGLE:
        try:
            shp.adjustments[0] = radius
        except Exception:
            pass
    if shp.has_text_frame:
        shp.text_frame.text = ""
    return shp


def card(slide, x, y, w, h, fill=WHITE, line=LINE, radius=0.06, lw=0.75):
    return shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h, fill=fill, line=line, lw=lw, radius=radius)


def arrow(slide, x, y, w=0.30, h=0.22, color=None):
    return shape(slide, MSO_SHAPE.RIGHT_ARROW, x, y, w, h, fill=color or RGBColor(0x94, 0xA3, 0xB8), line=None)


def pill(slide, x, y, w, h, label, bg=BLUE_SOFT, fg=BLUE, size=9.5, bold=True, line=None):
    shp = shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h, fill=bg, line=line, lw=0.75, radius=0.5)
    tf = shp.text_frame
    tf.clear()
    tf.word_wrap = False
    tf.margin_left = tf.margin_right = Inches(0.04)
    tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    para(tf, label, size=size, color=fg, bold=bold, align=PP_ALIGN.CENTER, first=True)
    return shp


def circle_num(slide, x, y, d, label, bg=BLUE, fg=WHITE, size=12):
    shp = shape(slide, MSO_SHAPE.OVAL, x, y, d, d, fill=bg, line=None)
    tf = shp.text_frame
    tf.clear()
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    para(tf, label, size=size, color=fg, bold=True, align=PP_ALIGN.CENTER, first=True)
    return shp


def set_bg(slide, color: RGBColor):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_notes(slide, text: str):
    slide.notes_slide.notes_text_frame.text = text


def add_header(slide, section: str, title: str, subtitle: str | None = None, page: int = 2, footer: bool = True):
    text(slide, 0.68, 0.40, 9.5, 0.26, section.upper(), size=10, color=BLUE, bold=True)
    text(slide, 0.68, 0.67, 12.0, 0.62, title, size=24.5, color=INK, bold=True, line_spacing=0.98)
    if subtitle:
        text(slide, 0.68, 1.20, 11.7, 0.30, subtitle, size=11.3, color=MUTED)
    # wordmark
    text(slide, 10.45, 0.42, 2.2, 0.22, [("Drilling", {"bold": True, "color": INK}), ("Forecast", {"bold": True, "color": BLUE})],
         size=9.5, align=PP_ALIGN.RIGHT)
    if footer:
        line = shape(slide, MSO_SHAPE.RECTANGLE, 0.68, 7.05, 11.97, 0.012, fill=LINE, line=None)
        text(slide, 0.68, 7.13, 9.3, 0.2, "Интегрированная компьютерная модель прогнозирования режимных параметров бурения",
             size=7.5, color=MUTED)
        text(slide, 10.4, 7.13, 2.25, 0.2, f"DrillingForecast · 2026 · {page:02d} / {TOTAL}", size=7.5,
             color=MUTED, align=PP_ALIGN.RIGHT)


def add_picture_fit(slide, path: Path, x, y, w=None, h=None):
    if w is not None:
        pic = slide.shapes.add_picture(str(path), Inches(x), Inches(y), width=Inches(w))
    else:
        pic = slide.shapes.add_picture(str(path), Inches(x), Inches(y), height=Inches(h))
    return pic


def notes(slide, t: str):
    slide.notes_slide.notes_text_frame.text = t


# ---------- Deck ----------
prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
BLANK = prs.slide_layouts[6]


def new_slide(bg=WHITE):
    s = prs.slides.add_slide(BLANK)
    set_bg(s, bg)
    return s


# =====================================================================
# 1. COVER
# =====================================================================
s = new_slide(NAVY)
# subtle grid lines
for i in range(1, 26):
    x = i * 0.52
    shape(s, MSO_SHAPE.RECTANGLE, x, 0, 0.008, 7.5, fill=NAVY_2, line=None)
for j in range(1, 14):
    y = j * 0.55
    shape(s, MSO_SHAPE.RECTANGLE, 0, y, 13.333, 0.008, fill=NAVY_2, line=None)
# decorative glow shapes
glow = shape(s, MSO_SHAPE.OVAL, 8.55, -1.8, 6.8, 6.8, fill=RGBColor(0x12, 0x30, 0x58), line=None)
glow2 = shape(s, MSO_SHAPE.OVAL, 10.6, 4.6, 4.1, 4.1, fill=RGBColor(0x16, 0x2B, 0x45), line=None)
# cover profile image
add_picture_fit(s, ASSETS / "cover_profile.png", 7.35, 3.95, w=6.3)

# brand row
shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, 0.72, 0.52, 0.10, 0.42, fill=ORANGE, line=None, radius=0.5)
text(s, 0.95, 0.48, 3.0, 0.25, "DrillingForecast", size=15, color=WHITE, bold=True)
text(s, 0.95, 0.75, 4.0, 0.20, "интегрированная компьютерная модель", size=9, color=MUTED_LIGHT)
text(s, 9.0, 0.56, 3.62, 0.24, "СЕМИНАР · КУРСОВАЯ РАБОТА · 2026", size=9.5, color=PALE_BLUE, bold=True, align=PP_ALIGN.RIGHT)

text(s, 0.74, 1.62, 7.3, 0.25, "ПРОЕКТИРОВАНИЕ АСУ · ИНТЕГРИРОВАННЫЕ СИСТЕМЫ", size=10.5, color=PALE_BLUE, bold=True)
text(s, 0.70, 1.98, 7.9, 2.45,
     "Разработка интегрированной компьютерной модели прогнозирования режимных параметров бурения",
     size=36, color=WHITE, bold=True, line_spacing=0.98)
# accent line
shape(s, MSO_SHAPE.RECTANGLE, 0.74, 4.52, 1.15, 0.055, fill=ORANGE, line=None)
text(s, 0.74, 4.74, 6.25, 0.85,
     "От двух листов Excel и потока ГТИ — к сервису прогноза, веб-панели и встраиванию в мониторинг",
     size=14.5, color=LIGHT_TEXT, line_spacing=1.18)

# bottom meta
shape(s, MSO_SHAPE.RECTANGLE, 0.74, 6.48, 11.9, 0.01, fill=RGBColor(0x2A, 0x3D, 0x55), line=None)
text(s, 0.74, 6.62, 4.3, 0.5,
     [("Скважина 78929ГБ · Приобское месторождение · куст 618\n", {"color": LIGHT_TEXT}),
      ("3438–5411 м · шаг 1 м · 1 974 точки", {"color": MUTED_LIGHT})], size=9.5, line_spacing=1.35)
text(s, 4.9, 6.62, 4.3, 0.5,
     [("Выполнил: [ФИО, группа]\n", {"color": LIGHT_TEXT}),
      ("Руководитель: [уч. степень, ФИО]", {"color": MUTED_LIGHT})], size=9.5, line_spacing=1.35)
text(s, 9.3, 6.62, 3.3, 0.5, [("Москва\n", {"color": LIGHT_TEXT}), ("2026", {"color": MUTED_LIGHT})],
     size=9.5, align=PP_ALIGN.RIGHT, line_spacing=1.35)
text(s, 7.76, 6.25, 4.9, 0.2, "факт ГТИ  ·  прогноз ансамбля CNN", size=8, color=RGBColor(0x60, 0x7A, 0x9B), align=PP_ALIGN.RIGHT)
notes(s, "Добрый день. Тема моей курсовой работы — разработка интегрированной компьютерной модели прогнозирования "
         "режимных параметров бурения. Если коротко: у меня уже была исследовательская модель, которая прогнозирует "
         "давление нагнетания и момент на роторе по данным ГТИ и шлама, а в этой работе я превратил её в работающую "
         "интегрированную систему: с канонической базой данных, обменом сообщениями, сервисом прогноза, веб-панелью "
         "и встраиванием в существующий мониторинг.")

# =====================================================================
# 2. CONTEXT / GOAL
# =====================================================================
s = new_slide()
add_header(s, "01 · Контекст", "Модель — ещё не система. Нужен контур, в котором она работает", page=2)

problem_items = [
    ("01", "Данные разрознены", "Два листа Excel с разной гранулярностью: пометровая запись ГТИ и описание шлама по интервалам ~5 м."),
    ("02", "Модель живёт в скриптах", "Подготовка признаков, обучение и прогноз выполняются вручную; нет сервиса, версий и единого хранилища."),
    ("03", "В мониторинге — только простые модели", "Существующее приложение знает Naive, Ridge, SVR, XGBoost, но не нейросети."),
]
for i, (num, head, body) in enumerate(problem_items):
    y = 1.62 + i * 1.43
    card(s, 0.68, y, 6.05, 1.25, fill=CARD, line=LINE)
    shape(s, MSO_SHAPE.RECTANGLE, 0.68, y + 0.15, 0.055, 0.95, fill=LINE, line=None)
    text(s, 0.90, y + 0.18, 0.6, 0.3, num, size=11, color=BLUE, bold=True)
    text(s, 1.52, y + 0.15, 4.95, 0.28, head, size=13.2, color=INK, bold=True)
    text(s, 1.52, y + 0.47, 4.95, 0.70, body, size=10.3, color=MUTED, line_spacing=1.15)

# navy quote card
card(s, 7.05, 1.62, 5.6, 2.38, fill=NAVY, line=None)
text(s, 7.36, 1.86, 5.0, 0.25, "ЦЕЛЬ РАБОТЫ", size=9.5, color=PALE_BLUE, bold=True)
text(s, 7.36, 2.18, 5.0, 1.65,
     "Повысить обоснованность прогноза P и M за счёт интеграции данных ГТИ и шлама, ансамблевых CNN и сервисного слоя, встроенного в мониторинг.",
     size=13.4, color=WHITE, bold=True, line_spacing=1.2)

targets = [
    ("P", "Давление нагнетания", "атм", BLUE, BLUE_SOFT),
    ("M", "Момент на роторе", "кН·м", ORANGE, ORANGE_SOFT),
    ("1 м", "Горизонт прогноза", "в контуре · шаг 1 м", GREEN, GREEN_SOFT),
]
for i, (big, lab, unit, col, soft) in enumerate(targets):
    y = 4.22 + i * 0.88
    card(s, 7.05, y, 5.6, 0.76, fill=WHITE, line=LINE)
    box = shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, 7.20, y + 0.13, 0.72, 0.50, fill=soft, line=None, radius=0.18)
    tf = box.text_frame; tf.clear(); tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    para(tf, big, size=15 if len(big) < 2 else 13, color=col, bold=True, align=PP_ALIGN.CENTER, first=True)
    text(s, 8.08, y + 0.17, 4.4, 0.25, lab, size=11.5, color=INK, bold=True)
    text(s, 8.08, y + 0.43, 4.4, 0.22, unit, size=9.5, color=MUTED)

text(s, 0.68, 6.22, 6.05, 0.55,
     [[("Что сделано: ", {"bold": True, "color": INK}),
       ("ETL → PostgreSQL → MQTT / RabbitMQ → CNN-ансамбли → FastAPI → веб-панель и DrillingMonitorApi", {"color": MUTED})]],
     size=10.6, line_spacing=1.2)
notes(s, "Контекст простой: у меня уже была модель, но она существовала как набор скриптов и Excel-файлов. "
         "Данные ГТИ и шлам лежат в разных таблицах с разной гранулярностью, модель требует подготовленных признаков, "
         "а в системе мониторинга нейросетей не было. Цель курсовой — не переписать модель, а собрать вокруг неё "
         "интегрированный контур: данные, хранилище, обмен, сервис и интерфейс.")

# =====================================================================
# 3. DATA
# =====================================================================
s = new_slide()
add_header(s, "02 · Данные", "Реальная скважина, два источника, разная гранулярность",
           "Скважина 78929ГБ · Приобское месторождение · куст 618 · заказчик «РН-Юганскнефтегаз»", page=3)

stats = [
    ("1 974", "точки ГТИ", "3438–5411 м · шаг 1 м", BLUE),
    ("397", "интервалов шлама", "описание по ~5 м", CYAN),
    ("2", "листа Excel", "ГТИ + литология", ORANGE),
    ("7,9 %", "точек с отклонением", "виртуальный датчик M", RED),
]
for i, (big, lab, sub, col) in enumerate(stats):
    x = 0.68 + (i % 2) * 2.55
    y = 1.70 + (i // 2) * 2.12
    card(s, x, y, 2.35, 1.92, fill=WHITE, line=LINE)
    shape(s, MSO_SHAPE.RECTANGLE, x + 0.22, y + 0.20, 0.42, 0.04, fill=col, line=None)
    text(s, x + 0.22, y + 0.34, 2.0, 0.55, big, size=28, color=INK, bold=True)
    text(s, x + 0.22, y + 0.95, 2.0, 0.26, lab, size=11.5, color=INK, bold=True)
    text(s, x + 0.22, y + 1.24, 2.0, 0.45, sub, size=9.5, color=MUTED, line_spacing=1.1)

# table 1 mock
card(s, 5.85, 1.70, 6.82, 2.18, fill=CARD, line=LINE)
text(s, 6.10, 1.88, 6.3, 0.26, "Табл. 1 · Оперативный анализ · шаг 1 м", size=11.5, color=INK, bold=True)
text(s, 6.10, 2.15, 6.3, 0.22, "показания станции ГТИ: давление, момент, ROP, ДМК, газ", size=9.2, color=MUTED)
cols = ["Глубина", "P, атм", "M, кН·м", "ROP", "ДМК", "C1, %"]
rows = [
    ["5190", "268,3", "22,03", "33,6", "1,78", "0,024"],
    ["5266", "267,7", "19,29", "7,3", "8,26", "0,023"],
    ["5411", "266,9", "22,51", "35,8", "1,67", "0,201"],
]
x0, y0 = 6.10, 2.50
colw = [0.88, 0.95, 1.02, 0.82, 0.88, 0.88]
# header
xx = x0
for c, w in zip(cols, colw):
    text(s, xx, y0, w, 0.22, c, size=8.6, color=MUTED, bold=True)
    xx += w
shape(s, MSO_SHAPE.RECTANGLE, x0, y0 + 0.26, 5.95, 0.012, fill=LINE, line=None)
for ri, row in enumerate(rows):
    yy = y0 + 0.36 + ri * 0.36
    xx = x0
    for ci, (val, w) in enumerate(zip(row, colw)):
        text(s, xx, yy, w, 0.25, val, size=10.2, color=INK if ci == 0 else RGBColor(0x33, 0x41, 0x55),
             bold=(ci == 1), font=MONO)
        xx += w
    if ri < 2:
        shape(s, MSO_SHAPE.RECTANGLE, x0, yy + 0.29, 5.95, 0.008, fill=RGBColor(0xE9, 0xEE, 0xF5), line=None)

# table 2 mock
card(s, 5.85, 4.06, 6.82, 1.95, fill=WHITE, line=LINE)
text(s, 6.10, 4.24, 6.3, 0.26, "Табл. 2 · Описание шлама · интервалы ~5 м", size=11.5, color=INK, bold=True)
text(s, 6.10, 4.51, 6.3, 0.22, "доли пород, ЛБА, литологическое описание, насыщение", size=9.2, color=MUTED)
# interval row
pill(s, 6.10, 4.86, 1.36, 0.32, "5265–5270 м", bg=BLUE_SOFT, fg=BLUE, size=9.5)
pill(s, 7.60, 4.86, 1.05, 0.32, "аргиллит 5 %", bg=SOFT, fg=MUTED, size=8.8)
pill(s, 8.76, 4.86, 1.15, 0.32, "алевролит 40 %", bg=SOFT, fg=MUTED, size=8.8)
pill(s, 10.02, 4.86, 1.22, 0.32, "песчаник 55 %", bg=ORANGE_SOFT, fg=ORANGE, size=8.8)
text(s, 6.10, 5.32, 6.3, 0.40,
     [[("«Песчаник серый, мелкозернистый, средней крепости…»", {"italic": True, "color": MUTED})]],
     size=10.0)
text(s, 6.10, 5.66, 6.3, 0.24,
     [[("→ преобладающая порода: ", {"color": MUTED}), ("Песчаник", {"bold": True, "color": ORANGE}),
       ("  ·  one-hot признак для модели", {"color": MUTED})]], size=9.6)

text(s, 0.68, 5.98, 4.9, 0.85,
     [[("Целевые параметры — только P и M.\n", {"bold": True, "color": INK}),
       ("ROP, ДМК, раствор, газ и литология — входные признаки модели.", {"color": MUTED})]],
     size=10.5, line_spacing=1.22)
pill(s, 0.68, 6.95, 2.65, 0.0, "", bg=WHITE, fg=WHITE)
notes(s, "Данные — реальная скважина 78929ГБ Приобского месторождения, куст 618. Один лист — пометровая запись ГТИ: "
         "1974 точки на глубинах 3438–5411 метров. Второй лист — описание шлама: 397 интервалов примерно по 5 метров. "
         "Прогнозируем два параметра: давление нагнетания P и момент на роторе M. Остальное — ROP, ДМК, раствор, "
         "газовый каротаж, литология — это признаки. Вот, например, на глубине 5266 метров видно, как упала "
         "механическая скорость и момент — такие точки для модели самые сложные.")

# =====================================================================
# 4. ETL / DATA INTEGRATION
# =====================================================================
s = new_slide()
add_header(s, "03 · Интеграция данных", "Шесть неоднородностей — один канонический слой", page=4)

items = [
    ("01", "Разная гранулярность", "ГТИ — шаг 1 м, шлам — интервалы ~5 м.\nРешение: присоединение литологии к каждому метру по глубине."),
    ("02", "Форматы и шапки", "Десятичные запятые, многострочные шапки, объединённые ячейки.\nРешение: типизация, очистка, единые имена с единицами."),
    ("03", "Пропуски", "Доля аргиллита заполнена лишь в 32 % точек (67,6 % пропусков).\nРешение: NULL + медиана train + флаг argillite_missing."),
    ("04", "Текст вместо признака", "Порода указана в литологическом описании.\nРешение: извлечение преобладающей породы, one-hot кодирование."),
    ("05", "Коллинеарность", "Дубли плотности, температуры, газов и долей пород.\nРешение: корреляционный отбор признаков, исключение избыточных."),
    ("06", "Разрозненность", "Excel, скрипты, SQLite экспериментов, отдельная система мониторинга.\nРешение: ETL в PostgreSQL — 7 канонических таблиц."),
]
for i, (num, head, body) in enumerate(items):
    x = 0.68 + (i % 3) * 4.03
    y = 1.52 + (i // 3) * 1.95
    card(s, x, y, 3.84, 1.76, fill=WHITE, line=LINE)
    text(s, x + 0.22, y + 0.17, 0.5, 0.25, num, size=11, color=BLUE if i != 2 else ORANGE, bold=True)
    text(s, x + 0.74, y + 0.16, 2.9, 0.28, head, size=13, color=INK, bold=True)
    text(s, x + 0.22, y + 0.56, 3.42, 1.05, body, size=9.8, color=MUTED, line_spacing=1.16)

# bottom flow bar
card(s, 0.68, 5.58, 11.97, 1.06, fill=NAVY, line=None, radius=0.08)
text(s, 0.96, 5.75, 3.1, 0.28, "ETL-КОНВЕЙЕР", size=9, color=PALE_BLUE, bold=True)
text(s, 0.96, 6.04, 6.4, 0.34,
     [[("Excel", {"color": WHITE}), ("  →  Validate  →  Transform  →  Load  →  ", {"color": LIGHT_TEXT}),
       ("PostgreSQL", {"color": RGBColor(0x93, 0xC5, 0xFD), "bold": True})]], size=12.5, bold=True, font=BODY)
pill(s, 7.70, 5.88, 2.55, 0.44, "1 974 + 397 + 82 записи", bg=NAVY_2, fg=WHITE, size=9.8)
pill(s, 10.40, 5.88, 1.95, 0.44, "12,3 секунды", bg=NAVY_2, fg=RGBColor(0xFD, 0xBA, 0x74), size=9.8)
notes(s, "Главная часть курсовой — интеграционная. На слайде шесть проблем неоднородности, с которыми я столкнулся. "
         "Разная гранулярность: ГТИ по метру, шлам по пять метров — литология присоединяется к каждому метру по глубине. "
         "Запятые и многострочные шапки — типизация. Аргиллит заполнен только в 32 процентах точек — я не заполняю его "
         "в ETL, а оставляю NULL и уже в модели заменяю медианой обучающего интервала с отдельным флагом. "
         "Порода извлекается из текста, коллинеарные признаки отбрасываются. В итоге ETL за 12 секунд загружает "
         "1974 точки, 397 интервалов и 82 метрики в семь канонических таблиц.")

# =====================================================================
# 5. ARCHITECTURE (native diagram)
# =====================================================================
s = new_slide()
add_header(s, "04 · Архитектура", "Пять уровней, три канала обмена, один контур",
           "ISA-95 / IEC 62264: уровень 2 (ГТИ) → уровень 3 (интеграционный контур) → уровень 4 (мониторинг)", page=5)

cols = [
    ("1", "Поле и ГТИ", "Уровень 2", ["Датчики P, M, ROP, газ", "SCADA / станция ГТИ", "Эмулятор скважины"], BLUE, BLUE_SOFT),
    ("2", "Приём", "worker.py", ["Pydantic-валидация", "UPSERT в PostgreSQL", "событие в очередь"], CYAN, RGBColor(0xEC, 0xFE, 0xFF)),
    ("3", "Хранилище", "PostgreSQL 16", ["7 канонических таблиц", "1 974 · 397 · 82", "идемпотентный UPSERT"], NAVY, RGBColor(0xE8, 0xEE, 0xF6)),
    ("4", "Обработка", "RabbitMQ + CNN", ["predict.requests", "2 ансамбля × 10 сетей", "consumer + FastAPI"], ORANGE, ORANGE_SOFT),
    ("5", "Потребление", "Уровень 4", ["Веб-панель DrillingForecast", "DrillingMonitorApi", "Swagger / REST API"], GREEN, GREEN_SOFT),
]
x_start, cw, gap, cy, ch = 0.68, 2.16, 0.37, 1.70, 2.62
proto = ["MQTT", "SQL", "AMQP", "REST"]
for i, (num, title, sub, lines, col, soft) in enumerate(cols):
    x = x_start + i * (cw + gap)
    card(s, x, cy, cw, ch, fill=WHITE, line=LINE, radius=0.07)
    # top accent strip
    shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, x + 0.18, cy + 0.18, 0.38, 0.38, fill=soft, line=None, radius=0.25)
    circle_num(s, x + 0.22, cy + 0.22, 0.30, num, bg=col, fg=WHITE, size=10)
    text(s, x + 0.18, cy + 0.70, cw - 0.3, 0.28, title, size=14, color=INK, bold=True)
    text(s, x + 0.18, cy + 0.99, cw - 0.3, 0.22, sub, size=9, color=col, bold=True)
    shape(s, MSO_SHAPE.RECTANGLE, x + 0.18, cy + 1.27, cw - 0.36, 0.01, fill=LINE, line=None)
    bullets(s, x + 0.18, cy + 1.40, cw - 0.28, 1.1, lines, size=9.6, color=RGBColor(0x33, 0x41, 0x55),
            bullet_color=col, space_after=4, line_spacing=1.05)
    if i < 4:
        ax = x + cw + 0.07
        arrow(s, ax, cy + 1.18, w=0.23, h=0.20, color=RGBColor(0x94, 0xA3, 0xB8))
        # protocol pill above arrow
        pill(s, ax - 0.185, cy + 0.80, 0.60, 0.24, proto[i], bg=SOFT, fg=MUTED, size=7.4)

# bottom info band
by = 4.68
card(s, 0.68, by, 11.97, 1.95, fill=CARD, line=LINE)
blocks = [
    ("Каналы обмена", [
        [("MQTT", {"bold": True, "color": CYAN}), (" — телеметрия, QoS 1, publish/subscribe", {"color": MUTED})],
        [("AMQP / RabbitMQ", {"bold": True, "color": ORANGE}), (" — задания и события", {"color": MUTED})],
        [("REST / JSON", {"bold": True, "color": BLUE}), (" — синхронные вызовы и OpenAPI", {"color": MUTED})],
    ]),
    ("Компоненты", [
        [("9 сервисов", {"bold": True, "color": INK}), (" в Docker Compose", {"color": MUTED})],
        [("FastAPI + PyTorch CPU", {"bold": True, "color": INK}), (" · ансамбли 10 seeds", {"color": MUTED})],
        [("React + ECharts", {"bold": True, "color": INK}), (" · nginx + BFF /api/*", {"color": MUTED})],
    ]),
    ("Почему так", [
        [("Слабая связность: ", {"bold": True, "color": INK}), ("источник не знает подписчиков", {"color": MUTED})],
        [("Замена модели ", {"bold": True, "color": INK}), ("без правок потребителей", {"color": MUTED})],
        [("Готовность к потоку ", {"bold": True, "color": INK}), ("и пакетным расчётам", {"color": MUTED})],
    ]),
]
for i, (head, lines) in enumerate(blocks):
    bx = 0.95 + i * 3.95
    text(s, bx, by + 0.20, 3.6, 0.24, head, size=10.3, color=BLUE, bold=True)
    for j, ln in enumerate(lines):
        text(s, bx, by + 0.58 + j * 0.36, 3.65, 0.3, ln, size=9.7)
    if i < 2:
        shape(s, MSO_SHAPE.RECTANGLE, 0.95 + i * 3.95 + 3.68, by + 0.22, 0.01, 1.5, fill=LINE, line=None)
notes(s, "Архитектура построена по уровням ISA-95. Слева направо: источник данных на уровне 2, приём через MQTT и "
         "валидацию, каноническое хранилище PostgreSQL, обработка через RabbitMQ и ансамбли CNN, потребление — "
         "веб-панель и DrillingMonitorApi. Три канала обмена: MQTT для телеметрии, AMQP для очередей заданий, "
         "REST для синхронных запросов. Важный принцип — слабая связность: заменить модель или добавить потребителя "
         "можно, не переписывая остальные компоненты.")

# =====================================================================
# 6. MODEL
# =====================================================================
s = new_slide()
add_header(s, "05 · Компьютерная модель", "Ансамбль CNN: 10 сетей, окно 6 метров, горизонт 1 метр в контуре",
           "Две модели: CNN-M для момента на роторе и CNN-P для давления нагнетания; итог — среднее 10 независимых запусков", page=6)

blocks = [
    ("Признаки", "15–18 на точку", ["Лаги P и M на 1–3 м, rolling 3 м", "Газ (C1, C2), ROP, ДМК, раствор", "Порода (one-hot), argillite_missing", "z-нормировка только по train"], BLUE, BLUE_SOFT),
    ("CNN-ансамбль", "10 сетей × 5–6 тыс. параметров", ["1 свёрточный слой, 64 фильтра", "Ядро 5, окно 6 м, dropout 0,1", "Функция потерь MSE / Хьюберт", "Ранняя остановка по val"], ORANGE, ORANGE_SOFT),
    ("Прогноз", "P и M на 1 м вперёд", ["P — давление нагнетания, атм", "M — момент на роторе, кН·м", "Ансамбль: среднее 10 копий", "Инференс на CPU: ~6 мс"], GREEN, GREEN_SOFT),
]
bx, bw, bgap = 0.68, 3.74, 0.38
for i, (head, sub, lines, col, soft) in enumerate(blocks):
    x = bx + i * (bw + bgap)
    card(s, x, 1.62, bw, 1.95, fill=WHITE, line=LINE)
    shape(s, MSO_SHAPE.RECTANGLE, x + 0.22, 1.84, 0.40, 0.045, fill=col, line=None)
    text(s, x + 0.22, 1.96, bw - 0.4, 0.28, head, size=14, color=INK, bold=True)
    text(s, x + 0.22, 2.25, bw - 0.4, 0.22, sub, size=9.3, color=col, bold=True)
    bullets(s, x + 0.22, 2.56, bw - 0.36, 0.95, lines, size=9.2, color=RGBColor(0x33, 0x41, 0x55),
            bullet_color=col, space_after=2, line_spacing=1.03)
    if i < 2:
        arrow(s, x + bw + 0.06, 2.50, w=0.26, h=0.22, color=RGBColor(0x94, 0xA3, 0xB8))

# results cards
res = [
    ("M", "Крутящий момент на роторе", "0,224", "кН·м  ·  MAE", "R² 0,61", "ΔR² 0,66", "−23 % к Ridge · p < 0,001",
     "Лучшая модель — CNN-M. На 93 % точек ошибка ≤ 0,5 кН·м.", ORANGE, ORANGE_SOFT, "CNN-M"),
    ("P", "Давление нагнетания", "1,326", "атм  ·  MAE", "R² 0,739", "ΔR² 0,26", "выигрыш над Ridge незначим",
     "Цифра честная: без данных о насосах давления модель не спасает.", BLUE, BLUE_SOFT, "CNN-P"),
]
for i, (t, title, val, unit, r2, dr2, badge, foot, col, soft, mname) in enumerate(res):
    x = 0.68 + i * 6.10
    card(s, x, 3.84, 5.87, 2.32, fill=WHITE, line=LINE)
    shape(s, MSO_SHAPE.RECTANGLE, x + 0.0, 3.98, 0.075, 2.04, fill=col, line=None)
    text(s, x + 0.30, 4.03, 4.6, 0.26, title, size=11.3, color=MUTED, bold=True)
    pill(s, x + 4.62, 3.99, 0.95, 0.26, mname, bg=soft, fg=col, size=8.8)
    text(s, x + 0.30, 4.32, 3.2, 0.72, [[(val, {"size": 37, "bold": True, "color": INK})], ], size=37)
    text(s, x + 2.15, 4.55, 2.8, 0.28, unit, size=10.5, color=MUTED)
    text(s, x + 0.30, 5.08, 5.2, 0.30,
         [[(r2, {"bold": True, "color": col}), ("   ·   ", {"color": LINE}), (dr2, {"bold": True, "color": INK}),
           ("   ·   ", {"color": LINE}), (badge, {"bold": True, "color": col if i == 0 else MUTED})]], size=11.2)
    shape(s, MSO_SHAPE.RECTANGLE, x + 0.30, 5.49, 5.2, 0.01, fill=LINE, line=None)
    text(s, x + 0.30, 5.61, 5.2, 0.40, foot, size=9.7, color=MUTED, line_spacing=1.15)

# bottom honest insight
card(s, 0.68, 6.36, 11.97, 0.46, fill=NAVY, line=None, radius=0.12)
text(s, 0.92, 6.44, 11.5, 0.3,
     [[("Главное: ", {"bold": True, "color": RGBColor(0xFD, 0xBA, 0x74)}),
       ("момент определяется физикой разрушения породы — модель работает; давление определяется гидравликой — нужны новые измерения, а не ещё один слой сети.",
        {"color": LIGHT_TEXT})]], size=10.2)
notes(s, "Модель — две отдельные CNN: одна для момента, вторая для давления, каждая — ансамбль из 10 сетей. "
         "Вход — 15–18 признаков: лаги самих параметров, скользящие статистики, газ, скорость проходки, раствор, порода. "
         "Окно — 6 метров, один свёрточный слой, 64 фильтра — то есть модель очень компактная, около 5–6 тысяч параметров. "
         "Результат по моменту: MAE 0,224 кН·м, R² 0,61, это на 23 процента лучше Ridge. По давлению — MAE 1,33 атм, "
         "R² 0,74, но выигрыш над Ridge статистически незначим. Это честный результат, и он важен.")

# =====================================================================
# 7. METHODOLOGY
# =====================================================================
s = new_slide()
add_header(s, "06 · Методика", "Честная проверка вместо случайного разбиения",
           "Данные — ряд по глубине: соседние метры сильно коррелируют, случайное разбиение даёт утечку", page=7)

# depth bar
bar_x, bar_y, bar_w, bar_h = 0.68, 1.70, 11.97, 0.86
w_train = bar_w * 1462 / 1974
w_val = bar_w * 250 / 1974
w_test = bar_w * 262 / 1974
seg1 = shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, bar_x, bar_y, w_train + 0.08, bar_h, fill=NAVY, line=None, radius=0.10)
seg2 = shape(s, MSO_SHAPE.RECTANGLE, bar_x + w_train, bar_y, w_val, bar_h, fill=CYAN, line=None)
seg3 = shape(s, MSO_SHAPE.RECTANGLE, bar_x + w_train + w_val, bar_y, w_test, bar_h, fill=ORANGE, line=None)
text(s, bar_x + 0.25, bar_y + 0.14, 4.5, 0.28, "TRAIN · 3438–4900 м", size=11.5, color=WHITE, bold=True)
text(s, bar_x + 0.25, bar_y + 0.44, 4.5, 0.28, "1 462 точки · обучение модели", size=9.5, color=LIGHT_TEXT)
text(s, bar_x + w_train + 0.10, bar_y + 0.13, w_val - 0.15, 0.28, "VAL", size=10.5, color=WHITE, bold=True)
text(s, bar_x + w_train + 0.10, bar_y + 0.41, w_val - 0.12, 0.36, "4900–5150\n250", size=8.4, color=WHITE, line_spacing=1.0)
text(s, bar_x + w_train + w_val + 0.10, bar_y + 0.13, w_test - 0.15, 0.28, "TEST", size=10.5, color=WHITE, bold=True)
text(s, bar_x + w_train + w_val + 0.10, bar_y + 0.41, w_test - 0.12, 0.36, "5150–5411\n262", size=8.4, color=WHITE, line_spacing=1.0)
# bracket under test
bx0 = bar_x + w_train + w_val
shape(s, MSO_SHAPE.RECTANGLE, bx0, bar_y + bar_h + 0.08, w_test, 0.018, fill=ORANGE, line=None)
shape(s, MSO_SHAPE.RECTANGLE, bx0, bar_y + bar_h + 0.08, 0.015, 0.12, fill=ORANGE, line=None)
shape(s, MSO_SHAPE.RECTANGLE, bx0 + w_test - 0.015, bar_y + bar_h + 0.08, 0.015, 0.12, fill=ORANGE, line=None)
text(s, 7.60, bar_y + bar_h + 0.17, 5.05, 0.24, "Оценка: 222 точки с 5190 м (минус первые 40 м)", size=9.5, color=ORANGE, bold=True, align=PP_ALIGN.RIGHT)

# left card: why no random split
card(s, 0.68, 3.00, 5.87, 2.70, fill=CARD, line=LINE)
text(s, 0.94, 3.20, 5.2, 0.28, "Почему нельзя случайно перемешивать метры", size=12.5, color=INK, bold=True)
bullets(s, 0.94, 3.62, 5.35, 1.95, [
    [("Соседние метры почти одинаковы: ", {"color": MUTED}), ("r = 0,95", {"bold": True, "color": INK}), (" для P и ", {"color": MUTED}), ("r = 0,86", {"bold": True, "color": INK}), (" для M", {"color": MUTED})],
    [("Случайное разбиение превращает прогноз в интерполяцию между соседними метрами — оценка завышается.", {"color": MUTED})],
    [("Лаги, rolling и нормировка считаются только по прошлому и внутри блока глубины.", {"color": MUTED})],
], size=10.3, bullet_color=ORANGE, space_after=8, line_spacing=1.12)

# right card: selection protocol
card(s, 6.78, 3.00, 5.87, 2.70, fill=CARD, line=LINE)
text(s, 7.04, 3.20, 5.2, 0.28, "Как выбирали модель и проверяли различия", size=12.5, color=INK, bold=True)
stat4 = [("611", "конфигураций"), ("1 993", "обучения"), ("10", "seeds в ансамбле"), ("41", "пара → Holm")]
for i, (big, lab) in enumerate(stat4):
    x = 7.04 + (i % 2) * 2.76
    y = 3.60 + (i // 2) * 0.72
    text(s, x, y, 1.25, 0.38, big, size=21, color=BLUE if i % 2 == 0 else ORANGE, bold=True)
    text(s, x + 1.12, y + 0.10, 1.65, 0.26, lab, size=9.6, color=MUTED)
text(s, 7.04, 5.22, 5.35, 0.38, "Диболд–Мариано + Ньюи–Уэст  ·  блочный бутстрэп 2000×  ·  test открыт один раз", size=8.9, color=MUTED, line_spacing=1.15)

card(s, 0.68, 5.96, 11.97, 0.92, fill=BLUE_SOFT, line=None, radius=0.10)
shape(s, MSO_SHAPE.RECTANGLE, 0.68, 6.12, 0.06, 0.6, fill=BLUE, line=None)
text(s, 0.96, 6.12, 11.4, 0.6,
     [[("Правило: ", {"bold": True, "color": BLUE}), ("настройки выбираются только по val, контрольный интервал используется однократно, ", {"color": INK}),
       ("а все модели сравниваются на одних и тех же 222 точках.", {"bold": True, "color": INK})]], size=10.6, anchor=MSO_ANCHOR.MIDDLE)
notes(s, "Отдельно хочу остановиться на методике проверки. Данные — это ряд по глубине, соседние метры сильно "
         "коррелируют: корреляция давления 0,95, момента 0,86. Если перемешать метры случайно, модель просто "
         "интерполирует между соседями, и R² получается 0,95–0,99. Поэтому я делю скважину на три сплошных "
         "интервала: обучение, val и test. Первые 40 метров test исключаются, чтобы все модели сравнивались "
         "на одинаковых 222 точках. Настройки выбираются только по val, test открывается один раз. "
         "Перебрано 611 конфигураций, почти 2000 обучений, различия проверены тестом Диболда–Мариано с поправкой Холма.")

# =====================================================================
# 8. RESULTS / COMPARISON
# =====================================================================
s = new_slide()
add_header(s, "07 · Результаты", "Момент: значимый выигрыш. Давление: предел данных",
           "Контрольный интервал 5190–5411 м · 222 точки · средние по ансамблю 10 запусков · источник final_test.csv", page=8)

# left M
text(s, 0.68, 1.58, 5.8, 0.28, "Крутящий момент на роторе M, кН·м", size=13, color=INK, bold=True)
pill(s, 0.68, 1.90, 2.55, 0.28, "−23 % к Ridge · p < 0,001", bg=ORANGE_SOFT, fg=ORANGE, size=9)
add_picture_fit(s, ASSETS / "chart_mae_m.png", 0.55, 2.22, w=5.95)
card(s, 0.68, 5.85, 5.87, 0.98, fill=ORANGE_SOFT, line=None, radius=0.10)
text(s, 0.92, 5.98, 5.4, 0.74,
     [[("CNN объясняет 66 % колебаний приращения ", {"bold": True, "color": RGBColor(0x7C, 0x2D, 0x12)}),
       ("против 45 % у Ridge; на резких скачках ошибка 0,39 против 0,55 кН·м.", {"color": RGBColor(0x7C, 0x2D, 0x12)})]],
     size=9.8, line_spacing=1.15, anchor=MSO_ANCHOR.MIDDLE)

# right P
text(s, 6.78, 1.58, 5.8, 0.28, "Давление нагнетания P, атм", size=13, color=INK, bold=True)
pill(s, 6.78, 1.90, 2.45, 0.28, "различия незначимы", bg=SOFT, fg=MUTED, size=9)
add_picture_fit(s, ASSETS / "chart_mae_p.png", 6.65, 2.22, w=5.95)
card(s, 6.78, 5.85, 5.87, 0.98, fill=BLUE_SOFT, line=None, radius=0.10)
text(s, 7.02, 5.98, 5.4, 0.74,
     [[("Модель воспроизводит инерцию давления, но не пометровые скачки: ", {"bold": True, "color": RGBColor(0x1E, 0x3A, 0x8A)}),
       ("нужны данные о подаче насосов и гидравлике.", {"color": RGBColor(0x1E, 0x3A, 0x8A)})]],
     size=9.8, line_spacing=1.15, anchor=MSO_ANCHOR.MIDDLE)
notes(s, "Вот главный результат сравнения. Слева момент: CNN с MAE 0,224 кН·м значимо лучше Ridge с 0,290 — "
         "это снижение ошибки на 23 процента, p меньше 0,001. CNN объясняет 66 процентов колебаний приращения "
         "момента против 45 процентов у линейной модели. Справа давление: CNN 1,324 против Ridge 1,367, "
         "но это различие статистически незначимо. Причина физическая: давление определяется подачей насосов "
         "и гидравликой, а таких данных в выборке нет. Усложнять модель дальше бессмысленно без новых измерений.")

# =====================================================================
# 9. STREAM SCENARIO
# =====================================================================
s = new_slide()
add_header(s, "08 · Потоковый сценарий", "222 сообщения → 444 прогноза без ручного труда",
           "Сквозной сценарий проверен в Docker Compose: эмулятор → MQTT → worker → PostgreSQL → RabbitMQ → consumer", page=9)

flow = [
    ("Эмулятор", "simulator.py", "222 сообщения\n5190–5411 м", BLUE, BLUE_SOFT),
    ("MQTT", "Mosquitto", "топик\n…/telemetry · QoS 1", CYAN, RGBColor(0xEC, 0xFE, 0xFF)),
    ("Worker", "worker.py", "валидация\n→ UPSERT → событие", NAVY, RGBColor(0xE8, 0xEE, 0xF6)),
    ("PostgreSQL", "7 таблиц", "история 5150..t\n2 000 строк", GREEN, GREEN_SOFT),
    ("RabbitMQ", "predict.requests", "очередь заданий\nи результатов", ORANGE, ORANGE_SOFT),
    ("Predictor", "consumer + CNN", "feature window\nансамбль → прогноз", PURPLE, RGBColor(0xF5, 0xF3, 0xFF)),
]
fx, fw, fgap, fy, fh = 0.68, 1.83, 0.22, 1.62, 1.46
for i, (head, sub, lines, col, soft) in enumerate(flow):
    x = fx + i * (fw + fgap)
    card(s, x, fy, fw, fh, fill=WHITE, line=LINE, radius=0.08)
    shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, x + 0.16, fy + 0.16, 0.36, 0.34, fill=soft, line=None, radius=0.25)
    text(s, x + 0.16, fy + 0.215, 0.36, 0.22, f"0{i + 1}", size=8.4, color=col, bold=True, align=PP_ALIGN.CENTER)
    text(s, x + 0.16, fy + 0.60, fw - 0.22, 0.26, head, size=12.5, color=INK, bold=True)
    text(s, x + 0.16, fy + 0.86, fw - 0.22, 0.22, sub, size=8.5, color=col, bold=True)
    text(s, x + 0.16, fy + 1.10, fw - 0.22, 0.34, lines, size=8.2, color=MUTED, line_spacing=1.05)
    if i < 5:
        arrow(s, x + fw + 0.015, fy + 0.62, w=0.18, h=0.16, color=RGBColor(0x94, 0xA3, 0xB8))

# KPI tiles
kpis = [
    ("222", "сообщения приняты worker", "все 222 · ~3,8 мс на сообщение", BLUE),
    ("444", "прогноза сохранено в БД", "222 глубины × 2 модели", ORANGE),
    ("222", "события в predict.results", "очередь RabbitMQ", CYAN),
    ("11,3 мс", "средний инференс точки", "p95 — 14,3 мс · CPU", GREEN),
]
kx, kw, kgap = 0.68, 2.90, 0.15
for i, (big, lab, sub, col) in enumerate(kpis):
    x = kx + i * (kw + kgap)
    card(s, x, 3.38, kw, 1.22, fill=CARD, line=LINE)
    shape(s, MSO_SHAPE.RECTANGLE, x + 0.18, 3.56, 0.06, 0.78, fill=col, line=None)
    text(s, x + 0.38, 3.55, 1.6, 0.45, big, size=22, color=INK, bold=True)
    text(s, x + 0.38, 4.02, kw - 0.52, 0.22, lab, size=9.3, color=INK, bold=True)
    text(s, x + 0.38, 4.24, kw - 0.52, 0.22, sub, size=8.4, color=MUTED)

# bottom left: what is checked
card(s, 0.68, 4.86, 7.20, 1.95, fill=WHITE, line=LINE)
text(s, 0.94, 5.04, 6.6, 0.26, "Что гарантирует контур", size=12, color=INK, bold=True)
bullets(s, 0.94, 5.40, 6.7, 1.3, [
    [("Идемпотентность: ", {"bold": True, "color": INK}), ("повторный запуск и повтор сообщения не создают дублей (UPSERT)", {"color": MUTED})],
    [("Валидация: ", {"bold": True, "color": INK}), ("диапазоны, целочисленный шаг 1 м, справочник пород, отклонение плохих сообщений", {"color": MUTED})],
    [("Устойчивость: ", {"bold": True, "color": INK}), ("durable-очереди, QoS 1, health-check, переподключение сервисов", {"color": MUTED})],
], size=9.8, bullet_color=ORANGE, space_after=5, line_spacing=1.08)

# bottom right: command card
card(s, 8.06, 4.86, 4.59, 1.95, fill=NAVY, line=None)
text(s, 8.32, 5.04, 4.0, 0.24, "ОДНА КОМАНДА ЗАПУСКА", size=8.8, color=PALE_BLUE, bold=True)
text(s, 8.32, 5.38, 4.1, 0.62, "docker compose up -d --build\ndocker compose run --rm simulator", size=10.2,
     color=WHITE, font=MONO, line_spacing=1.45)
text(s, 8.32, 6.24, 4.1, 0.40, "9 сервисов · панель :8501 · API :8000 · RabbitMQ UI :15672", size=8.8, color=MUTED_LIGHT)
notes(s, "Теперь как это работает в динамике. Эмулятор публикует 222 пометровых сообщения в MQTT. Worker валидирует "
         "каждое сообщение, делает UPSERT в PostgreSQL и ставит задание в RabbitMQ. Consumer читает историю, строит "
         "окно признаков, запускает ансамбль и сохраняет прогнозы. В результате — 444 прогноза и 222 события. "
         "Средний инференс точки — 11,3 миллисекунды на CPU, пакетный расчёт 222 глубин — 2,5 секунды. "
         "Повторный запуск не создаёт дублей — проверено тестами.")

# =====================================================================
# 10. WEB PANEL
# =====================================================================
s = new_slide()
add_header(s, "09 · Интерфейс", "DrillingForecast: вся модель — на одном экране", page=10, footer=False)

# framed screenshot
shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, 0.70, 1.54, 4.98, 5.77, fill=RGBColor(0xDD, 0xE5, 0xEF), line=None, radius=0.045)
add_picture_fit(s, ASSETS / "screen_overview_rounded.png", 0.62, 1.45, w=4.95)

features = [
    ("01", "Обзор", "KPI по P и M, интерактивный график с dataZoom, ошибка по глубине, сравнение моделей.", BLUE),
    ("02", "Прогноз и факт", "Таблица с сортировкой и экспортом CSV, расчёт прогноза на произвольной глубине.", ORANGE),
    ("03", "Качество моделей", "Исследовательский рейтинг из final_test.csv и онлайн-метрики по сохранённым прогнозам.", CYAN),
    ("04", "Аномалии", "Настраиваемые пороги |ΔM| и |ΔP|, статистика и журнал отклонений виртуального датчика.", RED),
    ("05", "Данные ГТИ", "Все 1 974 точки: поиск, фильтры по породе и флагу, сортировка, экспорт набора.", GREEN),
    ("06", "О системе", "Архитектура, конвейер, список API-эндпоинтов и состояние сервисов.", PURPLE),
]
fx = 5.92
for i, (num, head, body, col) in enumerate(features):
    y = 1.48 + i * 0.80
    text(s, fx, y + 0.02, 0.45, 0.24, num, size=9.5, color=col, bold=True)
    text(s, fx + 0.50, y - 0.01, 2.3, 0.26, head, size=11.8, color=INK, bold=True)
    text(s, fx + 0.50, y + 0.26, 6.25, 0.40, body, size=9.7, color=MUTED, line_spacing=1.12)
    if i < 5:
        shape(s, MSO_SHAPE.RECTANGLE, fx + 0.50, y + 0.72, 6.1, 0.008, fill=LINE, line=None)

# tech chips
chips = ["React", "TypeScript", "ECharts", "FastAPI BFF", "nginx", "Docker"]
cx = 5.92
for c in chips:
    w = 0.28 + len(c) * 0.085
    pill(s, cx, 6.48, w, 0.32, c, bg=SOFT, fg=RGBColor(0x33, 0x41, 0x55), size=8.8, line=LINE)
    cx += w + 0.10
text(s, 5.92, 6.94, 6.7, 0.24, "Веб-панель DrillingForecast · nginx проксирует /api/* и /predict на FastAPI", size=8.6, color=MUTED)
notes(s, "Интерфейс я переписал полностью: вместо Streamlit — собственное приложение на React, TypeScript и ECharts. "
         "Слева на слайде — страница «Обзор»: KPI, график факт-прогноз, ошибка по глубине, модели и последние отклонения. "
         "Всего шесть разделов: обзор, прогноз и факт, качество моделей, аномалии, данные ГТИ и информация о системе. "
         "Есть расчёт прогноза на произвольной глубине, экспорт CSV, фильтры и сортировки. Nginx раздаёт статику "
         "и проксирует API на FastAPI.")

# =====================================================================
# 11. ANOMALIES
# =====================================================================
s = new_slide()
add_header(s, "10 · Виртуальный датчик", "Расхождение с прогнозом — сигнал для инженера", page=11, footer=False)

shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, 0.70, 1.54, 6.18, 5.71, fill=RGBColor(0xDD, 0xE5, 0xEF), line=None, radius=0.045)
add_picture_fit(s, ASSETS / "screen_anomalies_rounded.png", 0.62, 1.45, w=6.15)

ax = 7.10
text(s, ax, 1.50, 5.5, 0.28, "Порог — не догма: он настраивается", size=12.5, color=INK, bold=True)
text(s, ax, 1.84, 5.5, 0.5,
     "Модель предсказывает ожидаемое значение на метре. Если факт расходится с прогнозом — это повод проверить породу, долото или датчик.",
     size=9.8, color=MUTED, line_spacing=1.15)

an_stats = [("222", "проверено прогнозов", BLUE), ("16", "отклонений · 7,2 %", RED),
            ("43", "внимание · 60–100 % порога", RGBColor(0xB4, 0x53, 0x09)), ("163", "норма", GREEN)]
for i, (big, lab, col) in enumerate(an_stats):
    x = ax + (i % 2) * 2.80
    y = 2.48 + (i // 2) * 1.05
    card(s, x, y, 2.65, 0.92, fill=CARD, line=LINE)
    text(s, x + 0.18, y + 0.14, 1.25, 0.42, big, size=22, color=col, bold=True)
    text(s, x + 0.18, y + 0.58, 2.35, 0.24, lab, size=8.8, color=MUTED)

card(s, ax, 4.66, 5.55, 1.12, fill=ORANGE_SOFT, line=None, radius=0.10)
text(s, ax + 0.22, 4.80, 5.15, 0.86,
     [[("Пороги: ", {"bold": True, "color": RGBColor(0x7C, 0x2D, 0x12)}),
       ("|ΔM| > 0,5 кН·м → отклонение, > 0,3 кН·м → внимание.\n", {"color": RGBColor(0x7C, 0x2D, 0x12)}),
       ("|ΔP| > 3 атм → отклонение; пороги меняются в UI и API.", {"color": RGBColor(0x7C, 0x2D, 0x12)})]],
     size=9.5, line_spacing=1.3)

card(s, ax, 5.94, 5.55, 1.28, fill=WHITE, line=LINE)
text(s, ax + 0.22, 6.08, 5.1, 0.26, "Крупнейшие расхождения момента", size=10.5, color=INK, bold=True)
text(s, ax + 0.22, 6.38, 5.15, 0.74,
     [[("5217 м  ", {"bold": True, "color": RED}), ("+1,50 кН·м", {"color": INK}),
       ("   ·   5266 м  ", {"bold": True, "color": RED}), ("+1,47", {"color": INK}),
       ("   ·   5365 м  ", {"bold": True, "color": RED}), ("+0,99", {"color": INK}),
       ("\nПровалы момента, часть — без падения ROP: повод проверить долото или датчик.", {"color": MUTED})]],
     size=9.4, line_spacing=1.35)
notes(s, "Отдельная страница — аномалии, то есть виртуальный датчик. Модель прогнозирует ожидаемый момент и давление, "
         "и если фактическое значение расходится с прогнозом больше порога, это сигнал. На контрольном интервале "
         "из 222 прогнозов по моменту 16 отклонений, 43 — внимание, 163 — норма. Самые крупные расхождения — "
         "глубины 5217, 5266 и 5365 метров. Часть из них совпадает с падением механической скорости, часть — нет. "
         "Именно такие необъяснённые расхождения интересны технологу. Пороги настраиваются.")

# =====================================================================
# 12. INTEGRATION INTO DRILLINGMONITORAPI
# =====================================================================
s = new_slide()
add_header(s, "11 · Встраивание в существующую систему", "864 строки — и в мониторинге появляются нейросети",
           "Учебное приложение DrillingMonitorApi (ASP.NET Core + Angular) уже показывало прогнозы 7 классических моделей", page=12)

# left big statement
card(s, 0.68, 1.62, 5.55, 2.20, fill=NAVY, line=None, radius=0.07)
text(s, 0.96, 1.84, 5.0, 0.24, "БЫЛО → СТАЛО", size=9, color=PALE_BLUE, bold=True)
text(s, 0.96, 2.14, 5.1, 0.62, [[("3 888", {"size": 34, "bold": True, "color": WHITE}), (" строк = 9 моделей × 432 точки", {"size": 11.5, "color": LIGHT_TEXT})]], size=34)
text(s, 0.96, 2.92, 5.0, 0.72,
     [[("+864 строки: ", {"bold": True, "color": RGBColor(0xFD, 0xBA, 0x74)}), ("CNN и MT-TCN\n", {"color": WHITE}),
       ("Клиентский код не менялся — список моделей строится по данным БД", {"color": MUTED_LIGHT})]], size=10, line_spacing=1.3)

card(s, 0.68, 4.02, 5.55, 1.80, fill=WHITE, line=LINE)
text(s, 0.94, 4.20, 5.0, 0.26, "Как это сделано", size=11.5, color=INK, bold=True)
bullets(s, 0.94, 4.52, 5.05, 1.25, [
    [("Скрипт ", {"color": MUTED}), ("export_champion_forecasts.py", {"bold": True, "color": INK, "font": MONO, "size": 9}),
     (" усредняет 10 seed-запусков победителей", {"color": MUTED})],
    [("Обновлённый ", {"color": MUTED}), ("forecasts.csv", {"bold": True, "color": INK, "font": MONO, "size": 9}),
     (" передаётся в ", {"color": MUTED}), ("monitor_integration/", {"bold": True, "color": INK, "font": MONO, "size": 9}),
     (" — репозиторий другого проекта не тронут", {"color": MUTED})],
    [("Проверено локально: ", {"bold": True, "color": INK}), ("сборка без ошибок, API возвращает 9 моделей, метрики CNN совпадают со статьёй", {"color": MUTED})],
], size=9.3, bullet_color=BLUE, space_after=4, line_spacing=1.06)

# right: API table mock
card(s, 6.48, 1.62, 6.17, 4.20, fill=CARD, line=LINE)
text(s, 6.74, 1.82, 5.6, 0.26, "GET /api/reports/models/quality?from=5190&to=5411", size=10.2, color=BLUE, font=MONO, bold=True)
text(s, 6.74, 2.10, 5.6, 0.24, "Ответ API: качество моделей на контрольном интервале", size=9.3, color=MUTED)

# table
tx, ty = 6.74, 2.52
col_x = [6.74, 8.10, 9.82, 11.34]
headers = ["Модель", "M: MAE / R²", "P: MAE / R²", ""]
for hx, ht in zip(col_x, headers[:3]):
    text(s, hx, ty, 2.0, 0.22, ht, size=8.8, color=MUTED, bold=True)
shape(s, MSO_SHAPE.RECTANGLE, tx, ty + 0.28, 5.66, 0.012, fill=LINE, line=None)
table_rows = [
    ("CNN", "0,224 / 0,608", "1,324 / 0,739", "лучшая по M", ORANGE, ORANGE_SOFT),
    ("MT-TCN", "0,241 / 0,530", "1,406 / 0,696", "чемпион по val", BLUE, BLUE_SOFT),
    ("XGBoost", "0,250 / 0,508", "1,475 / 0,678", "—", MUTED, None),
    ("Ridge", "0,290 / 0,368", "1,367 / 0,723", "baseline", MUTED, None),
    ("Naive", "0,321 / −0,155", "1,543 / 0,647", "—", MUTED, None),
]
for i, (name, mval, pval, tag, col, soft) in enumerate(table_rows):
    ry = ty + 0.42 + i * 0.50
    if soft:
        card(s, tx - 0.08, ry - 0.06, 5.82, 0.42, fill=soft, line=None, radius=0.12)
    text(s, col_x[0], ry, 1.4, 0.26, name, size=10.5, color=col if soft else INK, bold=True)
    text(s, col_x[1], ry, 1.7, 0.26, mval, size=10.2, color=INK, font=MONO)
    text(s, col_x[2], ry, 1.6, 0.26, pval, size=10.2, color=INK, font=MONO)
    if tag != "—":
        text(s, 11.60, ry + 0.01, 0.85, 0.22, tag, size=7.2, color=col, bold=True)

text(s, 6.74, 5.34, 5.66, 0.42,
     [[("Метрики CNN в API: ", {"bold": True, "color": INK}),
       ("M — MAE 0,224 / R² 0,608 / ΔR² 0,66;  P — MAE 1,324 / R² 0,739 / ΔR² 0,26.", {"color": MUTED})]],
     size=9.4, line_spacing=1.2)

# bottom strip
card(s, 0.68, 6.02, 11.97, 0.86, fill=BLUE_SOFT, line=None, radius=0.10)
text(s, 0.94, 6.14, 11.4, 0.6,
     [[("Интеграция на уровне данных: ", {"bold": True, "color": BLUE}),
       ("существующий формат CSV и схема БД приняли новые модели без изменения фронтенда. ", {"color": INK}),
       ("Файл лежит в monitor_integration/ отдельно от чужого репозитория.", {"color": MUTED})]],
     size=10.2, anchor=MSO_ANCHOR.MIDDLE)
notes(s, "Отдельная часть работы — встраивание в существующее учебное приложение DrillingMonitorApi. Там уже были "
         "прогнозы семи классических моделей, а нейросетей не было. Я усреднил прогнозы победителей по 10 seed-запускам "
         "и добавил 864 строки для моделей CNN и MT-TCN. Всего стало 3888 строк, девять моделей. Клиентский код "
         "менять не пришлось: список моделей строится по базе. Проверил локально: API возвращает девять моделей, "
         "а метрики CNN совпадают со статьёй. Сам репозиторий DrillingMonitorApi не менял — файл передан отдельно.")

# =====================================================================
# 13. LIMITATIONS / FUTURE
# =====================================================================
s = new_slide()
add_header(s, "12 · Честные границы", "Что модель пока не умеет и куда двигаться дальше", page=13)

# left limitations
card(s, 0.68, 1.55, 5.87, 4.45, fill=WHITE, line=LINE)
shape(s, MSO_SHAPE.RECTANGLE, 0.68, 1.75, 0.06, 0.52, fill=RED, line=None)
text(s, 0.94, 1.74, 5.2, 0.3, "Ограничения", size=14, color=INK, bold=True)
text(s, 0.94, 2.08, 5.2, 0.24, "что важно понимать до внедрения", size=9.4, color=MUTED)
lims = [
    ("Одна скважина и один контрольный интервал", "222 точки; переносимость на другие скважины не проверялась"),
    ("Нет ключевых режимных данных", "подача насосов, нагрузка на долото, частота вращения, вес на крюке"),
    ("Горизонт 1 м в контуре", "другие горизонты исследования в сервис не перенесены"),
    ("Шлам привязан к глубине без поправки", "запаздывание выноса шлама не учитывалось"),
    ("Часть различий незначима", "после поправки Холма; доверительные интервалы широкие"),
]
for i, (head, body) in enumerate(lims):
    y = 2.52 + i * 0.66
    circle_num(s, 0.94, y + 0.02, 0.26, str(i + 1), bg=RED_SOFT, fg=RED, size=8.5)
    text(s, 1.34, y - 0.02, 4.95, 0.24, head, size=10.7, color=INK, bold=True)
    text(s, 1.34, y + 0.23, 4.95, 0.24, body, size=9.2, color=MUTED)

# right directions
card(s, 6.78, 1.55, 5.87, 4.45, fill=WHITE, line=LINE)
shape(s, MSO_SHAPE.RECTANGLE, 6.78, 1.75, 0.06, 0.52, fill=BLUE, line=None)
text(s, 7.04, 1.74, 5.2, 0.3, "Направления развития", size=14, color=INK, bold=True)
text(s, 7.04, 2.08, 5.2, 0.24, "что даст наибольший эффект", size=9.4, color=MUTED)
dirs = [
    ("Скользящая блочная проверка", "и проверка на других скважинах куста"),
    ("Многогоризонтный прогноз", "перенос вариантов на несколько метров вперёд + CNN и TCN"),
    ("Данные о насосах и нагрузке", "через OPC UA / SCADA — прежде всего для давления"),
    ("Адаптер WITSML", "обмен с буровыми станциями и корпоративными системами"),
    ("Промышленный контур", "TLS, RBAC, аудит, мониторинг дрейфа и дообучение"),
]
for i, (head, body) in enumerate(dirs):
    y = 2.52 + i * 0.66
    circle_num(s, 7.04, y + 0.02, 0.26, "→", bg=BLUE_SOFT, fg=BLUE, size=8.5)
    text(s, 7.44, y - 0.02, 4.95, 0.24, head, size=10.7, color=INK, bold=True)
    text(s, 7.44, y + 0.23, 4.95, 0.24, body, size=9.2, color=MUTED)

card(s, 0.68, 6.18, 11.97, 0.68, fill=NAVY, line=None, radius=0.10)
text(s, 0.94, 6.27, 11.4, 0.5,
     [[("Главный вывод: ", {"bold": True, "color": RGBColor(0xFD, 0xBA, 0x74)}),
       ("сложная модель оправдана там, где есть физика и данные. Для давления сначала нужны измерения, а не ещё один слой сети.", {"color": LIGHT_TEXT})]],
     size=10.6, anchor=MSO_ANCHOR.MIDDLE)
notes(s, "Важно честно обозначить границы. Всё исследование — на одной скважине и одном контрольном интервале. "
         "В данных нет подачи насосов, нагрузки на долото, частоты вращения — параметров, которые сильнее всего "
         "определяют давление и момент. В интеграционном контуре горизонт — один метр; другие горизонты из "
         "исследовательской части в сервис не переносились, запаздывание шлама не учитывалось. Что делать дальше: "
         "скользящая проверка на других скважинах, перенос многогоризонтных вариантов в контур, подключение данных "
         "о насосах через OPC UA, адаптер WITSML и промышленная безопасность.")

# =====================================================================
# 14. CONCLUSIONS
# =====================================================================
s = new_slide()
add_header(s, "13 · Выводы", "Что сделано в работе", page=14)

concl = [
    ("01", "Данные", "Каноническая схема из 7 таблиц и ETL: 1 974 точки ГТИ, 397 интервалов шлама, 82 метрики. Шесть неоднородностей устранены.", BLUE, BLUE_SOFT),
    ("02", "Модель", "Ансамбли CNN-P и CNN-M по 10 сетей. Момент: MAE 0,224 кН·м, R² 0,61, −23 % к Ridge. Давление: R² 0,74, но выигрыш незначим.", ORANGE, ORANGE_SOFT),
    ("03", "Интеграция", "MQTT + RabbitMQ + PostgreSQL + FastAPI + Docker Compose: 9 сервисов, 222 сообщения → 444 прогноза, 11,3 мс на точку.", GREEN, GREEN_SOFT),
    ("04", "Интерфейс", "Веб-панель DrillingForecast: обзор, графики, качество, аномалии, данные ГТИ. Прогнозы CNN и MT-TCN встроены в DrillingMonitorApi.", PURPLE, RGBColor(0xF5, 0xF3, 0xFF)),
]
for i, (num, head, body, col, soft) in enumerate(concl):
    x = 0.68 + (i % 2) * 6.10
    y = 1.55 + (i // 2) * 2.05
    card(s, x, y, 5.87, 1.86, fill=WHITE, line=LINE)
    shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, x + 0.22, y + 0.20, 0.46, 0.46, fill=soft, line=None, radius=0.22)
    text(s, x + 0.22, y + 0.31, 0.46, 0.24, num, size=9.2, color=col, bold=True, align=PP_ALIGN.CENTER)
    text(s, x + 0.86, y + 0.24, 4.6, 0.32, head, size=15, color=INK, bold=True)
    text(s, x + 0.86, y + 0.68, 4.75, 1.0, body, size=10.1, color=MUTED, line_spacing=1.18)

# bottom metric band
card(s, 0.68, 5.86, 11.97, 0.96, fill=NAVY, line=None, radius=0.09)
metrics = [("0,739", "R² давления P"), ("0,613", "R² момента M"), ("15", "автотестов pytest"), ("1 команда", "запуск всего контура")]
for i, (big, lab) in enumerate(metrics):
    x = 0.96 + i * 2.96
    text(s, x, 6.02, 1.65, 0.38, big, size=20, color=WHITE, bold=True)
    text(s, x, 6.42, 2.5, 0.22, lab, size=8.8, color=MUTED_LIGHT)
    if i < 3:
        shape(s, MSO_SHAPE.RECTANGLE, x + 2.66, 6.02, 0.01, 0.58, fill=RGBColor(0x2A, 0x3D, 0x55), line=None)
notes(s, "Подведу итог. Сделано четыре вещи. Первое — каноническая модель данных и ETL, которые собирают два разных источника "
         "в семь таблиц. Второе — ансамблевая модель, которая по моменту значимо превосходит линейную, а по давлению "
         "честно показывает предел данных. Третье — работающий интеграционный контур из девяти сервисов с MQTT, "
         "RabbitMQ, PostgreSQL и FastAPI. Четвёртое — веб-панель и встраивание прогнозов в существующий мониторинг. "
         "Всё воспроизводится одной командой и покрыто пятнадцатью тестами.")

# =====================================================================
# 15. FINAL
# =====================================================================
s = new_slide(NAVY)
for i in range(1, 26):
    shape(s, MSO_SHAPE.RECTANGLE, i * 0.52, 0, 0.008, 7.5, fill=NAVY_2, line=None)
for j in range(1, 14):
    shape(s, MSO_SHAPE.RECTANGLE, 0, j * 0.55, 13.333, 0.008, fill=NAVY_2, line=None)
shape(s, MSO_SHAPE.OVAL, 8.2, 2.3, 6.8, 6.8, fill=RGBColor(0x12, 0x30, 0x58), line=None)
add_picture_fit(s, ASSETS / "cover_profile.png", 7.10, 4.30, w=6.9)

shape(s, MSO_SHAPE.RECTANGLE, 0.74, 2.05, 0.95, 0.055, fill=ORANGE, line=None)
text(s, 0.74, 1.55, 6.0, 0.24, "DrillingForecast · Курсовая работа", size=10, color=PALE_BLUE, bold=True)
text(s, 0.70, 2.28, 8.0, 0.9, "Спасибо за внимание", size=44, color=WHITE, bold=True)
text(s, 0.74, 3.28, 7.0, 0.35, "Готов ответить на вопросы", size=17, color=LIGHT_TEXT)

links = [
    ("Репозиторий", "github.com/pomadoro90/DrillingForecastCoursework"),
    ("Демо-панель", "localhost:8501 · Swagger: localhost:8501/docs"),
    ("Отчёт", "coursework/docs/Курсовая_работа.docx"),
]
for i, (head, body) in enumerate(links):
    y = 4.20 + i * 0.62
    text(s, 0.74, y, 1.4, 0.24, head.upper(), size=8.5, color=MUTED_LIGHT, bold=True)
    text(s, 2.18, y - 0.03, 6.5, 0.28, body, size=10.2, color=WHITE, font=MONO if i < 2 else BODY)

shape(s, MSO_SHAPE.RECTANGLE, 0.74, 6.48, 11.9, 0.01, fill=RGBColor(0x2A, 0x3D, 0x55), line=None)
text(s, 0.74, 6.62, 6.0, 0.24, "Скважина 78929ГБ · Приобское месторождение · 2026", size=9, color=MUTED_LIGHT)
text(s, 9.2, 6.62, 3.45, 0.24, "[ФИО студента] · группа [номер группы]", size=9, color=MUTED_LIGHT, align=PP_ALIGN.RIGHT)
notes(s, "Спасибо за внимание. Готов ответить на вопросы. Репозиторий и отчёт доступны по ссылкам; демонстрация "
         "поднимается одной командой docker compose.")

# ---------- Save ----------
prs.core_properties.title = "Интегрированная компьютерная модель прогнозирования режимных параметров бурения"
prs.core_properties.subject = "Курсовая работа · Проектирование АСУ. Интегрированные системы"
prs.core_properties.author = "DrillingForecast"
prs.save(OUT_PPTX)
print("saved", OUT_PPTX, "slides:", len(prs.slides))
