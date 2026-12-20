"""
TimeSuite v4 — personal time desk for Windows.
Today dashboard · world clock + weather · timers & alarms · focus sessions ·
weekly timetable · sticky notes. Data autosaves to ~/.timesuite/data.json.
"""
import sys
import os
import json
import math
import uuid
import threading
import time as _time
from datetime import datetime, timedelta, date
from zoneinfo import ZoneInfo
import urllib.request
import urllib.parse

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QFrame, QLabel, QPushButton, QLineEdit,
    QTextEdit, QSpinBox, QTimeEdit, QComboBox, QCheckBox, QProgressBar,
    QScrollArea, QTabBar, QStackedWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QFormLayout, QDialog, QMenu, QMessageBox, QFileDialog, QInputDialog,
    QListWidget, QListWidgetItem, QSystemTrayIcon, QSizePolicy,
)
from PySide6.QtCore import (
    Qt, QTimer, QObject, Signal, QThread, QLockFile, QTime, QPoint,
    QRectF, QPointF,
)
from PySide6.QtGui import (
    QPainter, QPen, QBrush, QColor, QFont, QIcon, QPixmap, QRadialGradient,
    QAction, QShortcut, QKeySequence, QCursor,
)

APP_NAME = "TimeSuite"
APP_VERSION = "4.0"
WIN_W, WIN_H = 1120, 740
DATA_DIR = os.path.join(os.path.expanduser("~"), ".timesuite")
DATA = os.path.join(DATA_DIR, "data.json")
LEGACY_DATA = os.path.join(os.path.expanduser("~"), "timesuite3.json")

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
DAYS_SHORT = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

WORLD_ZONES = [
    ("New York", "America/New_York"), ("Los Angeles", "America/Los_Angeles"),
    ("Toronto", "America/Toronto"), ("São Paulo", "America/Sao_Paulo"),
    ("London", "Europe/London"), ("Paris", "Europe/Paris"),
    ("Berlin", "Europe/Berlin"), ("Moscow", "Europe/Moscow"),
    ("Dubai", "Asia/Dubai"), ("Kathmandu", "Asia/Kathmandu"),
    ("Singapore", "Asia/Singapore"), ("Tokyo", "Asia/Tokyo"),
    ("Sydney", "Australia/Sydney"), ("Auckland", "Pacific/Auckland"),
]
DEFAULT_ZONES = ["America/New_York", "Europe/London", "Asia/Kathmandu", "Asia/Tokyo",
                 "Australia/Sydney", "America/Los_Angeles"]

WMO_CODES = {0: "Clear", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
             45: "Fog", 48: "Rime fog", 51: "Light drizzle", 53: "Drizzle",
             55: "Heavy drizzle", 56: "Freezing drizzle", 57: "Freezing drizzle",
             61: "Light rain", 63: "Rain", 65: "Heavy rain", 66: "Freezing rain",
             67: "Freezing rain", 71: "Light snow", 73: "Snow", 75: "Heavy snow",
             77: "Snow grains", 80: "Light showers", 81: "Rain showers",
             82: "Heavy showers", 85: "Snow showers", 86: "Snow showers",
             95: "Thunderstorm", 96: "Thunderstorm, hail", 99: "Thunderstorm, hail"}
WMO_SYM = {0: "☀", 1: "☀", 2: "⛅", 3: "☁", 45: "≋", 48: "≋",
           51: "🌦", 53: "🌦", 55: "🌧", 56: "🌧", 57: "🌧",
           61: "🌧", 63: "🌧", 65: "🌧", 66: "🌧", 67: "🌧",
           71: "❄", 73: "❄", 75: "❄", 77: "❄", 80: "🌦", 81: "🌧",
           82: "🌧", 85: "❄", 86: "❄", 95: "⚡", 96: "⚡", 99: "⚡"}

SUBJ_COLS = ["#5B8DEF", "#3BA776", "#D99A2B", "#E5534B",
             "#9B7EDE", "#3AA6B9", "#DB6B9E", "#E07B39"]
NOTE_COLS = ["#E8C65A", "#7BC8A4", "#7FB0E8", "#EB8A80",
             "#B69BDD", "#EFA15C", "#6FC3D8", "#E89BB8"]


def new_id():
    return uuid.uuid4().hex[:10]


def hm_to_min(hm):
    try:
        h, m = str(hm).split(":")
        return int(h) * 60 + int(m)
    except Exception:
        return 0


def min_to_hm(mn):
    mn = int(mn) % (24 * 60)
    return f"{mn // 60:02d}:{mn % 60:02d}"


def fmt_hm(mins, hour24=True):
    h, m = divmod(int(mins) % (24 * 60), 60)
    if hour24:
        return f"{h:02d}:{m:02d}"
    suf = "AM" if h < 12 else "PM"
    return f"{h % 12 or 12}:{m:02d} {suf}"


def fmt_hms(dt, hour24=True):
    if hour24:
        return dt.strftime("%H:%M:%S")
    return dt.strftime("%I:%M:%S").lstrip("0") + dt.strftime(" %p")


def fmt_duration(secs):
    secs = int(abs(secs))
    if secs >= 86400:
        d, rem = divmod(secs, 86400)
        h = rem // 3600
        return f"{d} d {h} h" if h else f"{d} d"
    if secs < 60:
        return f"{secs} sec"
    if secs < 3600:
        m, s = divmod(secs, 60)
        return f"{m} min" if s == 0 else f"{m} min {s} sec"
    h, rem = divmod(secs, 3600)
    m = rem // 60
    return f"{h} h {m} min" if m else f"{h} h"


def fmt_hms_secs(secs):
    secs = max(0, int(secs))
    h, rem = divmod(secs, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def fmt_ms(ms):
    ms = int(ms)
    m, rem = divmod(ms, 60000)
    s, msec = divmod(rem, 1000)
    return f"{m:02d}:{s:02d}.{msec:03d}"


def hex_rgba(h, a=255):
    h = h.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"rgba({r},{g},{b},{a/255:.2f})"


def qcol(h, a=255):
    h = h.lstrip("#")
    return QColor(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


# ═══════════════════════════════════════════════════════
#  STORE  — settings + data, autosaved, v3 migrated
# ═══════════════════════════════════════════════════════
def default_data():
    return {
        "version": 4,
        "settings": {
            "theme": "dark", "accent": "blue", "hour24": False,
            "show_seconds": True, "temp_unit": "C",
            "weather": {"name": "Kathmandu", "country": "Nepal",
                        "lat": 27.7172, "lon": 85.3240},
            "world_cities": list(DEFAULT_ZONES),
            "close_to_tray": True, "sound": True, "class_alerts": True,
            "mini_on_start": True, "focus_goal_min": 120,
            "tray_hint_shown": False,
        },
        "timetable": [], "notes": [], "alarms": [], "timers": [],
        "focus": {"history": {}, "sessions": 0, "tasks": [],
                  "custom": {"work": 40, "break": 10, "cycles": 3}},
        "minis": 1,
    }


class Store:
    def __init__(self, win):
        self.win = win
        self.data = default_data()
        self.migrated = False

    # -- load ------------------------------------------------
    def load(self):
        if os.path.exists(DATA):
            try:
                with open(DATA, encoding="utf-8") as f:
                    raw = json.load(f)
                base = default_data()
                base.update({k: raw.get(k, v) for k, v in base.items()})
                st = base["settings"]
                st.update(raw.get("settings", {}))
                base["focus"].update(raw.get("focus", {}))
                self.data = base
                return
            except Exception:
                pass
        if os.path.exists(LEGACY_DATA):
            try:
                with open(LEGACY_DATA, encoding="utf-8") as f:
                    old = json.load(f)
                d = self.data
                d["settings"]["theme"] = old.get("theme", "dark")
                for e in old.get("entries", []):
                    day = e.get("day", "Monday")
                    d["timetable"].append({
                        "id": new_id(), "subject": e.get("subject", "Class"),
                        "day": DAYS.index(day) if day in DAYS else 0,
                        "start": e.get("start", "08:00"), "end": e.get("end", "09:00"),
                        "teacher": e.get("teacher", ""), "room": "",
                        "color": e.get("color", SUBJ_COLS[0])})
                for n in old.get("notes", []):
                    d["notes"].append({
                        "id": new_id(), "text": n.get("text", ""),
                        "color": n.get("color", NOTE_COLS[0]),
                        "timestamp": n.get("timestamp", ""), "pinned": False,
                        "float": None})
                for a in old.get("alarms", []):
                    t = a.get("time", "07:00")
                    try:
                        parsed = datetime.strptime(t, "%I:%M %p")
                        t = parsed.strftime("%H:%M")
                    except Exception:
                        pass
                    d["alarms"].append({
                        "id": new_id(), "label": a.get("label", "Alarm"),
                        "time": t, "enabled": bool(a.get("active", True)),
                        "repeat": [0, 1, 2, 3, 4, 5, 6],
                        "last_fired": "", "snooze_until": 0})
                os.makedirs(DATA_DIR, exist_ok=True)
                with open(os.path.join(DATA_DIR, "timesuite3_backup.json"), "w",
                          encoding="utf-8") as f:
                    json.dump(old, f, indent=2)
                self.migrated = True
                self.save_now()
            except Exception:
                pass

    @property
    def S(self):
        return self.data["settings"]

    # -- save ------------------------------------------------
    def save_now(self):
        try:
            os.makedirs(DATA_DIR, exist_ok=True)
            tmp = DATA + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.data, f, indent=2, ensure_ascii=False)
            os.replace(tmp, DATA)
        except Exception:
            pass

    def save_soon(self):
        t = getattr(self.win, "_save_timer", None)
        if t is not None:
            t.start()

    # -- timetable helpers -----------------------------------
    def entries_for_day(self, day):
        return sorted((e for e in self.data["timetable"] if e["day"] == day),
                      key=lambda e: hm_to_min(e["start"]))

    def next_class(self, from_dt=None):
        """Return (entry, start_dt, state) — state 'now' or 'next', or (None,None,None)."""
        now = from_dt or datetime.now()
        today = now.weekday()
        now_min = now.hour * 60 + now.minute
        for off in range(0, 8):
            day = (today + off) % 7
            base = (now.date() + timedelta(days=off))
            for e in self.entries_for_day(day):
                s, en = hm_to_min(e["start"]), hm_to_min(e["end"])
                start_dt = datetime(base.year, base.month, base.day,
                                    s // 60, s % 60)
                end_dt = datetime(base.year, base.month, base.day,
                                  en // 60, en % 60)
                if off == 0 and now_min >= en:
                    continue
                if off == 0 and s <= now_min < en:
                    return e, start_dt, "now", end_dt
                return e, start_dt, "next", end_dt
        return None, None, None, None

    def conflicts(self):
        bad = set()
        by_day = {}
        for e in self.data["timetable"]:
            by_day.setdefault(e["day"], []).append(e)
        for day, items in by_day.items():
            items.sort(key=lambda e: hm_to_min(e["start"]))
            for i in range(len(items)):
                for j in range(i + 1, len(items)):
                    a, b = items[i], items[j]
                    if hm_to_min(b["start"]) < hm_to_min(a["end"]):
                        bad.add(a["id"]); bad.add(b["id"])
        return bad


# ═══════════════════════════════════════════════════════
#  DESIGN SYSTEM — warm graphite ramp, one accent
# ═══════════════════════════════════════════════════════
# accent: (accent_text_on_bg, solid_button_bg, text_on_solid) per theme
ACCENTS = {
    "blue":  {"dark": ("#7FB0FF", "#2F6BDB", "#FFFFFF"), "light": ("#1D5CD6", "#2563EB", "#FFFFFF")},
    "teal":  {"dark": ("#3ED6C5", "#0B7A6E", "#FFFFFF"), "light": ("#0B6E63", "#0F766E", "#FFFFFF")},
    "green": {"dark": ("#5BD68F", "#177245", "#FFFFFF"), "light": ("#177245", "#178A4C", "#FFFFFF")},
    "amber": {"dark": ("#F5B544", "#B45309", "#FFFFFF"), "light": ("#92400E", "#D97706", "#FFFFFF")},
    "rose":  {"dark": ("#FB8FA5", "#BE1850", "#FFFFFF"), "light": ("#BE1850", "#DB2777", "#FFFFFF")},
}

DARK = {
    "bg": "#101012", "sidebar": "#131315", "s1": "#17171B", "s2": "#1F1F24",
    "s3": "#28282F", "s4": "#34343D",
    "border": "rgba(255,255,255,0.07)", "border2": "rgba(255,255,255,0.13)",
    "t1": "#F4F4F2", "t2": "#A7A7AD", "t3": "#7E7E87", "t4": "#5A5A63",
    "ok": "#4DBE8A", "warn": "#E8A33D", "danger": "#E86A63",
}
LIGHT = {
    "bg": "#F4F4F3", "sidebar": "#ECECEA", "s1": "#FFFFFF", "s2": "#EFEFEDE"[:7],
    "s3": "#E4E4E1", "s4": "#D8D8D4",
    "border": "rgba(20,20,25,0.08)", "border2": "rgba(20,20,25,0.14)",
    "t1": "#19191D", "t2": "#4E4E56", "t3": "#71717B", "t4": "#A6A6AD",
    "ok": "#1E7A4C", "warn": "#B45309", "danger": "#C93B36",
}
LIGHT["s2"] = "#EFEFEC"
C = dict(DARK)
C.update({"accent": ACCENTS["blue"]["dark"][0], "accent_solid": ACCENTS["blue"]["dark"][1],
          "accent_text": ACCENTS["blue"]["dark"][2]})


def apply_palette(theme, accent):
    global C
    C = dict(DARK if theme == "dark" else LIGHT)
    a = ACCENTS.get(accent, ACCENTS["blue"])[theme if theme in ("dark", "light") else "dark"]
    C["accent"], C["accent_solid"], C["accent_text"] = a


def css():
    return f"""
QWidget {{ font-family:'Segoe UI',Arial; color:{C['t1']}; }}
QMainWindow, QWidget#root, QWidget#pagebg {{ background:{C['bg']}; }}
QScrollBar:vertical {{ background:transparent; width:6px; }}
QScrollBar::handle:vertical {{ background:{C['s4']}; border-radius:3px; min-height:28px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height:0; }}
QScrollBar:horizontal {{ background:transparent; height:6px; }}
QScrollBar::handle:horizontal {{ background:{C['s4']}; border-radius:3px; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width:0; }}
QToolTip {{ background:{C['s2']}; color:{C['t1']}; border:1px solid {C['border2']};
    border-radius:8px; padding:5px 10px; font-size:12px; }}
QMenu {{ background:{C['s2']}; color:{C['t1']}; border:1px solid {C['border2']};
    border-radius:10px; padding:6px; }}
QMenu::item {{ padding:7px 16px; border-radius:6px; font-size:13px; }}
QMenu::item:selected {{ background:{C['s3']}; }}
QMenu::separator {{ height:1px; background:{C['border']}; margin:5px 8px; }}
QMessageBox {{ background:{C['s1']}; }}
"""


def card(r=14):
    return f"background:{C['s1']};border:1px solid {C['border']};border-radius:{r}px;"


def btn_primary(color=None, h=38, r=10, fs=13):
    bg = color or C["accent_solid"]
    txt = C["accent_text"] if color is None else "#FFFFFF"
    return (f"QPushButton{{background:{bg};color:{txt};border:none;border-radius:{r}px;"
            f"height:{h}px;font-size:{fs}px;font-weight:600;padding:0 18px;}}"
            f"QPushButton:hover{{background:{hex_rgba(bg, 235)};}}"
            f"QPushButton:pressed{{background:{hex_rgba(bg, 210)};}}"
            f"QPushButton:disabled{{background:{C['s3']};color:{C['t4']};}}")


def btn_ghost(h=34, r=10, fs=12):
    return (f"QPushButton{{background:transparent;color:{C['t2']};border:1px solid {C['border2']};"
            f"border-radius:{r}px;height:{h}px;font-size:{fs}px;padding:0 14px;}}"
            f"QPushButton:hover{{background:{C['s3']};color:{C['t1']};}}"
            f"QPushButton:pressed{{background:{C['s4']};}}"
            f"QPushButton:disabled{{color:{C['t4']};border-color:{C['border']};}}")


def btn_chip(active, h=28):
    if active:
        return (f"QPushButton{{background:{C['accent_solid']};color:{C['accent_text']};border:none;"
                f"border-radius:{h//2}px;height:{h}px;padding:0 12px;font-size:12px;font-weight:600;}}")
    return (f"QPushButton{{background:{C['s2']};color:{C['t2']};border:1px solid {C['border']};"
            f"border-radius:{h//2}px;height:{h}px;padding:0 12px;font-size:12px;}}"
            f"QPushButton:hover{{color:{C['t1']};background:{C['s3']};}}")


def inp_style(r=10):
    return (f"QLineEdit,QTextEdit,QSpinBox,QTimeEdit,QComboBox{{"
            f"background:{C['s2']};color:{C['t1']};border:1px solid {C['border2']};"
            f"border-radius:{r}px;padding:7px 12px;font-size:13px;"
            f"selection-background-color:{C['accent_solid']};}}"
            f"QLineEdit:focus,QTextEdit:focus,QSpinBox:focus,QTimeEdit:focus,QComboBox:focus{{"
            f"border:1.5px solid {C['accent']};}}"
            f"QSpinBox::up-button,QSpinBox::down-button{{width:18px;}}"
            f"QComboBox::drop-down{{border:none;width:22px;}}"
            f"QComboBox QAbstractItemView{{background:{C['s2']};color:{C['t1']};"
            f"selection-background-color:{C['accent_solid']};border:1px solid {C['border2']};"
            f"border-radius:8px;padding:4px;}}")


def L(text, size=13, color=None, bold=False, align=Qt.AlignLeft):
    w = QLabel(text)
    w.setStyleSheet(f"font-size:{size}px;color:{color or C['t1']};"
                    f"font-weight:{600 if bold else 400};background:transparent;border:none;")
    w.setAlignment(align)
    return w


def sep():
    f = QFrame()
    f.setFrameShape(QFrame.HLine)
    f.setStyleSheet(f"background:{C['border']};max-height:1px;border:none;margin:4px 0;")
    return f


def clear_layout(layout):
    """Remove every widget (including widgets inside nested row layouts)."""
    while layout.count():
        item = layout.takeAt(0)
        w = item.widget()
        if w is not None:
            w.hide()
            w.deleteLater()
        elif item.layout() is not None:
            clear_layout(item.layout())


class SwitchButton(QPushButton):
    """Painted pill toggle with a sliding knob (state from isChecked())."""
    def __init__(self, checked=False):
        super().__init__()
        self.setCheckable(True)
        self.setChecked(checked)
        self.setFixedSize(46, 26)
        self.setCursor(Qt.PointingHandCursor)
        self.toggled.connect(lambda _=None: self.update())

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        on = self.isChecked()
        track = C["accent_solid"] if on else C["s4"]
        if on and self.underMouse():
            track = hex_rgba(C["accent_solid"], 235) if track.startswith("#") else track
        p.setPen(Qt.NoPen)
        p.setBrush(qcol(C["accent_solid"]) if on else qcol(C["s4"]))
        p.drawRoundedRect(QRectF(0, 0, w, h), h / 2, h / 2)
        kw = h - 6
        kx = (w - kw - 3) if on else 3
        p.setBrush(QColor("#FFFFFF"))
        p.drawEllipse(QRectF(kx, 3, kw, kw))


def switch(checked=False):
    return SwitchButton(checked)


# ── Drawn line icons (one set, one weight, tinted by role) ──
def make_pixmap(kind, size=40, color=None):
    color = color or C["t2"]
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    pen = QPen(qcol(color))
    pen.setWidthF(size * 0.075)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    u = size / 40.0
    cx, cy = size / 2, size / 2

    def line(x1, y1, x2, y2):
        p.drawLine(QPointF(x1 * u, y1 * u), QPointF(x2 * u, y2 * u))

    def rect(x, y, w, h, r=2.5):
        p.drawRoundedRect(QRectF(x * u, y * u, w * u, h * u), r * u, r * u)

    def circ(x, y, r):
        p.drawEllipse(QRectF((x - r) * u, (y - r) * u, 2 * r * u, 2 * r * u))

    def dot(x, y, r=1.6):
        p.setBrush(qcol(color))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QRectF((x - r) * u, (y - r) * u, 2 * r * u, 2 * r * u))
        p.setBrush(Qt.NoBrush)
        p.setPen(pen)

    if kind == "today":  # calendar
        rect(6, 8, 28, 26, 3)
        line(6, 15, 34, 15)
        line(13, 5, 13, 11); line(27, 5, 27, 11)
        line(15, 24, 18, 27); line(18, 27, 26, 19)
    elif kind == "clock":
        circ(cx / u, cy / u, 15)
        line(20, 20, 20, 12); line(20, 20, 26, 23)
        dot(20, 20, 1.4)
    elif kind == "stopwatch":
        circ(20, 23, 12)
        line(20, 23, 20, 16); line(20, 23, 25, 26)
        line(16, 5, 24, 5); line(20, 5, 20, 11)
    elif kind == "timer":
        circ(20, 22, 13)
        line(20, 22, 20, 14)
        line(15, 5, 25, 5); line(20, 5, 20, 9)
    elif kind == "target":
        circ(20, 20, 14); circ(20, 20, 8.5); dot(20, 20, 2.6)
    elif kind == "grid":
        rect(6, 6, 28, 28, 3)
        line(6, 15, 34, 15)
        line(15.3, 15, 15.3, 34); line(24.6, 15, 24.6, 34)
    elif kind == "note":
        rect(9, 5, 22, 30, 2.5)
        line(25, 5, 25, 11); line(25, 11, 31, 11)
        line(14, 19, 26, 19); line(14, 24, 26, 24); line(14, 29, 22, 29)
    elif kind == "sliders":
        for y in (12, 20, 28):
            line(7, y, 33, y)
        for x, y in ((15, 12), (25, 20), (18, 28)):
            dot(x, y, 3.2)
            p.setPen(qcol(C["bg"])); dot(x, y, 1.2); p.setPen(pen)
    elif kind == "bell":
        p.drawArc(QRectF(11 * u, 8 * u, 18 * u, 18 * u), 20 * 16, 140 * 16)
        line(13, 24, 13, 29); line(27, 24, 27, 29); line(11, 29, 29, 29)
        line(17, 33, 23, 33)
    elif kind == "moon":
        p.drawArc(QRectF(9 * u, 8 * u, 24 * u, 24 * u), 55 * 16, 235 * 16)
        p.drawArc(QRectF(17 * u, 11 * u, 20 * u, 20 * u), 105 * 16, 150 * 16)
    elif kind == "sun":
        circ(20, 20, 7)
        for a in range(0, 360, 45):
            r1, r2 = 11, 15
            line(20 + r1 * math.cos(math.radians(a)), 20 + r1 * math.sin(math.radians(a)),
                 20 + r2 * math.cos(math.radians(a)), 20 + r2 * math.sin(math.radians(a)))
    elif kind == "plus":
        line(20, 10, 20, 30); line(10, 20, 30, 20)
    elif kind == "pin":
        line(14, 6, 26, 6); line(20, 6, 20, 16)
        p.drawArc(QRectF(13 * u, 16 * u, 14 * u, 14 * u), 180 * 16, 180 * 16)
        line(20, 30, 20, 35)
    elif kind == "play":
        p.setBrush(qcol(color)); p.setPen(Qt.NoPen)
        p.drawPolygon([QPointF(14 * u, 10 * u), QPointF(14 * u, 30 * u), QPointF(30 * u, 20 * u)])
    elif kind == "pause":
        p.setBrush(qcol(color)); p.setPen(Qt.NoPen)
        p.drawRect(QRectF(13 * u, 10 * u, 5 * u, 20 * u))
        p.drawRect(QRectF(22 * u, 10 * u, 5 * u, 20 * u))
    p.end()
    return pm


def make_icon(kind, color=None, size=40):
    return QIcon(make_pixmap(kind, size, color))


def icon_button(kind, px=34, color=None, tip=""):
    b = QPushButton()
    b.setIcon(make_icon(kind, color or C["t2"], 48))
    b.setIconSize(QPixmap(px, px).size())
    b.setFixedSize(px + 14, px + 10)
    b.setCursor(Qt.PointingHandCursor)
    if tip:
        b.setToolTip(tip)
    b.setStyleSheet(
        f"QPushButton{{background:transparent;border:1px solid {C['border']};border-radius:9px;}}"
        f"QPushButton:hover{{background:{C['s3']};}}QPushButton:pressed{{background:{C['s4']};}}")
    return b


# ═══════════════════════════════════════════════════════
#  AUDIO — one looping chime thread, stoppable
# ═══════════════════════════════════════════════════════
_ring_lock = threading.Lock()
_ring_stop = threading.Event()
_ring_thread = None


def ring_start():
    global _ring_thread
    with _ring_lock:
        if _ring_thread and _ring_thread.is_alive():
            return
        _ring_stop.clear()

        def _run():
            pattern = [(523, 150), (659, 150), (784, 240), (0, 110),
                       (523, 150), (659, 150), (784, 320), (0, 420)]
            while not _ring_stop.is_set():
                try:
                    import winsound
                    for f, d in pattern:
                        if _ring_stop.is_set():
                            break
                        if f:
                            winsound.Beep(f, d)
                        else:
                            _ring_stop.wait(d / 1000)
                except Exception:
                    _ring_stop.wait(1.0)
        _ring_thread = threading.Thread(target=_run, daemon=True)
        _ring_thread.start()


def ring_stop():
    _ring_stop.set()


# ═══════════════════════════════════════════════════════
#  PAINTED WIDGETS — read the live palette while painting
# ═══════════════════════════════════════════════════════
class RingWidget(QWidget):
    def __init__(self, sz=140):
        super().__init__()
        self.sz = sz
        self.setFixedSize(sz, sz)
        self._prog = 1.0
        self._col = C["accent"]
        self._txt = ""
        self._sub = ""

    def set(self, txt, sub, prog, col):
        self._txt, self._sub = txt, sub
        self._prog = max(0.0, min(1.0, prog))
        self._col = col
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        sz = self.sz
        cx = cy = sz / 2
        r = sz / 2 - 10
        p.setPen(QPen(qcol(C["s3"]), 7, Qt.SolidLine, Qt.RoundCap))
        p.drawEllipse(QRectF(cx - r, cy - r, r * 2, r * 2))
        if self._prog > 0:
            p.setPen(QPen(qcol(self._col), 7, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(QRectF(cx - r, cy - r, r * 2, r * 2), 90 * 16, -int(self._prog * 360 * 16))
        p.setPen(qcol(C["t1"]))
        f = QFont()
        f.setPixelSize(max(10, int(sz * 0.20)))
        f.setWeight(QFont.Thin)
        p.setFont(f)
        p.drawText(QRectF(0, cy - sz * 0.16, sz, sz * 0.26), Qt.AlignCenter, self._txt)
        if self._sub:
            f2 = QFont()
            f2.setPixelSize(max(9, int(sz * 0.095)))
            p.setFont(f2)
            p.setPen(qcol(C["t3"]))
            p.drawText(QRectF(0, cy + sz * 0.08, sz, sz * 0.18), Qt.AlignCenter, self._sub)


class AnalogClock(QWidget):
    def __init__(self, size=190, tz=None):
        super().__init__()
        self.tz = tz
        self.sz = size
        self.setFixedSize(size, size)
        QTimer(self, timeout=self.update, interval=200).start()

    def paintEvent(self, _):
        now = datetime.now(self.tz) if self.tz else datetime.now()
        ms = now.microsecond / 1e6
        s = now.second + ms
        m = now.minute + s / 60
        h = (now.hour % 12) + m / 60
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = self.sz / 2 - 6
        cx = cy = self.sz / 2
        p.translate(cx, cy)
        dark = C["bg"] != LIGHT["bg"]
        g = QRadialGradient(0, 0, r)
        g.setColorAt(0, qcol(C["s2"]))
        g.setColorAt(1, qcol(C["s1"]))
        p.setBrush(QBrush(g))
        p.setPen(QPen(qcol(C["s4"]), 1))
        p.drawEllipse(QRectF(-r, -r, r * 2, r * 2))
        for i in range(60):
            a = math.radians(i * 6)
            big = i % 5 == 0
            self._ = None
            l1 = r * (.76 if big else .87)
            l2 = r * .93
            col = qcol(C["t2"] if big else C["t4"], 200 if big else 130)
            p.setPen(QPen(col, 2.2 if big else 0.9, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(math.sin(a) * l1, -math.cos(a) * l1),
                       QPointF(math.sin(a) * l2, -math.cos(a) * l2))

        def hand(deg, ln, w, colhex):
            a = math.radians(deg)
            p.setPen(QPen(qcol(colhex), w, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(0, 0), QPointF(math.sin(a) * r * ln, -math.cos(a) * r * ln))

        hand(h * 30, .50, 4.2, C["t1"])
        hand(m * 6, .70, 2.8, C["t2"])
        hand(s * 6, .82, 1.4, C["accent"])
        p.setPen(Qt.NoPen)
        p.setBrush(qcol(C["accent"]))
        p.drawEllipse(QRectF(-4.5, -4.5, 9, 9))
        p.setBrush(qcol(C["t1"]))
        p.drawEllipse(QRectF(-1.8, -1.8, 3.6, 3.6))


class DayTimeline(QWidget):
    """Today's classes as blocks on a 06:00–22:00 line, with a now marker."""
    def __init__(self):
        super().__init__()
        self.setFixedHeight(70)
        self.entries = []
        QTimer(self, timeout=self.update, interval=30000).start()

    def set_entries(self, entries):
        self.entries = entries
        if entries:
            lo = min(hm_to_min(e["start"]) for e in entries)
            hi = max(hm_to_min(e["end"]) for e in entries)
            self.lo = max(0, (lo // 60) * 60 - 30)
            self.hi = min(24 * 60, -(-hi // 60) * 60 + 30) if hi % 60 else min(24 * 60, hi + 30)
            if self.hi - self.lo < 240:
                mid = (self.lo + self.hi) // 2
                self.lo = max(0, mid - 120); self.hi = min(24 * 60, mid + 120)
        else:
            self.lo, self.hi = 6 * 60, 22 * 60
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        W, H = self.width(), self.height()
        if W < 40:
            return
        lo = getattr(self, "lo", 360)
        hi = getattr(self, "hi", 1320)
        pad, y, th = 6, H - 30, 10

        def x_of(mins):
            return pad + (mins - lo) / max(1, hi - lo) * (W - 2 * pad)

        p.setPen(Qt.NoPen)
        p.setBrush(qcol(C["s3"]))
        p.drawRoundedRect(QRectF(pad, y, W - 2 * pad, th), th / 2, th / 2)
        for e in self.entries:
            x1, x2 = x_of(hm_to_min(e["start"])), x_of(hm_to_min(e["end"]))
            p.setBrush(qcol(e["color"]))
            p.drawRoundedRect(QRectF(x1, y, max(6, x2 - x1), th), th / 2, th / 2)
            p.setBrush(qcol(C["bg"], 120))
            p.setFont(QFont("Segoe UI", 8))
            # (subject labels live in the list below the track)
        now = datetime.now()
        now_min = now.hour * 60 + now.minute + now.second / 60
        if lo <= now_min <= hi:
            x = x_of(now_min)
            p.setPen(QPen(qcol(C["t1"]), 1.6))
            p.drawLine(QPointF(x, y - 6), QPointF(x, y + th + 6))
            p.setBrush(qcol(C["accent"]))
            p.setPen(Qt.NoPen)
            p.drawEllipse(QRectF(x - 4, y + th / 2 - 4, 8, 8))
        p.setPen(qcol(C["t3"]))
        f = QFont("Segoe UI", 9)
        p.setFont(f)
        p.drawText(QRectF(pad, y + th + 6, 60, 14), Qt.AlignLeft, fmt_hm(lo, True))
        end_txt = fmt_hm(hi, True)
        p.drawText(QRectF(W - pad - 60, y + th + 6, 60, 14), Qt.AlignRight, end_txt)


class FocusBars(QWidget):
    """Last-7-days focus minutes. One accent (today), rest neutral."""
    def __init__(self):
        super().__init__()
        self.setFixedHeight(104)
        self.values = []  # list of (label, minutes)

    def set_values(self, values):
        self.values = values
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        W, H = self.width(), self.height()
        if W < 60 or not self.values:
            return
        vals = [v for _, v in self.values]
        mx = max([max(vals), 1])
        n = len(vals)
        slot = W / n
        bw = min(34, slot * 0.52)
        base = H - 22
        track_h = H - 48
        for i, (lab, v) in enumerate(self.values):
            cx = slot * i + slot / 2
            h = max(3, track_h * (v / mx)) if v else 3
            is_today = i == n - 1
            p.setPen(Qt.NoPen)
            p.setBrush(qcol(C["accent"] if is_today else C["s3"]))
            p.drawRoundedRect(QRectF(cx - bw / 2, base - h, bw, h), 4, 4)
            p.setPen(qcol(C["t3"]))
            p.setFont(QFont("Segoe UI", 9))
            p.drawText(QRectF(slot * i, base + 5, slot, 14), Qt.AlignCenter, lab)
            if is_today and v:
                p.setPen(qcol(C["t2"]))
                p.setFont(QFont("Segoe UI", 9))
                p.drawText(QRectF(slot * i, base - h - 18, slot, 14), Qt.AlignCenter,
                           f"{int(round(v))}m")


def screen_center_rect(w, h):
    scr = QApplication.primaryScreen().availableGeometry()
    return QPoint(scr.center().x() - w // 2, scr.center().y() - h // 2)


# ═══════════════════════════════════════════════════════
#  ALARM OVERLAY + TOASTS
# ═══════════════════════════════════════════════════════
class DismissOverlay(QWidget):
    def __init__(self, title, body, kind="timer", snooze_cb=None, snooze_min=(5, 10)):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self._drag = None
        self._snooze_cb = snooze_cb
        self._snooze_min = snooze_min
        self.setFixedSize(370, 340)
        self.move(screen_center_rect(370, 340))
        self._build(title, body, kind)
        self.activateWindow()
        self.raise_()

    def _build(self, title, body, kind):
        fr = QFrame(self)
        fr.setGeometry(0, 0, 370, 340)
        fr.setStyleSheet(f"QFrame{{background:{C['s1']};border:1px solid {C['border2']};"
                         f"border-radius:20px;}}")
        vl = QVBoxLayout(fr)
        vl.setContentsMargins(28, 16, 28, 24)
        vl.setSpacing(0)
        tr = QHBoxLayout()
        tr.addStretch()
        xb = QPushButton("✕")
        xb.setFixedSize(26, 26)
        xb.setCursor(Qt.PointingHandCursor)
        xb.setStyleSheet(f"QPushButton{{background:{C['s3']};border:none;border-radius:13px;"
                         f"color:{C['t3']};font-size:11px;}}"
                         f"QPushButton:hover{{background:{C['danger']};color:#fff;}}")
        xb.clicked.connect(self._dismiss)
        tr.addWidget(xb)
        vl.addLayout(tr)

        ic = QLabel()
        pm = make_pixmap(kind if kind in ("clock", "timer", "bell", "target") else "timer",
                         120, C["accent"])
        ic.setPixmap(pm.scaled(64, 64, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        ic.setAlignment(Qt.AlignCenter)
        ic.setStyleSheet("background:transparent;border:none;")
        vl.addWidget(ic, alignment=Qt.AlignCenter)
        vl.addSpacing(12)

        tl = QLabel(title)
        tl.setAlignment(Qt.AlignCenter)
        tl.setWordWrap(True)
        tl.setStyleSheet(f"font-size:19px;font-weight:600;color:{C['t1']};background:transparent;border:none;")
        vl.addWidget(tl)
        vl.addSpacing(4)
        bl = QLabel(body)
        bl.setAlignment(Qt.AlignCenter)
        bl.setStyleSheet(f"font-size:12px;color:{C['t3']};background:transparent;border:none;")
        vl.addWidget(bl)
        vl.addSpacing(10)
        self.ck = QLabel(datetime.now().strftime("%H:%M:%S"))
        self.ck.setAlignment(Qt.AlignCenter)
        self.ck.setStyleSheet(f"font-size:30px;font-weight:300;color:{C['accent']};background:transparent;border:none;")
        vl.addWidget(self.ck)
        vl.addSpacing(18)

        db = QPushButton("Dismiss")
        db.setFixedHeight(50)
        db.setCursor(Qt.PointingHandCursor)
        db.setStyleSheet(btn_primary(h=50, r=13, fs=15))
        db.clicked.connect(self._dismiss)
        vl.addWidget(db)
        db.setFocus()

        if self._snooze_cb:
            vl.addSpacing(8)
            row = QHBoxLayout()
            row.setSpacing(8)
            for mins in self._snooze_min:
                sb = QPushButton(f"Snooze {mins} min")
                sb.setFixedHeight(34)
                sb.setCursor(Qt.PointingHandCursor)
                sb.setStyleSheet(btn_ghost(34, 9, 12))
                sb.clicked.connect(lambda _, m=mins: self._snooze(m))
                row.addWidget(sb, 1)
            vl.addLayout(row)
        self._ct = QTimer(self, interval=1000,
                          timeout=lambda: self.ck.setText(datetime.now().strftime("%H:%M:%S")))
        self._ct.start()

    def _close(self):
        self._ct.stop()
        ring_stop()
        self.close()
        self.deleteLater()

    def _dismiss(self):
        self._close()

    def _snooze(self, mins):
        cb = self._snooze_cb
        self._close()
        if cb:
            cb(mins)

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Escape, Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self._dismiss()
        super().keyPressEvent(e)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self._drag is not None and e.buttons() == Qt.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, _):
        self._drag = None


class Notifier(QObject):
    def __init__(self, win):
        super().__init__(win)
        self.win = win
        self._toasts = []

    def alarm(self, title, body, kind="bell", snooze_cb=None, sound=True):
        if sound and self.win.store.S.get("sound", True):
            ring_start()
        w = DismissOverlay(title, body, kind, snooze_cb)
        w.show()
        return w

    def toast(self, title, body="", kind="bell", tray=False):
        if tray and self.win is not None and hasattr(self.win, "tray") and \
                self.win.tray and self.win.tray.isVisible() and not self.win.isVisible():
            self.win.tray.showMessage(title, body, QSystemTrayIcon.Information, 4500)
            return
        t = QWidget(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        t.setAttribute(Qt.WA_TranslucentBackground)
        t.setFixedSize(320, 76)
        fr = QFrame(t)
        fr.setGeometry(0, 0, 320, 76)
        fr.setStyleSheet(f"QFrame{{background:{C['s1']};border:1px solid {C['border2']};border-radius:14px;}}")
        hl = QHBoxLayout(fr)
        hl.setContentsMargins(14, 10, 14, 10)
        hl.setSpacing(12)
        ic = QLabel()
        ic.setPixmap(make_pixmap(kind if kind in ("clock", "timer", "bell", "target", "grid") else "bell",
                                 72, C["accent"]).scaled(26, 26, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        ic.setStyleSheet("background:transparent;border:none;")
        hl.addWidget(ic)
        vb = QVBoxLayout()
        vb.setSpacing(2)
        vb.addWidget(L(title, 13, bold=True))
        if body:
            bl = L(body, 11, C["t3"])
            bl.setWordWrap(True)
            vb.addWidget(bl)
        hl.addLayout(vb, 1)
        scr = QApplication.primaryScreen().availableGeometry()
        stack = len(self._toasts) * 84
        t.move(scr.right() - 338, scr.bottom() - 92 - stack)
        t.show()
        self._toasts.append(t)

        def _done(t=t):
            try:
                t.close(); t.deleteLater()
            except Exception:
                pass
            if t in self._toasts:
                self._toasts.remove(t)
            self._restack()
        QTimer.singleShot(4500, _done)
        t.mousePressEvent = lambda _: _done()

    def _restack(self):
        scr = QApplication.primaryScreen().availableGeometry()
        for i, t in enumerate(self._toasts):
            t.move(scr.right() - 338, scr.bottom() - 92 - i * 84)


# ═══════════════════════════════════════════════════════
#  FLOATING MINI CLOCKS + NOTES
# ═══════════════════════════════════════════════════════
class MiniClock(QWidget):
    def __init__(self, win, offset=0, x=None, y=None):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.win = win
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(204, 104)
        self._drag = None
        self.fr = QFrame(self)
        self.fr.setGeometry(0, 0, 204, 104)
        self._restyle()
        vl = QVBoxLayout(self.fr)
        vl.setContentsMargins(14, 8, 12, 10)
        vl.setSpacing(1)
        top = QHBoxLayout()
        self._dl = L("", 10, C["t3"])
        top.addWidget(self._dl)
        top.addStretch()
        xb = QPushButton("✕")
        xb.setFixedSize(20, 20)
        xb.setCursor(Qt.PointingHandCursor)
        xb.setStyleSheet(f"QPushButton{{background:transparent;border:none;border-radius:10px;"
                         f"color:{C['t3']};font-size:10px;}}"
                         f"QPushButton:hover{{background:{C['danger']};color:#fff;}}")
        xb.clicked.connect(self.close_mini)
        top.addWidget(xb)
        vl.addLayout(top)
        self._tl = QLabel()
        self._tl.setAlignment(Qt.AlignCenter)
        self._tl.setStyleSheet(f"font-size:36px;font-weight:250;color:{C['t1']};"
                               f"background:transparent;border:none;")
        vl.addWidget(self._tl)
        self._dayl = QLabel()
        self._dayl.setAlignment(Qt.AlignCenter)
        self._dayl.setStyleSheet(f"font-size:9px;color:{C['t3']};background:transparent;border:none;")
        vl.addWidget(self._dayl)
        QTimer(self, timeout=self._tick, interval=1000).start()
        self._tick()
        if x is not None and y is not None:
            self.move(x, y)
        else:
            scr = QApplication.primaryScreen().availableGeometry()
            self.move(scr.right() - 224 - offset * 18, scr.top() + 24 + offset * 30)

    def _restyle(self):
        self.fr.setStyleSheet(f"QFrame{{background:{hex_rgba(C['s1'][:7] if C['s1'].startswith('#') else '#17171B', 245)};"
                              f"border:1px solid {C['border2']};border-radius:18px;}}")

    def restyle(self):
        self._restyle()
        self._tl.setStyleSheet(f"font-size:36px;font-weight:250;color:{C['t1']};background:transparent;border:none;")
        self._dl.setStyleSheet(f"font-size:10px;color:{C['t3']};background:transparent;border:none;")
        self._dayl.setStyleSheet(f"font-size:9px;color:{C['t3']};background:transparent;border:none;")

    def _tick(self):
        n = datetime.now()
        hour24 = self.win.store.S.get("hour24", False)
        self._tl.setText(fmt_hms(n, hour24))
        self._dl.setText(n.strftime("%b %d"))
        self._dayl.setText(n.strftime("%A").upper())

    def close_mini(self):
        if self in self.win.minis:
            self.win.minis.remove(self)
        self.win.store.data["minis"] = len(self.win.minis)
        self.win.store.save_soon()
        self.hide()
        self.deleteLater()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self._drag is not None and e.buttons() == Qt.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, _):
        self._drag = None


class FloatingNote(QWidget):
    def __init__(self, win, note):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.win = win
        self.note = note
        self._drag = None
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setMinimumSize(220, 180)
        fl = note.get("float") or {}
        self.resize(fl.get("w", 252), fl.get("h", 218))
        self._build()

    def _build(self):
        c = self.note["color"]
        self.fr = QFrame(self)
        self.fr.setStyleSheet(f"QFrame{{background:{c};border-radius:14px;border:none;}}")
        fl = QVBoxLayout(self.fr)
        fl.setContentsMargins(12, 8, 12, 12)
        fl.setSpacing(5)
        top = QHBoxLayout()
        grip = QLabel("⠿")
        grip.setStyleSheet("color:rgba(0,0,0,0.28);font-size:13px;background:transparent;")
        top.addWidget(grip)
        ts = QLabel(self.note.get("timestamp", ""))
        ts.setStyleSheet("color:rgba(0,0,0,0.38);font-size:10px;background:transparent;")
        top.addWidget(ts, 1)
        xb = QPushButton("✕")
        xb.setFixedSize(20, 20)
        xb.setCursor(Qt.PointingHandCursor)
        xb.setStyleSheet("QPushButton{background:rgba(0,0,0,0.12);border:none;border-radius:10px;"
                         "color:rgba(0,0,0,0.45);font-size:9px;}"
                         "QPushButton:hover{background:rgba(0,0,0,0.3);color:white;}")
        xb.clicked.connect(self.hide_note)
        top.addWidget(xb)
        fl.addLayout(top)
        self.txt = QTextEdit(self.note.get("text", ""))
        self.txt.setStyleSheet("background:transparent;border:none;color:rgba(0,0,0,0.85);font-size:13px;")
        self.txt.setPlaceholderText("Write here…")
        self.txt.textChanged.connect(self._changed)
        fl.addWidget(self.txt, 1)
        self.resizeEvent(None)

    def _changed(self):
        self.note["text"] = self.txt.toPlainText()
        self.win.store.save_soon()
        pg = getattr(self.win, "page_notes", None)
        if pg is not None:
            pg.refresh_count_labels()

    def hide_note(self):
        self._save_geom()
        self.note["float_open"] = False
        self.win.store.save_soon()
        if self in self.win.page_notes._floats:
            self.win.page_notes._floats.remove(self)
        self.hide()
        self.deleteLater()

    def _save_geom(self):
        self.note["float"] = {"x": self.x(), "y": self.y(),
                              "w": self.width(), "h": self.height()}
        self.note["float_open"] = True

    def resizeEvent(self, _):
        if hasattr(self, "fr"):
            self.fr.setGeometry(0, 0, self.width(), self.height())

    def closeEvent(self, e):
        self._save_geom()
        self.win.store.save_soon()
        super().closeEvent(e)

    def moveEvent(self, e):
        super().moveEvent(e)
        self._save_geom()
        self.win.store.save_soon()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and e.pos().y() < 34:
            self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self._drag is not None and e.buttons() == Qt.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, _):
        self._drag = None


# ═══════════════════════════════════════════════════════
#  WEATHER — Open-Meteo (no key): current + 5-day + geocode
# ═══════════════════════════════════════════════════════
class WeatherWorker(QThread):
    done = Signal(dict)

    def __init__(self, lat, lon):
        super().__init__()
        self.lat, self.lon = lat, lon

    def run(self):
        try:
            url = ("https://api.open-meteo.com/v1/forecast?"
                   f"latitude={self.lat}&longitude={self.lon}"
                   "&current=temperature_2m,relative_humidity_2m,weather_code,"
                   "wind_speed_10m,apparent_temperature"
                   "&daily=weather_code,temperature_2m_max,temperature_2m_min,"
                   "precipitation_probability_max,sunrise,sunset"
                   "&wind_speed_unit=kmh&timezone=auto&forecast_days=6")
            with urllib.request.urlopen(url, timeout=8) as r:
                data = json.loads(r.read())
            cur = data["current"]
            out = {"temp": round(cur["temperature_2m"]),
                   "feels": round(cur.get("apparent_temperature", cur["temperature_2m"])),
                   "hum": round(cur.get("relative_humidity_2m", 0)),
                   "wind": round(cur.get("wind_speed_10m", 0)),
                   "code": int(cur["weather_code"]), "daily": []}
            daily = data.get("daily", {})
            for i in range(min(6, len(daily.get("time", [])))):
                out["daily"].append({
                    "date": daily["time"][i],
                    "code": int(daily["weather_code"][i]),
                    "hi": round(daily["temperature_2m_max"][i]),
                    "lo": round(daily["temperature_2m_min"][i]),
                    "pop": (daily.get("precipitation_probability_max") or [0] * 6)[i] or 0,
                })
            sr = (daily.get("sunrise") or [None] * 6)[0]
            ss = (daily.get("sunset") or [None] * 6)[0]
            out["sunrise"] = sr[11:16] if sr and len(sr) > 16 else None
            out["sunset"] = ss[11:16] if ss and len(ss) > 16 else None
            self.done.emit(out)
        except Exception:
            self.done.emit({})


class GeocodeWorker(QThread):
    done = Signal(list)

    def __init__(self, query):
        super().__init__()
        self.query = query

    def run(self):
        try:
            q = urllib.parse.quote(self.query)
            url = f"https://geocoding-api.open-meteo.com/v1/search?name={q}&count=6&language=en&format=json"
            with urllib.request.urlopen(url, timeout=8) as r:
                data = json.loads(r.read())
            results = []
            for it in data.get("results", []):
                results.append({
                    "name": it["name"],
                    "country": it.get("country", ""),
                    "admin1": it.get("admin1", ""),
                    "lat": it["latitude"], "lon": it["longitude"]})
            self.done.emit(results)
        except Exception:
            self.done.emit([])


def weather_sym(code):
    return WMO_SYM.get(code, "—")


# ═══════════════════════════════════════════════════════
#  TODAY PAGE — the day at a glance
# ═══════════════════════════════════════════════════════
class TodayPage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.W = win
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._build()
        QTimer(self, timeout=self.refresh, interval=1000).start()
        self.refresh()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 22, 28, 20)
        root.setSpacing(16)
        self._hdr = L("", 24, bold=True)
        root.addWidget(self._hdr)
        self._sub = L("", 13, C["t3"])
        root.addWidget(self._sub)
        root.addSpacing(2)

        # Up next hero
        hero = QFrame()
        hero.setStyleSheet(card(18))
        hl = QVBoxLayout(hero)
        hl.setContentsMargins(24, 20, 24, 20)
        hl.setSpacing(8)
        top = QHBoxLayout()
        top.addWidget(L("Up next", 11, C["accent"], bold=True))
        top.addStretch()
        self._next_when = L("", 12, C["t3"])
        top.addWidget(self._next_when)
        hl.addLayout(top)
        self._next_title = L("—", 26, bold=True)
        hl.addWidget(self._next_title)
        self._next_detail = L("", 13, C["t2"])
        hl.addWidget(self._next_detail)
        self._next_pb = QProgressBar()
        self._next_pb.setFixedHeight(4)
        self._next_pb.setTextVisible(False)
        self._next_pb.setStyleSheet(
            f"QProgressBar{{background:{C['s3']};border-radius:2px;border:none;}}"
            f"QProgressBar::chunk{{background:{C['accent']};border-radius:2px;}}")
        hl.addWidget(self._next_pb)
        root.addWidget(hero)

        # Day timeline + today's classes
        tcard = QFrame()
        tcard.setStyleSheet(card(16))
        tl = QVBoxLayout(tcard)
        tl.setContentsMargins(22, 16, 22, 14)
        tl.setSpacing(8)
        tl.addWidget(L("Today's classes", 13, bold=True))
        self._timeline = DayTimeline()
        tl.addWidget(self._timeline)
        self._today_list = QVBoxLayout()
        self._today_list.setSpacing(4)
        tl.addLayout(self._today_list)
        root.addWidget(tcard)

        # Stat row
        stats = QHBoxLayout()
        stats.setSpacing(12)
        self._stat_focus = self._stat_card(stats, "Focus today")
        self._stat_alarm = self._stat_card(stats, "Next alarm")
        self._stat_timers = self._stat_card(stats, "Running timers")
        self._stat_weather = self._stat_card(stats, "Weather")
        root.addLayout(stats)

        # Quick actions
        qa = QHBoxLayout()
        qa.setSpacing(10)
        b1 = QPushButton("Start 25 min focus")
        b1.setIcon(make_icon("target", "#FFFFFF", 48))
        b1.setStyleSheet(btn_primary(h=40, r=11, fs=13))
        b1.clicked.connect(lambda: self.W.start_quick_focus(25))
        qa.addWidget(b1)
        b2 = QPushButton("New timer")
        b2.setStyleSheet(btn_ghost(40, 11, 13))
        b2.clicked.connect(lambda: self.W.page_timers.focus_new_timer())
        qa.addWidget(b2)
        b3 = QPushButton("Add class")
        b3.setStyleSheet(btn_ghost(40, 11, 13))
        b3.clicked.connect(lambda: self.W.page_tt.open_dialog(day=datetime.now().weekday()))
        qa.addWidget(b3)
        b4 = QPushButton("New note")
        b4.setStyleSheet(btn_ghost(40, 11, 13))
        b4.clicked.connect(lambda: self.W.page_notes.add_note())
        qa.addWidget(b4)
        qa.addStretch()
        root.addLayout(qa)
        root.addStretch()

    def _stat_card(self, parent, label):
        f = QFrame()
        f.setStyleSheet(card(14))
        vl = QVBoxLayout(f)
        vl.setContentsMargins(18, 14, 18, 14)
        vl.setSpacing(4)
        val = L("—", 20, bold=True)
        vl.addWidget(val)
        vl.addWidget(L(label, 11, C["t3"]))
        parent.addWidget(f, 1)
        return val

    def refresh(self):
        now = datetime.now()
        hour24 = self.W.store.S.get("hour24", False)
        self._hdr.setText(now.strftime("%A, %d %B"))
        entry, start_dt, state, end_dt = self.W.store.next_class(now)
        st = self.W.store
        # hero
        if entry is None:
            self._next_title.setText("Nothing scheduled")
            self._next_detail.setText("Add a class to the timetable and it will show up here.")
            self._next_when.setText("")
            self._next_pb.setValue(0)
        elif state == "now":
            remaining = (end_dt - now).total_seconds()
            elapsed = (now - start_dt).total_seconds()
            total = max(1, (end_dt - start_dt).total_seconds())
            self._next_when.setText(f"{fmt_duration(remaining)} left · ends {fmt_hm(hm_to_min(entry['end']), hour24)}")
            self._next_title.setText(entry["subject"])
            bits = []
            if entry.get("teacher"):
                bits.append(entry["teacher"])
            if entry.get("room"):
                bits.append(entry["room"])
            bits.append("In session now")
            self._next_detail.setText(" · ".join(bits))
            self._next_pb.setMaximum(100)
            self._next_pb.setValue(int(100 * (1 - remaining / total)))
        else:
            secs = (start_dt - now).total_seconds()
            if start_dt.date() == now.date():
                when = ""
            elif (start_dt.date() - now.date()).days == 1:
                when = "Tomorrow · "
            else:
                when = start_dt.strftime("%A") + " · "
            self._next_when.setText(f"{when}{fmt_hm(hm_to_min(entry['start']), hour24)}")
            self._next_title.setText(entry["subject"])
            bits = [f"Starts in {fmt_duration(secs)}"]
            if entry.get("teacher"):
                bits.append(entry["teacher"])
            if entry.get("room"):
                bits.append(entry["room"])
            self._next_detail.setText(" · ".join(bits))
            self._next_pb.setMaximum(100)
            self._next_pb.setValue(0)
        # today's list + timeline
        todays = st.entries_for_day(now.weekday())
        self._timeline.set_entries(todays)
        clear_layout(self._today_list)
        now_min = now.hour * 60 + now.minute
        if not todays:
            self._today_list.addWidget(L("No classes today. The day is open.", 12, C["t3"]))
        else:
            for e in todays:
                s, en = hm_to_min(e["start"]), hm_to_min(e["end"])
                row = QHBoxLayout()
                when = L(f"{fmt_hm(s, hour24)} – {fmt_hm(en, hour24)}", 12, C["t3"])
                when.setFixedWidth(150)
                row.addWidget(when)
                dot = QLabel("●")
                dot.setStyleSheet(f"color:{e['color']};font-size:10px;background:transparent;border:none;")
                row.addWidget(dot)
                name_c = C["t1"] if s <= now_min < en else C["t2"]
                row.addWidget(L(e["subject"], 13, name_c,
                                bold=(s <= now_min < en)), 1)
                if s <= now_min < en:
                    row.addWidget(L("Now", 11, C["accent"], bold=True))
                elif now_min < s:
                    row.addWidget(L(f"in {fmt_duration(s * 60 - now_min * 60)}", 11, C["t4"]))
                else:
                    row.addWidget(L("Done", 11, C["t4"]))
                self._today_list.addLayout(row)
        # stats
        hist = st.data["focus"]["history"]
        today_min = hist.get(now.strftime("%Y-%m-%d"), 0)
        goal = st.S.get("focus_goal_min", 120)
        self._stat_focus.setText(f"{int(today_min)} / {goal} min")
        nxt = self.W.next_alarm_dt()
        if nxt:
            secs = (nxt - datetime.now()).total_seconds()
            self._stat_alarm.setText(nxt.strftime("%I:%M %p").lstrip("0")
                                     if not hour24 else nxt.strftime("%H:%M"))
            self._stat_alarm.setToolTip(f"In {fmt_duration(secs)}")
        else:
            self._stat_alarm.setText("None set")
            self._stat_alarm.setToolTip("")
        running = sum(1 for t in st.data["timers"] if t.get("state") == "running")
        self._stat_timers.setText(str(running))
        wcache = getattr(self.W, "weather_cache", None)
        if wcache:
            unit = st.S.get("temp_unit", "C")
            temp = wcache["temp"] if unit == "C" else round(wcache["temp"] * 9 / 5 + 32)
            self._stat_weather.setText(f"{weather_sym(wcache.get('code', 0))} {temp}°")
            self._stat_weather.setToolTip(f"{WMO_CODES.get(wcache.get('code', 0), '')} · {st.S['weather']['name']}")
        else:
            self._stat_weather.setText("—")


# ═══════════════════════════════════════════════════════
#  CLOCK PAGE
# ═══════════════════════════════════════════════════════
class ClockPage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.W = win
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._wc = []
        self._worker = None
        self._build()
        QTimer(self, timeout=self._tick, interval=1000).start()
        self._tick()
        if getattr(self.W, "weather_cache", None):
            self._set_weather(self.W.weather_cache)
        else:
            self._fetch_weather()
        QTimer(self, timeout=self._maybe_fetch, interval=60000).start()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 20, 28, 18)
        root.setSpacing(14)
        top = QHBoxLayout()
        top.setSpacing(14)

        dc = QFrame(); dc.setStyleSheet(card(18))
        dl = QVBoxLayout(dc)
        dl.setContentsMargins(28, 22, 28, 22)
        dl.setSpacing(4)
        dl.setAlignment(Qt.AlignCenter)
        self._dayl = L("", 11, C["accent"], bold=True, align=Qt.AlignCenter)
        dl.addWidget(self._dayl)
        self._tl = QLabel()
        self._tl.setAlignment(Qt.AlignCenter)
        self._tl.setStyleSheet(f"font-size:64px;font-weight:200;color:{C['t1']};background:transparent;border:none;")
        dl.addWidget(self._tl)
        self._dtl = L("", 15, C["t3"], align=Qt.AlignCenter)
        dl.addWidget(self._dtl)
        # day progress line
        self._daybar = QProgressBar()
        self._daybar.setFixedHeight(4)
        self._daybar.setTextVisible(False)
        self._daybar.setStyleSheet(
            f"QProgressBar{{background:{C['s3']};border-radius:2px;border:none;}}"
            f"QProgressBar::chunk{{background:{C['accent']};border-radius:2px;}}")
        dl.addWidget(self._daybar)
        self._daypct = L("", 11, C["t4"], align=Qt.AlignCenter)
        dl.addWidget(self._daypct)
        top.addWidget(dc, 3)

        ac = QFrame(); ac.setStyleSheet(card(18))
        al = QVBoxLayout(ac)
        al.setAlignment(Qt.AlignCenter)
        al.setContentsMargins(16, 14, 16, 14)
        al.addWidget(AnalogClock(186), alignment=Qt.AlignCenter)
        top.addWidget(ac, 2)

        wc = QFrame(); wc.setStyleSheet(card(18))
        wl = QVBoxLayout(wc)
        wl.setContentsMargins(22, 16, 22, 16)
        wl.setSpacing(4)
        self._w_name = L(self.W.store.S["weather"]["name"], 12, C["t3"], bold=True)
        wl.addWidget(self._w_name)
        self._w_icon = QLabel("—")
        self._w_icon.setStyleSheet(f"font-size:40px;color:{C['accent']};background:transparent;border:none;")
        wl.addWidget(self._w_icon)
        self._w_temp = L("Fetching…", 27)
        wl.addWidget(self._w_temp)
        self._w_desc = L("", 12, C["t3"])
        wl.addWidget(self._w_desc)
        self._w_extra = L("", 11, C["t4"])
        wl.addWidget(self._w_extra)
        wl.addStretch()
        self._w_sun = L("", 11, C["t4"])
        wl.addWidget(self._w_sun)
        top.addWidget(wc, 1)
        root.addLayout(top)

        # forecast strip
        self._fc_row = QHBoxLayout()
        self._fc_row.setSpacing(8)
        root.addLayout(self._fc_row)

        # world clocks header + add
        hdr = QHBoxLayout()
        hdr.addWidget(L("World clocks", 15, bold=True))
        hdr.addStretch()
        self._wz_combo = QComboBox()
        self._wz_combo.setStyleSheet(inp_style(8))
        self._wz_combo.setFixedWidth(190)
        for name, tz in WORLD_ZONES:
            self._wz_combo.addItem(name, tz)
        hdr.addWidget(self._wz_combo)
        addb = QPushButton("+ Add city")
        addb.setStyleSheet(btn_ghost(32, 9, 12))
        addb.clicked.connect(self._add_city)
        hdr.addWidget(addb)
        root.addLayout(hdr)
        self._grid = QGridLayout()
        self._grid.setSpacing(9)
        root.addLayout(self._grid)
        self._rebuild_world()
        root.addStretch()

    def _rebuild_world(self):
        while self._grid.count():
            it = self._grid.takeAt(0)
            if it.widget():
                it.widget().hide(); it.widget().deleteLater()
        self._wc = []
        cities = self.W.store.S.get("world_cities", [])
        name_of = {tz: n for n, tz in WORLD_ZONES}
        for i, tz in enumerate(cities):
            f = QFrame()
            f.setStyleSheet(card(12))
            vl = QVBoxLayout(f)
            vl.setContentsMargins(14, 10, 14, 10)
            vl.setSpacing(1)
            head = QHBoxLayout()
            head.addWidget(L(name_of.get(tz, tz), 10, C["t3"], bold=True))
            head.addStretch()
            xb = QPushButton("✕")
            xb.setFixedSize(18, 18)
            xb.setCursor(Qt.PointingHandCursor)
            xb.setStyleSheet(f"QPushButton{{background:transparent;border:none;border-radius:9px;"
                             f"color:{C['t4']};font-size:9px;}}"
                             f"QPushButton:hover{{background:{C['danger']};color:#fff;}}")
            xb.clicked.connect(lambda _, t=tz: self._remove_city(t))
            head.addWidget(xb)
            vl.addLayout(head)
            tl = QLabel("--:--")
            tl.setStyleSheet(f"font-size:22px;font-weight:300;color:{C['t1']};background:transparent;border:none;")
            vl.addWidget(tl)
            dl2 = L("", 10, C["t4"])
            vl.addWidget(dl2)
            self._wc.append((tl, dl2, tz))
            self._grid.addWidget(f, i // 4, i % 4)
        self._tick()

    def _add_city(self):
        tz = self._wz_combo.currentData()
        cities = self.W.store.S["world_cities"]
        if tz not in cities:
            cities.append(tz)
            self.W.store.save_soon()
            self._rebuild_world()

    def _remove_city(self, tz):
        cities = self.W.store.S["world_cities"]
        if tz in cities:
            cities.remove(tz)
            self.W.store.save_soon()
            self._rebuild_world()

    def _tick(self):
        now = datetime.now()
        hour24 = self.W.store.S.get("hour24", False)
        show_sec = self.W.store.S.get("show_seconds", True)
        if show_sec:
            self._tl.setText(fmt_hms(now, hour24))
        else:
            self._tl.setText(now.strftime("%H:%M") if hour24
                             else now.strftime("%I:%M").lstrip("0") + now.strftime(" %p"))
        self._dtl.setText(now.strftime("%B %d, %Y"))
        self._dayl.setText(now.strftime("%A").upper())
        day_secs = now.hour * 3600 + now.minute * 60 + now.second
        pct = int(100 * day_secs / 86400)
        self._daybar.setMaximum(1000)
        self._daybar.setValue(int(1000 * day_secs / 86400))
        self._daypct.setText(f"{pct}% through the day")
        for tl, dl, tz in self._wc:
            try:
                t = datetime.now(ZoneInfo(tz))
                tl.setText(t.strftime("%H:%M") if hour24 else t.strftime("%I:%M").lstrip("0") + t.strftime(" %p"))
                shift = (t.date() - now.date()).days
                rel = "Today" if shift == 0 else ("Tomorrow" if shift == 1 else "Yesterday" if shift == -1 else t.strftime("%a"))
                dl.setText(f"{rel} · {t.strftime('%b %d')}")
            except Exception:
                tl.setText("--:--")

    def _fetch_weather(self):
        wloc = self.W.store.S["weather"]
        self._worker = WeatherWorker(wloc["lat"], wloc["lon"])
        self._worker.done.connect(self._set_weather)
        self._worker.start()
        self.W.weather_at = _time.time()

    def _maybe_fetch(self):
        if _time.time() - getattr(self.W, "weather_at", 0) > 1800:
            self._fetch_weather()

    def _set_weather(self, d):
        if not d:
            if not getattr(self.W, "weather_cache", None):
                self._w_temp.setText("Unavailable")
            return
        self.W.weather_cache = d
        self.W.weather_at = _time.time()
        unit = self.W.store.S.get("temp_unit", "C")
        conv = (lambda c: c) if unit == "C" else (lambda c: round(c * 9 / 5 + 32))
        suffix = "°C" if unit == "C" else "°F"
        self._w_name.setText(self.W.store.S["weather"]["name"])
        self._w_icon.setText(weather_sym(d.get("code", 0)))
        self._w_temp.setText(f"{conv(d['temp'])}{suffix}")
        self._w_desc.setText(WMO_CODES.get(d.get("code", 0), ""))
        self._w_extra.setText(f"Feels {conv(d.get('feels', d['temp']))}° · Humidity {d.get('hum', 0)}% · Wind {d.get('wind', 0)} km/h")
        if d.get("sunrise"):
            self._w_sun.setText(f"Sunrise {d['sunrise']} · Sunset {d['sunset']}")
        # forecast cards
        while self._fc_row.count():
            it = self._fc_row.takeAt(0)
            if it.widget():
                it.widget().hide(); it.widget().deleteLater()
        for day in d.get("daily", [])[:6]:
            f = QFrame()
            f.setStyleSheet(card(12))
            vl = QVBoxLayout(f)
            vl.setContentsMargins(10, 10, 10, 10)
            vl.setSpacing(2)
            try:
                dt = datetime.strptime(day["date"], "%Y-%m-%d")
                lab = "Today" if day is d["daily"][0] else dt.strftime("%a")
            except Exception:
                lab = ""
            vl.addWidget(L(lab, 11, C["t3"], bold=True, align=Qt.AlignCenter))
            ic = QLabel(weather_sym(day["code"]))
            ic.setAlignment(Qt.AlignCenter)
            ic.setStyleSheet(f"font-size:20px;color:{C['accent']};background:transparent;border:none;")
            vl.addWidget(ic)
            rng = L(f"{conv(day['hi'])}° / {conv(day['lo'])}°", 12, bold=True, align=Qt.AlignCenter)
            vl.addWidget(rng)
            if day.get("pop"):
                vl.addWidget(L(f"{day['pop']}% rain", 10, C["t4"], align=Qt.AlignCenter))
            self._fc_row.addWidget(f, 1)
        self._fc_row.addStretch(0)


# ═══════════════════════════════════════════════════════
#  TIMERS PAGE — timers, stopwatch, alarms
# ═══════════════════════════════════════════════════════
def alarm_next_dt(a, now=None):
    now = now or datetime.now()
    su = a.get("snooze_until", 0) or 0
    if su and su > now.timestamp():
        return datetime.fromtimestamp(su)
    hh, mm = hm_to_min(a.get("time", "07:00")) // 60, hm_to_min(a.get("time", "07:00")) % 60
    repeat = a.get("repeat") or []
    for off in range(0, 8):
        d = now.date() + timedelta(days=off)
        cand = datetime(d.year, d.month, d.day, hh, mm)
        if off == 0 and not repeat:
            # one-off: today if still ahead, else tomorrow
            if cand > now:
                return cand
            continue
        if repeat and d.weekday() in repeat and cand > now:
            return cand
        if not repeat and off == 1:
            return cand
    return None


def repeat_summary(rep):
    if not rep:
        return "Once"
    if len(rep) == 7:
        return "Every day"
    if rep == [0, 1, 2, 3, 4]:
        return "Mon–Fri"
    if rep == [5, 6]:
        return "Weekends"
    return " ".join(DAYS_SHORT[d][0] if d != 1 else "Tu" for d in sorted(rep))


class TimersPage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.W = win
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._cards = {}   # timer id -> widget dict
        self._sw_ms = 0
        self._sw_t0 = 0
        self._sw_on = False
        self._laps = []
        self.missed_on_load = []
        self._build()
        self._render_all_timers()
        self._refresh_alarms()
        QTimer(self, timeout=self._tick, interval=200).start()

    # ---------- shell ----------
    def _build(self):
        vl = QVBoxLayout(self)
        vl.setContentsMargins(0, 0, 0, 0)
        vl.setSpacing(0)
        tb = QTabBar()
        for t in ("Timers", "Stopwatch", "Alarms"):
            tb.addTab(f"  {t}  ")
        tb.setStyleSheet(f"""QTabBar::tab{{background:transparent;color:{C['t3']};
            padding:12px 10px;font-size:13px;font-weight:500;border:none;
            border-bottom:2px solid transparent;margin-right:4px;}}
            QTabBar::tab:selected{{color:{C['accent']};border-bottom:2px solid {C['accent']};}}
            QTabBar::tab:hover{{color:{C['t1']};}}""")
        tb.currentChanged.connect(lambda i: self._st.setCurrentIndex(i))
        self._tabbar = tb
        vl.addWidget(tb)
        vl.addWidget(sep())
        self._st = QStackedWidget()
        self._st.addWidget(self._build_timers())
        self._st.addWidget(self._build_sw())
        self._st.addWidget(self._build_alarms())
        vl.addWidget(self._st, 1)

    def show_tab(self, i):
        self._tabbar.setCurrentIndex(i)
        self._st.setCurrentIndex(i)

    def focus_new_timer(self):
        self.show_tab(0)
        self._nl.setFocus()

    # ---------- timers ----------
    def _build_timers(self):
        w = QWidget()
        root = QVBoxLayout(w)
        root.setContentsMargins(24, 16, 24, 16)
        root.setSpacing(12)
        ic = QFrame(); ic.setStyleSheet(card(14))
        il = QHBoxLayout(ic)
        il.setContentsMargins(16, 12, 16, 12)
        il.setSpacing(10)
        self._nh = QSpinBox(); self._nh.setRange(0, 99); self._nh.setFixedWidth(60)
        self._nm = QSpinBox(); self._nm.setRange(0, 59); self._nm.setFixedWidth(60)
        self._ns = QSpinBox(); self._ns.setRange(0, 59); self._ns.setFixedWidth(60)
        for sb in (self._nh, self._nm, self._ns):
            sb.setStyleSheet(inp_style(8))
            sb.setAlignment(Qt.AlignCenter)
        self._nm.setValue(5)
        for sb, lx in [(self._nh, "Hours"), (self._nm, "Minutes"), (self._ns, "Seconds")]:
            vb = QVBoxLayout(); vb.setSpacing(2)
            vb.addWidget(L(lx, 10, C["t4"], align=Qt.AlignCenter))
            vb.addWidget(sb)
            il.addLayout(vb)
        self._nl = QLineEdit()
        self._nl.setPlaceholderText("Timer name")
        self._nl.setStyleSheet(inp_style(8))
        self._nl.returnPressed.connect(self._add_timer)
        il.addWidget(self._nl, 1)
        ab = QPushButton("+ Add timer")
        ab.setStyleSheet(btn_primary(h=38, r=9, fs=13))
        ab.clicked.connect(self._add_timer)
        il.addWidget(ab)
        root.addWidget(ic)

        pr = QHBoxLayout(); pr.setSpacing(7)
        for lx, s in [("1 min", 60), ("5 min", 300), ("10 min", 600),
                      ("25 min", 1500), ("45 min", 2700), ("1 hr", 3600)]:
            b = QPushButton(lx)
            b.setStyleSheet(btn_chip(False, 28))
            b.clicked.connect(lambda _, v=s: (self._nh.setValue(v // 3600),
                                              self._nm.setValue((v % 3600) // 60),
                                              self._ns.setValue(v % 60)))
            pr.addWidget(b)
        pr.addStretch()
        root.addLayout(pr)

        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setStyleSheet("QScrollArea{background:transparent;border:none;}")
        self._tctr = QWidget()
        self._tctr.setStyleSheet("background:transparent;")
        self._tlay = QVBoxLayout(self._tctr)
        self._tlay.setSpacing(10)
        self._tlay.setAlignment(Qt.AlignTop)
        sc.setWidget(self._tctr)
        root.addWidget(sc, 1)
        return w

    def _timers(self):
        return self.W.store.data["timers"]

    def timer_remaining(self, t):
        if t.get("state") == "running":
            return max(0.0, (t.get("deadline", 0) or 0) - _time.time())
        return float(t.get("remaining", t.get("total", 0)))

    def _add_timer(self):
        tot = self._nh.value() * 3600 + self._nm.value() * 60 + self._ns.value()
        if tot == 0:
            return
        name = self._nl.text().strip() or f"Timer {len(self._timers()) + 1}"
        t = {"id": new_id(), "name": name, "total": tot, "remaining": float(tot),
             "state": "idle", "deadline": 0,
             "color": SUBJ_COLS[len(self._timers()) % len(SUBJ_COLS)]}
        self._timers().append(t)
        self.W.store.save_soon()
        self._render_timer(t)
        self._nh.setValue(0); self._nm.setValue(0); self._ns.setValue(0)
        self._nl.clear()
        self._nl.setFocus()

    def _render_all_timers(self):
        while self._tlay.count():
            it = self._tlay.takeAt(0)
            if it.widget():
                it.widget().hide(); it.widget().deleteLater()
        self._cards = {}
        # timers that finished while the app was closed
        for t in self._timers():
            if t.get("state") == "running" and self.timer_remaining(t) <= 0:
                t["state"] = "done"; t["remaining"] = 0; t["deadline"] = 0
                self.missed_on_load.append(t["name"])
            self._render_timer(t)
        if self.missed_on_load:
            self.W.store.save_soon()

    def _render_timer(self, t):
        col = t["color"]
        card_w = QFrame()
        card_w.setStyleSheet(card(16))
        hl = QHBoxLayout(card_w)
        hl.setContentsMargins(18, 14, 18, 14)
        hl.setSpacing(16)
        ring = RingWidget(112)
        hl.addWidget(ring)
        info = QVBoxLayout()
        info.setSpacing(6)
        info.addWidget(L(t["name"], 15, bold=True))
        sub = L("", 12, C["t3"])
        info.addWidget(sub)
        pb = QProgressBar()
        pb.setRange(0, 1000)
        pb.setFixedHeight(4)
        pb.setTextVisible(False)
        pb.setStyleSheet(f"QProgressBar{{background:{C['s3']};border-radius:2px;border:none;}}"
                         f"QProgressBar::chunk{{background:{col};border-radius:2px;}}")
        info.addWidget(pb)
        hl.addLayout(info, 1)

        br = QVBoxLayout(); br.setSpacing(7); br.setAlignment(Qt.AlignCenter)
        play = QPushButton("▶")
        play.setFixedSize(44, 44)
        play.setCursor(Qt.PointingHandCursor)
        play.setStyleSheet(f"QPushButton{{background:{C['accent_solid']};border:none;border-radius:22px;"
                           f"color:{C['accent_text']};font-size:15px;}}"
                           f"QPushButton:hover{{background:{hex_rgba(C['accent_solid'], 230)};}}")
        play.clicked.connect(lambda _, tid=t["id"]: self._ttoggle(tid))
        plus = QPushButton("+1 min")
        plus.setCursor(Qt.PointingHandCursor)
        plus.setStyleSheet(btn_ghost(28, 8, 11))
        plus.clicked.connect(lambda _, tid=t["id"]: self._tplus(tid))
        row2 = QHBoxLayout(); row2.setSpacing(7)
        rst = QPushButton("Reset")
        rst.setFixedSize(52, 30)
        rst.setCursor(Qt.PointingHandCursor)
        rst.setStyleSheet(btn_ghost(30, 8, 11))
        rst.setToolTip("Reset timer")
        rst.clicked.connect(lambda _, tid=t["id"]: self._treset(tid))
        dl = QPushButton("✕")
        dl.setFixedSize(30, 30)
        dl.setCursor(Qt.PointingHandCursor)
        dl.setStyleSheet(f"QPushButton{{background:transparent;border:1px solid {C['border2']};"
                         f"border-radius:15px;color:{C['t4']};font-size:11px;}}"
                         f"QPushButton:hover{{background:{C['danger']};color:#fff;border-color:{C['danger']};}}")
        dl.clicked.connect(lambda _, tid=t["id"]: self._tdel(tid))
        row2.addWidget(rst); row2.addWidget(dl); row2.addStretch()
        br.addWidget(play); br.addWidget(plus); br.addLayout(row2)
        hl.addLayout(br)
        self._tlay.addWidget(card_w)
        self._cards[t["id"]] = {"ring": ring, "pb": pb, "sub": sub, "play": play,
                                "card": card_w, "timer": t}
        self._update_timer_card(t)

    def _update_timer_card(self, t):
        w = self._cards.get(t["id"])
        if not w:
            return
        rem = self.timer_remaining(t)
        total = t.get("total", 0) or 1
        col = t["color"]
        if rem <= 10 and t["state"] == "running":
            col = C["danger"]
        elif rem <= 60 and t["state"] == "running":
            col = C["warn"]
        w["ring"].set(fmt_hms_secs(rem), "", rem / total if total else 0, col)
        w["pb"].setValue(int(1000 * rem / total) if total else 0)
        if t["state"] == "running":
            end_dt = datetime.fromtimestamp(t.get("deadline", 0))
            w["sub"].setText(f"Ends {end_dt.strftime('%H:%M:%S')} · of {fmt_hms_secs(total)}")
            w["play"].setText("❚❚")
            w["play"].setStyleSheet(f"QPushButton{{background:{C['warn']};border:none;border-radius:22px;"
                                    f"color:#1A1206;font-size:13px;}}")
        elif t["state"] == "done":
            w["sub"].setText("Finished")
            w["play"].setText("▶")
            w["play"].setStyleSheet(f"QPushButton{{background:{C['danger']};border:none;border-radius:22px;"
                                    f"color:#fff;font-size:15px;}}")
        else:
            label = "Paused" if rem < total else "Ready"
            w["sub"].setText(f"{label} · {fmt_hms_secs(total)} total")
            w["play"].setText("▶")
            w["play"].setStyleSheet(f"QPushButton{{background:{C['accent_solid']};border:none;border-radius:22px;"
                                    f"color:{C['accent_text']};font-size:15px;}}")

    def _get_timer(self, tid):
        for t in self._timers():
            if t["id"] == tid:
                return t
        return None

    def _ttoggle(self, tid):
        t = self._get_timer(tid)
        if not t:
            return
        if t["state"] == "running":
            t["remaining"] = self.timer_remaining(t)
            t["state"] = "idle"; t["deadline"] = 0
        else:
            rem = self.timer_remaining(t)
            if rem <= 0:
                rem = float(t["total"])
                t["remaining"] = rem
            t["deadline"] = _time.time() + rem
            t["state"] = "running"
        self.W.store.save_soon()
        self._update_timer_card(t)

    def _tplus(self, tid):
        t = self._get_timer(tid)
        if not t:
            return
        if t["state"] == "running":
            t["deadline"] = (t.get("deadline", 0) or 0) + 60
            t["total"] = t.get("total", 0) + 60
        else:
            t["remaining"] = self.timer_remaining(t) + 60
            t["total"] = t.get("total", 0) + 60
            if t["state"] == "done":
                t["state"] = "idle"
        self.W.store.save_soon()
        self._update_timer_card(t)

    def _treset(self, tid):
        t = self._get_timer(tid)
        if not t:
            return
        t["state"] = "idle"; t["deadline"] = 0
        t["remaining"] = float(t["total"])
        self.W.store.save_soon()
        self._update_timer_card(t)

    def _tdel(self, tid):
        t = self._get_timer(tid)
        if not t:
            return
        self._timers().remove(t)
        w = self._cards.pop(tid, None)
        if w:
            w["card"].hide()
            w["card"].deleteLater()
        self.W.store.save_soon()

    def _finish_timer(self, t):
        t["state"] = "done"; t["remaining"] = 0; t["deadline"] = 0
        self.W.store.save_soon()
        self._update_timer_card(t)
        self.W.N.alarm(f"{t['name']} finished", "Timer complete", "timer")

    def _tick(self):
        self._sw_tick_ui()
        for t in list(self._timers()):
            if t.get("state") == "running":
                if self.timer_remaining(t) <= 0:
                    self._finish_timer(t)
                else:
                    self._update_timer_card(t)

    # ---------- stopwatch ----------
    def _build_sw(self):
        w = QWidget()
        root = QVBoxLayout(w)
        root.setContentsMargins(28, 20, 28, 18)
        root.setSpacing(16)
        root.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
        card_w = QFrame(); card_w.setStyleSheet(card(18))
        cl = QVBoxLayout(card_w)
        cl.setContentsMargins(28, 24, 28, 24)
        cl.setSpacing(18)
        cl.setAlignment(Qt.AlignCenter)
        self._sw_ring = RingWidget(196)
        self._sw_ring.set("00:00.000", "", 1.0, C["accent"])
        cl.addWidget(self._sw_ring, alignment=Qt.AlignCenter)
        br = QHBoxLayout(); br.setSpacing(12); br.setAlignment(Qt.AlignCenter)
        self._sw_play = QPushButton("▶  Start")
        self._sw_play.setFixedHeight(46)
        self._sw_play.setMinimumWidth(132)
        self._sw_play.setCursor(Qt.PointingHandCursor)
        self._sw_play.setStyleSheet(btn_primary(h=46, r=12, fs=14))
        self._sw_play.clicked.connect(self._sw_toggle)
        lap_b = QPushButton("Lap")
        lap_b.setStyleSheet(btn_ghost(46, 12, 13))
        lap_b.clicked.connect(self._sw_lap)
        rst_b = QPushButton("Reset")
        rst_b.setStyleSheet(btn_ghost(46, 12, 13))
        rst_b.clicked.connect(self._sw_reset)
        cp_b = QPushButton("Copy laps")
        cp_b.setStyleSheet(btn_ghost(46, 12, 13))
        cp_b.clicked.connect(self._sw_copy)
        br.addWidget(self._sw_play); br.addWidget(lap_b); br.addWidget(rst_b); br.addWidget(cp_b)
        cl.addLayout(br)
        root.addWidget(card_w)
        self._lap_lw = QListWidget()
        self._lap_lw.setStyleSheet(
            f"QListWidget{{background:{C['s1']};border:1px solid {C['border']};border-radius:12px;"
            f"color:{C['t1']};font-size:13px;padding:4px;}}"
            f"QListWidget::item{{padding:8px 14px;border-radius:6px;}}"
            f"QListWidget::item:selected{{background:{C['s3']};}}")
        self._lap_lw.setMaximumHeight(180)
        root.addWidget(self._lap_lw)
        root.addWidget(L("Press L to record a lap while the stopwatch tab is open.", 11, C["t4"]))
        sc = QShortcut(QKeySequence("L"), w)
        sc.setContext(Qt.WidgetWithChildrenShortcut)
        sc.activated.connect(self._sw_lap_shortcut)
        return w

    def _sw_lap_shortcut(self):
        if self._st.currentIndex() != 1:
            return
        fw = QApplication.focusWidget()
        if isinstance(fw, (QLineEdit, QTextEdit, QSpinBox)):
            return
        self._sw_lap()

    def sw_now_ms(self):
        if self._sw_on:
            return self._sw_ms + int((_time.time() * 1000) - self._sw_t0)
        return self._sw_ms

    def _sw_tick_ui(self):
        if hasattr(self, "_sw_ring"):
            self._sw_ring.set(fmt_ms(self.sw_now_ms()), "", 1.0, C["accent"])

    def _sw_toggle(self):
        if self._sw_on:
            self._sw_ms = self.sw_now_ms()
            self._sw_on = False
            self._sw_t0 = 0
            self._sw_play.setText("▶  Resume")
            self._sw_play.setStyleSheet(btn_primary(h=46, r=12, fs=14))
        else:
            self._sw_t0 = int(_time.time() * 1000)
            self._sw_on = True
            self._sw_play.setText("❚❚  Stop")
            self._sw_play.setStyleSheet(btn_primary(C["danger"], 46, 12, 14))
        self._sw_tick_ui()

    def _sw_lap(self):
        if not self._sw_on:
            return
        self._laps.append(self.sw_now_ms())
        self._render_laps()

    def _render_laps(self):
        self._lap_lw.clear()
        splits = []
        prev = 0
        for ms in self._laps:
            splits.append(ms - prev)
            prev = ms
        best = min(splits) if splits else None
        worst = max(splits) if splits else None
        for i in range(len(self._laps) - 1, -1, -1):
            ms = self._laps[i]
            tag = ""
            if len(splits) > 1:
                if splits[i] == best:
                    tag = "  · fastest split"
                elif splits[i] == worst:
                    tag = "  · slowest split"
            item = QListWidgetItem(f"Lap {i + 1:02d}    {fmt_ms(ms)}    (+{fmt_ms(splits[i])}){tag}")
            self._lap_lw.addItem(item)

    def _sw_copy(self):
        if not self._laps:
            return
        prev = 0
        lines = []
        for i, ms in enumerate(self._laps):
            lines.append(f"Lap {i + 1:02d}  {fmt_ms(ms)}  (+{fmt_ms(ms - prev)})")
            prev = ms
        QApplication.clipboard().setText("\n".join(lines))
        self.W.N.toast("Laps copied", f"{len(lines)} laps on the clipboard", "stopwatch")

    def _sw_reset(self):
        self._sw_on = False
        self._sw_ms = 0
        self._sw_t0 = 0
        self._laps = []
        self._lap_lw.clear()
        self._sw_play.setText("▶  Start")
        self._sw_play.setStyleSheet(btn_primary(h=46, r=12, fs=14))
        self._sw_tick_ui()

    def sw_capture(self):
        return {"ms": self.sw_now_ms(), "on": self._sw_on, "laps": list(self._laps),
                "t0": int(_time.time() * 1000) if self._sw_on else 0}

    def sw_restore(self, st):
        if not st:
            return
        self._laps = list(st.get("laps", []))
        self._sw_ms = int(st.get("ms", 0))
        if st.get("on"):
            self._sw_t0 = int(_time.time() * 1000)
            self._sw_on = True
            self._sw_play.setText("❚❚  Stop")
            self._sw_play.setStyleSheet(btn_primary(C["danger"], 46, 12, 14))
            # sw_now_ms uses _sw_ms baseline captured at restore time minus elapsed? handled:
            # _sw_ms already includes time up to capture; t0 reset here keeps continuity.
        self._render_laps()
        self._sw_tick_ui()

    # ---------- alarms ----------
    def _build_alarms(self):
        w = QWidget()
        root = QVBoxLayout(w)
        root.setContentsMargins(24, 16, 24, 16)
        root.setSpacing(12)
        ac = QFrame(); ac.setStyleSheet(card(14))
        al = QVBoxLayout(ac)
        al.setContentsMargins(16, 12, 16, 12)
        al.setSpacing(10)
        row = QHBoxLayout(); row.setSpacing(12)
        self._ate = QTimeEdit()
        self._ate.setDisplayFormat("hh:mm AP")
        self._ate.setTime(QTime.currentTime().addSecs(300))
        self._ate.setStyleSheet(inp_style(9))
        self._ate.setFixedWidth(132)
        self._ale = QLineEdit()
        self._ale.setPlaceholderText("Alarm label")
        self._ale.setStyleSheet(inp_style(9))
        self._ale.returnPressed.connect(self._add_alarm)
        aab = QPushButton("+ Set alarm")
        aab.setStyleSheet(btn_primary(h=38, r=10, fs=13))
        aab.clicked.connect(self._add_alarm)
        row.addWidget(self._ate); row.addWidget(self._ale, 1); row.addWidget(aab)
        al.addLayout(row)
        rep_row = QHBoxLayout(); rep_row.setSpacing(6)
        rep_row.addWidget(L("Repeat", 12, C["t3"]))
        self._rep_chips = []
        for d in range(7):
            b = QPushButton(["M", "Tu", "W", "Th", "F", "Sa", "Su"][d])
            b.setFixedSize(34, 30)
            b.setCheckable(True)
            b.setChecked(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _, btn=b: self._chip_style(btn))
            self._chip_style(b)
            self._rep_chips.append(b)
            rep_row.addWidget(b)
        rep_row.addWidget(L("None selected means once", 11, C["t4"]))
        rep_row.addStretch()
        al.addLayout(rep_row)
        root.addWidget(ac)

        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setStyleSheet("QScrollArea{background:transparent;border:none;}")
        self._actr = QWidget()
        self._actr.setStyleSheet("background:transparent;")
        self._alay = QVBoxLayout(self._actr)
        self._alay.setSpacing(8)
        self._alay.setAlignment(Qt.AlignTop)
        sc.setWidget(self._actr)
        root.addWidget(sc, 1)
        return w

    def _chip_style(self, b):
        if b.isChecked():
            b.setStyleSheet(f"QPushButton{{background:{C['accent_solid']};color:{C['accent_text']};"
                            f"border:none;border-radius:8px;font-size:12px;font-weight:600;}}")
        else:
            b.setStyleSheet(f"QPushButton{{background:{C['s2']};color:{C['t3']};border:1px solid {C['border2']};"
                            f"border-radius:8px;font-size:12px;}}"
                            f"QPushButton:hover{{color:{C['t1']};}}")

    def _alarms(self):
        return self.W.store.data["alarms"]

    def _add_alarm(self):
        t = self._ate.time().toString("HH:mm")
        label = self._ale.text().strip() or "Alarm"
        rep = [i for i, b in enumerate(self._rep_chips) if b.isChecked()]
        self._alarms().append({"id": new_id(), "label": label, "time": t,
                                "enabled": True, "repeat": rep,
                                "last_fired": "", "snooze_until": 0})
        self.W.store.save_soon()
        self._refresh_alarms()
        self._ale.clear()
        self.W.N.toast("Alarm set", f"{label} · {fmt_hm(hm_to_min(t), self.W.store.S.get('hour24', False))}", "bell")

    def _refresh_alarms(self):
        while self._alay.count():
            it = self._alay.takeAt(0)
            if it.widget():
                it.widget().hide(); it.widget().deleteLater()
        hour24 = self.W.store.S.get("hour24", False)
        now = datetime.now()
        for a in self._alarms():
            row = QFrame(); row.setStyleSheet(card(14))
            rl = QHBoxLayout(row)
            rl.setContentsMargins(18, 10, 18, 10)
            rl.setSpacing(14)
            tog = switch(bool(a.get("enabled", True)))
            tog.toggled.connect(lambda on, aid=a["id"]: self._toggle_alarm(aid, on))
            rl.addWidget(tog)
            tl = QLabel(fmt_hm(hm_to_min(a["time"]), hour24))
            tl.setStyleSheet(f"font-size:24px;font-weight:300;"
                             f"color:{C['t1'] if a.get('enabled', True) else C['t4']};"
                             f"background:transparent;border:none;")
            rl.addWidget(tl)
            mid = QVBoxLayout(); mid.setSpacing(1)
            mid.addWidget(L(a["label"], 13, C["t2"] if a.get("enabled", True) else C["t4"]))
            nxt = alarm_next_dt(a, now) if a.get("enabled", True) else None
            sub_txt = repeat_summary(a.get("repeat") or [])
            if a.get("snooze_until"):
                sub_txt += " · snoozed"
            elif nxt:
                if nxt.date() == now.date():
                    sub_txt += f" · today {nxt.strftime('%H:%M')}"
                elif (nxt.date() - now.date()).days == 1:
                    sub_txt += " · tomorrow"
                else:
                    sub_txt += f" · next {nxt.strftime('%a')}"
            mid.addWidget(L(sub_txt, 11, C["t4"]))
            rl.addLayout(mid, 1)
            eb = QPushButton("Edit")
            eb.setStyleSheet(btn_ghost(30, 8, 11))
            eb.clicked.connect(lambda _, aid=a["id"]: self._alarm_dialog(aid))
            rl.addWidget(eb)
            dl = QPushButton("✕")
            dl.setFixedSize(28, 28)
            dl.setCursor(Qt.PointingHandCursor)
            dl.setStyleSheet(f"QPushButton{{background:{C['s3']};color:{C['t4']};border:none;border-radius:14px;font-size:10px;}}"
                             f"QPushButton:hover{{background:{C['danger']};color:#fff;}}")
            dl.clicked.connect(lambda _, aid=a["id"]: self._del_alarm(aid))
            rl.addWidget(dl)
            self._alay.addWidget(row)
        if not self._alarms():
            self._alay.addWidget(L("No alarms yet. Set one above.", 12, C["t4"]))

    def _alarm_by_id(self, aid):
        for a in self._alarms():
            if a["id"] == aid:
                return a
        return None

    def _toggle_alarm(self, aid, on):
        a = self._alarm_by_id(aid)
        if a:
            a["enabled"] = bool(on)
            self.W.store.save_soon()
            self._refresh_alarms()

    def _del_alarm(self, aid):
        a = self._alarm_by_id(aid)
        if a:
            self._alarms().remove(a)
            self.W.store.save_soon()
            self._refresh_alarms()

    def snooze_alarm(self, alarm, mins):
        alarm["snooze_until"] = _time.time() + mins * 60
        alarm["enabled"] = True
        self.W.store.save_soon()
        self._refresh_alarms()
        self.W.N.toast("Alarm snoozed", f"{alarm['label']} in {mins} minutes", "bell")

    def _alarm_dialog(self, aid):
        a = self._alarm_by_id(aid)
        if not a:
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("Edit alarm")
        dlg.setMinimumWidth(340)
        dlg.setStyleSheet(f"QDialog{{background:{C['s1']};border-radius:16px;}}" + inp_style(10))
        vl = QVBoxLayout(dlg)
        vl.setContentsMargins(24, 22, 24, 22)
        vl.setSpacing(12)
        vl.addWidget(L("Edit alarm", 16, bold=True))
        frm = QFormLayout(); frm.setSpacing(10)
        te = QTimeEdit()
        te.setDisplayFormat("hh:mm AP")
        hh, mm = divmod(hm_to_min(a["time"]), 60)
        te.setTime(QTime(hh, mm))
        le = QLineEdit(a["label"])
        frm.addRow(L("Time", 12), te)
        frm.addRow(L("Label", 12), le)
        vl.addLayout(frm)
        rep_row = QHBoxLayout(); rep_row.setSpacing(6)
        rep_row.addWidget(L("Repeat", 12))
        chips = []
        for d in range(7):
            b = QPushButton(["M", "Tu", "W", "Th", "F", "Sa", "Su"][d])
            b.setFixedSize(34, 30)
            b.setCheckable(True)
            b.setChecked(d in (a.get("repeat") or []))
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _, btn=b: self._chip_style(btn))
            self._chip_style(b)
            chips.append(b)
            rep_row.addWidget(b)
        vl.addLayout(rep_row)
        br = QHBoxLayout(); br.setSpacing(10)
        cb = QPushButton("Cancel"); cb.setStyleSheet(btn_ghost()); cb.clicked.connect(dlg.reject)
        sv = QPushButton("Save"); sv.setStyleSheet(btn_primary())
        def save():
            a["time"] = te.time().toString("HH:mm")
            a["label"] = le.text().strip() or "Alarm"
            a["repeat"] = [i for i, b in enumerate(chips) if b.isChecked()]
            a["snooze_until"] = 0
            a["last_fired"] = ""
            self.W.store.save_soon()
            self._refresh_alarms()
            dlg.accept()
        sv.clicked.connect(save)
        br.addWidget(cb); br.addWidget(sv)
        vl.addLayout(br)
        dlg.exec()


# ═══════════════════════════════════════════════════════
#  FOCUS PAGE — presets, custom sessions, real history
# ═══════════════════════════════════════════════════════
def build_schedule(work_min, break_min, cycles, long_min=None):
    phases = []
    for i in range(cycles):
        phases.append(("Focus", work_min * 60, False))
        is_last = i == cycles - 1
        bmin = (long_min if (is_last and long_min) else break_min)
        phases.append(("Long break" if is_last and long_min else "Break", bmin * 60, True))
    return phases


FOCUS_PRESETS = {
    "pomodoro": {"name": "Pomodoro", "desc": "25 minutes on, 5 minutes off. "
                 "Four rounds, then a longer break to reset.",
                 "work": 25, "break": 5, "cycles": 4, "long": 15},
    "deep": {"name": "Deep work", "desc": "52 minutes on, 10 minutes off. "
             "Built for coding and hard problem sets.",
             "work": 52, "break": 10, "cycles": 3, "long": 20},
    "reading": {"name": "Reading", "desc": "40 minutes on, 10 minutes off. "
                "Steady pace for chapters and papers.",
                "work": 40, "break": 10, "cycles": 3, "long": 20},
}


def streak_days(history):
    streak = 0
    d = date.today()
    if d.strftime("%Y-%m-%d") not in history:
        d -= timedelta(days=1)
    while history.get(d.strftime("%Y-%m-%d"), 0) >= 1:
        streak += 1
        d -= timedelta(days=1)
    return streak


class FocusPage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.W = win
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._mode = None
        self._sched = []
        self._phase = 0
        self._rem = 0.0
        self._deadline = 0.0
        self._on = False
        self._tick_count = 0
        self._build_home_stack()
        QTimer(self, timeout=self._tick, interval=500).start()
        self._update_stats()

    # ---------- home ----------
    def _build_home_stack(self):
        self._stack = QStackedWidget()
        self._stack.setStyleSheet("background:transparent;")
        self._home_w = self._build_home()
        self._session_w = self._build_session()
        self._stack.addWidget(self._home_w)
        self._stack.addWidget(self._session_w)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._stack)

    def _build_home(self):
        w = QWidget()
        root = QVBoxLayout(w)
        root.setContentsMargins(28, 20, 28, 18)
        root.setSpacing(14)
        root.addWidget(L("Focus", 24, bold=True))
        root.addWidget(L("Timed work sessions with breaks built in", 13, C["t3"]))

        # stats card
        sf = QFrame(); sf.setStyleSheet(card(14))
        sl = QHBoxLayout(sf)
        sl.setContentsMargins(22, 14, 22, 14)
        sl.setSpacing(0)
        self._stat_labels = {}
        for lx, key in [("Today", "today"), ("Goal", "goal"), ("Streak", "streak"), ("Sessions", "sess")]:
            vb = QVBoxLayout(); vb.setSpacing(3)
            vl = QLabel("0")
            vl.setAlignment(Qt.AlignCenter)
            vl.setStyleSheet(f"font-size:25px;font-weight:300;color:{C['t1']};background:transparent;border:none;")
            vb.addWidget(vl)
            vb.addWidget(L(lx, 10, C["t3"], align=Qt.AlignCenter))
            sl.addLayout(vb, 1)
            self._stat_labels[key] = vl
            if lx != "Sessions":
                d = QFrame(); d.setFrameShape(QFrame.VLine)
                d.setStyleSheet(f"background:{C['border2']};max-width:1px;border:none;")
                sl.addWidget(d)
        root.addWidget(sf)

        # last 7 days
        bf = QFrame(); bf.setStyleSheet(card(14))
        bl = QVBoxLayout(bf)
        bl.setContentsMargins(22, 14, 22, 12)
        bl.setSpacing(6)
        bl.addWidget(L("Last 7 days", 12, C["t3"], bold=True))
        self._bars = FocusBars()
        bl.addWidget(self._bars)
        root.addWidget(bf)

        # preset cards
        cards = QHBoxLayout(); cards.setSpacing(12)
        for key, m in FOCUS_PRESETS.items():
            cf = QFrame()
            cf.setStyleSheet(card(16))
            cl = QVBoxLayout(cf)
            cl.setContentsMargins(20, 18, 20, 18)
            cl.setSpacing(8)
            head = QHBoxLayout(); head.setSpacing(10)
            glyph = QLabel("◎")
            glyph.setStyleSheet(f"font-size:20px;color:{C['accent']};background:transparent;border:none;")
            head.addWidget(glyph)
            head.addWidget(L(m["name"], 16, bold=True), 1)
            cl.addLayout(head)
            dl = L(m["desc"], 12, C["t3"])
            dl.setWordWrap(True)
            cl.addWidget(dl)
            sched = build_schedule(m["work"], m["break"], m["cycles"], m["long"])
            total = sum(s for _, s, _ in sched) // 60
            cl.addWidget(L(f"{m['work']} min focus · {m['break']} min breaks · {total} min total",
                           11, C["accent"]))
            sb = QPushButton(f"Start {m['name']}")
            sb.setStyleSheet(btn_primary(h=40, r=11, fs=13))
            sb.clicked.connect(lambda _, k=key: self._start_preset(k))
            cl.addWidget(sb)
            cards.addWidget(cf, 1)
        root.addLayout(cards)

        # custom card
        cu = QFrame(); cu.setStyleSheet(card(14))
        cul = QHBoxLayout(cu)
        cul.setContentsMargins(20, 12, 20, 12)
        cul.setSpacing(12)
        cul.addWidget(L("Custom session", 14, bold=True))
        cust = self.W.store.data["focus"].get("custom", {"work": 40, "break": 10, "cycles": 3})
        self._cu_work = self._mini_spin(cust.get("work", 40), 1, 240, "work min")
        self._cu_break = self._mini_spin(cust.get("break", 10), 1, 90, "break min")
        self._cu_cycles = self._mini_spin(cust.get("cycles", 3), 1, 12, "rounds")
        self._cu_start = QPushButton("Start custom")
        self._cu_start.setStyleSheet(btn_primary(h=38, r=10, fs=13))
        self._cu_start.clicked.connect(self._start_custom)
        for spin, lab in [(self._cu_work, "Work (min)"), (self._cu_break, "Break (min)"), (self._cu_cycles, "Rounds")]:
            vb = QVBoxLayout(); vb.setSpacing(2)
            vb.addWidget(L(lab, 10, C["t4"]))
            vb.addWidget(spin)
            cul.addLayout(vb)
        cul.addWidget(self._cu_start)
        cul.addStretch()
        root.addWidget(cu)
        root.addStretch()
        return w

    def _mini_spin(self, val, lo, hi, _lab):
        s = QSpinBox()
        s.setRange(lo, hi)
        s.setValue(val)
        s.setFixedWidth(90)
        s.setStyleSheet(inp_style(8))
        s.setAlignment(Qt.AlignCenter)
        return s

    def _update_stats(self):
        f = self.W.store.data["focus"]
        hist = f.get("history", {})
        today = hist.get(date.today().strftime("%Y-%m-%d"), 0)
        goal = self.W.store.S.get("focus_goal_min", 120)
        self._stat_labels["today"].setText(f"{int(today)} min")
        self._stat_labels["goal"].setText(f"{goal} min")
        _sd = streak_days(hist)
        self._stat_labels["streak"].setText(f"{_sd} day" if _sd == 1 else f"{_sd} days")
        self._stat_labels["sess"].setText(str(f.get("sessions", 0)))
        vals = []
        for off in range(6, -1, -1):
            d = date.today() - timedelta(days=off)
            vals.append((DAYS_SHORT[d.weekday()][0], float(hist.get(d.strftime("%Y-%m-%d"), 0))))
        if hasattr(self, "_bars"):
            self._bars.set_values(vals)

    # ---------- session ----------
    def _build_session(self):
        w = QWidget()
        root = QVBoxLayout(w)
        root.setContentsMargins(28, 16, 28, 16)
        root.setSpacing(14)
        tr = QHBoxLayout()
        back = QPushButton("← Back")
        back.setStyleSheet(btn_ghost(32, 8, 12))
        back.clicked.connect(self._go_home)
        tr.addWidget(back)
        tr.addStretch()
        self._f_mode = L("", 13, C["accent"], bold=True)
        tr.addWidget(self._f_mode)
        root.addLayout(tr)

        mc = QFrame(); mc.setStyleSheet(card(18))
        mcl = QVBoxLayout(mc)
        mcl.setContentsMargins(28, 20, 28, 20)
        mcl.setSpacing(12)
        mcl.setAlignment(Qt.AlignCenter)
        br = QHBoxLayout(); br.setAlignment(Qt.AlignCenter)
        self._f_badge = QLabel("Focus")
        self._f_badge.setStyleSheet(f"font-size:11px;font-weight:600;padding:4px 14px;border-radius:11px;")
        br.addWidget(self._f_badge)
        mcl.addLayout(br)
        self._f_ring = RingWidget(172)
        mcl.addWidget(self._f_ring, alignment=Qt.AlignCenter)
        self._f_pb = QProgressBar()
        self._f_pb.setRange(0, 1000)
        self._f_pb.setFixedHeight(4)
        self._f_pb.setTextVisible(False)
        self._f_pb.setStyleSheet(
            f"QProgressBar{{background:{C['s3']};border-radius:2px;border:none;}}"
            f"QProgressBar::chunk{{background:{C['accent']};border-radius:2px;}}")
        mcl.addWidget(self._f_pb)
        self._f_tip = L("", 11, C["t4"], align=Qt.AlignCenter)
        mcl.addWidget(self._f_tip)
        bb = QHBoxLayout(); bb.setSpacing(12); bb.setAlignment(Qt.AlignCenter)
        self._f_play = QPushButton("▶  Start")
        self._f_play.setFixedHeight(48)
        self._f_play.setMinimumWidth(140)
        self._f_play.setStyleSheet(btn_primary(h=48, r=13, fs=14))
        self._f_play.clicked.connect(self._f_toggle)
        skip = QPushButton("Skip phase")
        skip.setStyleSheet(btn_ghost(48, 12, 13))
        skip.clicked.connect(lambda: self._next(False))
        end = QPushButton("End session")
        end.setStyleSheet(btn_ghost(48, 12, 13))
        end.clicked.connect(self._go_home)
        bb.addWidget(self._f_play); bb.addWidget(skip); bb.addWidget(end)
        mcl.addLayout(bb)
        root.addWidget(mc)

        root.addWidget(L("Session timeline", 11, C["t3"]))
        self._f_tl = QHBoxLayout(); self._f_tl.setSpacing(4)
        root.addLayout(self._f_tl)

        th = QHBoxLayout()
        th.addWidget(L("Tasks for this session", 12, C["t3"], bold=True))
        th.addStretch()
        root.addLayout(th)
        addrow = QHBoxLayout(); addrow.setSpacing(8)
        self._f_task_in = QLineEdit()
        self._f_task_in.setPlaceholderText("What are you working on?")
        self._f_task_in.setStyleSheet(inp_style(9))
        self._f_task_in.returnPressed.connect(self._add_task)
        addrow.addWidget(self._f_task_in, 1)
        atb = QPushButton("+ Add task")
        atb.setStyleSheet(btn_primary(h=34, r=9, fs=12))
        atb.clicked.connect(self._add_task)
        addrow.addWidget(atb)
        root.addLayout(addrow)
        self._f_tlay = QVBoxLayout(); self._f_tlay.setSpacing(2)
        root.addLayout(self._f_tlay)
        root.addStretch()
        return w

    def _start_preset(self, key):
        m = FOCUS_PRESETS[key]
        sched = build_schedule(m["work"], m["break"], m["cycles"], m["long"])
        self._begin(m["name"], sched, m["desc"])

    def start_quick(self, work_min):
        sched = build_schedule(work_min, 5, 1, None)
        sched = [("Focus", work_min * 60, False)]
        self._begin("Quick focus", sched, f"{work_min} minutes of uninterrupted work.")

    def _start_custom(self):
        work = self._cu_work.value()
        brk = self._cu_break.value()
        cycles = self._cu_cycles.value()
        cu = self.W.store.data["focus"].setdefault("custom", {})
        cu.update({"work": work, "break": brk, "cycles": cycles})
        self.W.store.save_soon()
        sched = build_schedule(work, brk, cycles, min(30, max(15, brk * 2)))
        self._begin("Custom session", sched,
                    f"{work} minutes on, {brk} minutes off, {cycles} rounds.")

    def _begin(self, name, sched, tip):
        self._mode = name
        self._sched = sched
        self._phase = 0
        self._on = False
        self._deadline = 0
        self._rem = float(sched[0][1])
        self._stack.setCurrentIndex(1)
        self._refresh_session_ui()
        self._render_tasks()

    def _refresh_session_ui(self):
        if not self._sched or self._phase >= len(self._sched):
            return
        pname, psecs, pbreak = self._sched[self._phase]
        self._f_mode.setText(self._mode or "")
        badge_txt = f"{'BREAK' if pbreak else 'FOCUS'}  ·  Phase {self._phase + 1} of {len(self._sched)}"
        self._f_badge.setText(f"  {badge_txt}  ")
        bg = C["warn"] if pbreak else C["accent"]
        self._f_badge.setStyleSheet(
            f"background:{hex_rgba(bg, 36)};color:{bg};"
            f"border-radius:11px;padding:4px 14px;font-size:11px;font-weight:600;")
        col = C["warn"] if pbreak else C["accent"]
        self._f_ring.set(fmt_hms_secs(self._rem), pname, self._rem / psecs if psecs else 0, col)
        self._f_pb.setValue(int(1000 * self._rem / psecs) if psecs else 0)
        self._f_tip.setText(f"{pname} for {fmt_duration(psecs)}" +
                            (". Step away from the screen." if pbreak else ". One task at a time."))
        self._f_play.setText("❚❚  Pause" if self._on else ("▶  Resume" if self._rem < psecs else "▶  Start"))
        while self._f_tl.count():
            it = self._f_tl.takeAt(0)
            if it.widget():
                it.widget().hide(); it.widget().deleteLater()
        for i, (pn, ps, pb) in enumerate(self._sched):
            seg = QFrame()
            seg.setFixedHeight(6)
            seg.setMinimumWidth(max(14, ps // 20))
            seg.setToolTip(f"{pn} · {fmt_duration(ps)}")
            if i == self._phase:
                seg.setStyleSheet(f"background:{C['accent']};border-radius:3px;border:none;")
            elif i < self._phase:
                seg.setStyleSheet(f"background:{hex_rgba(C['accent'], 110)};border-radius:3px;border:none;")
            else:
                tc = C["warn"] if pb else C["accent"]
                seg.setStyleSheet(f"background:{hex_rgba(tc, 46)};border:1px solid {hex_rgba(tc, 80)};border-radius:3px;")
            self._f_tl.addWidget(seg)
        self._f_tl.addStretch()

    def _f_toggle(self):
        if self._on:
            self._rem = max(0.0, self._deadline - _time.time())
            self._on = False
            self._deadline = 0
        else:
            if self._rem <= 0:
                self._rem = float(self._sched[self._phase][1])
            self._deadline = _time.time() + self._rem
            self._on = True
        self._refresh_session_ui()

    def _tick(self):
        if not self._on or not self._sched:
            return
        self._tick_count += 1
        rem = self._deadline - _time.time()
        _, _, pbreak = self._sched[self._phase]
        if not pbreak:
            hist = self.W.store.data["focus"].setdefault("history", {})
            key = date.today().strftime("%Y-%m-%d")
            hist[key] = hist.get(key, 0) + 0.5 / 60
            if self._tick_count % 30 == 0:
                self.W.store.save_soon()
        if rem <= 0:
            self._rem = 0.0
            self._next(True)
            return
        self._rem = rem
        pname, psecs, pb = self._sched[self._phase]
        col = C["warn"] if pb else C["accent"]
        self._f_ring.set(fmt_hms_secs(rem), pname, rem / psecs if psecs else 0, col)
        self._f_pb.setValue(int(1000 * rem / psecs) if psecs else 0)

    def _next(self, auto):
        was_break = self._sched[self._phase][2] if self._sched else False
        if not was_break and auto:
            f = self.W.store.data["focus"]
            f["sessions"] = f.get("sessions", 0) + 1
            self.W.store.save_soon()
        self._on = False
        self._deadline = 0
        if self._phase + 1 >= len(self._sched):
            if auto:
                self.W.N.toast("Session complete", "All phases done. Take a proper break.", "target")
                ring_start()
                QTimer.singleShot(600, ring_stop)
            self._go_home()
            return
        self._phase += 1
        pname, psecs, pbreak = self._sched[self._phase]
        self._rem = float(psecs)
        self._refresh_session_ui()
        if auto:
            self.W.N.alarm(f"{'Break time' if pbreak else 'Back to focus'}",
                           f"Next: {pname} · {fmt_duration(psecs)}", "target")

    def _go_home(self):
        if self._on:
            self._rem = max(0.0, self._deadline - _time.time())
        self._on = False
        self._deadline = 0
        self.W.store.save_soon()
        self._update_stats()
        self._stack.setCurrentIndex(0)

    # tasks
    def _tasks(self):
        return self.W.store.data["focus"].setdefault("tasks", [])

    def _add_task(self):
        txt = self._f_task_in.text().strip()
        if not txt:
            return
        self._tasks().append({"id": new_id(), "text": txt, "done": False})
        self.W.store.save_soon()
        self._f_task_in.clear()
        self._render_tasks()

    def _render_tasks(self):
        clear_layout(self._f_tlay)
        for t in self._tasks():
            row = QHBoxLayout()
            cb = QCheckBox(t["text"])
            cb.setChecked(bool(t.get("done")))
            cb.setStyleSheet(
                f"QCheckBox{{color:{C['t1']};font-size:13px;background:transparent;}}"
                f"QCheckBox::indicator{{width:17px;height:17px;border-radius:9px;"
                f"border:1.5px solid {C['border2']};background:transparent;}}"
                f"QCheckBox::indicator:checked{{background:{C['ok']};border-color:{C['ok']};}}")
            cb.toggled.connect(lambda on, tid=t["id"]: self._toggle_task(tid, on))
            row.addWidget(cb, 1)
            dl = QPushButton("✕")
            dl.setFixedSize(22, 22)
            dl.setCursor(Qt.PointingHandCursor)
            dl.setStyleSheet(f"QPushButton{{background:transparent;border:none;border-radius:11px;"
                             f"color:{C['t4']};font-size:9px;}}"
                             f"QPushButton:hover{{background:{C['danger']};color:#fff;}}")
            dl.clicked.connect(lambda _, tid=t["id"]: self._del_task(tid))
            row.addWidget(dl)
            self._f_tlay.addLayout(row)
        if not self._tasks():
            self._f_tlay.addWidget(L("No tasks yet. Add the one thing this session is for.", 12, C["t4"]))

    def _toggle_task(self, tid, on):
        for t in self._tasks():
            if t["id"] == tid:
                t["done"] = bool(on)
        self.W.store.save_soon()

    def _del_task(self, tid):
        tasks = self._tasks()
        for t in list(tasks):
            if t["id"] == tid:
                tasks.remove(t)
        self.W.store.save_soon()
        self._render_tasks()

    def capture(self):
        if not self._sched:
            return None
        rem = max(0.0, self._deadline - _time.time()) if self._on else self._rem
        return {"mode": self._mode, "sched": list(self._sched), "phase": self._phase,
                "rem": rem, "on": self._on,
                "tip": self._f_tip.text() if hasattr(self, "_f_tip") else ""}

    def restore(self, st):
        if not st or not st.get("sched"):
            return
        self._mode = st["mode"]
        self._sched = [tuple(x) for x in st["sched"]]
        self._phase = min(st.get("phase", 0), len(self._sched) - 1)
        self._rem = float(st.get("rem", self._sched[self._phase][1]))
        self._on = bool(st.get("on"))
        if self._on:
            self._deadline = _time.time() + self._rem
        self._stack.setCurrentIndex(1)
        self._refresh_session_ui()
        self._render_tasks()


# ═══════════════════════════════════════════════════════
#  TIMETABLE PAGE
# ═══════════════════════════════════════════════════════
class TimetablePage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.W = win
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._build()
        self.refresh()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 18, 24, 18)
        root.setSpacing(12)
        top = QHBoxLayout()
        top.addWidget(L("Timetable", 24, bold=True))
        top.addStretch()
        self._stats = L("", 12, C["t3"])
        top.addWidget(self._stats)
        top.addSpacing(12)
        imp = QPushButton("Import")
        imp.setStyleSheet(btn_ghost(34, 9, 12))
        imp.clicked.connect(self._import)
        top.addWidget(imp)
        exp = QPushButton("Export")
        exp.setStyleSheet(btn_ghost(34, 9, 12))
        exp.clicked.connect(self._export)
        top.addWidget(exp)
        ab = QPushButton("+ Add class")
        ab.setStyleSheet(btn_primary(h=36, r=10, fs=13))
        ab.clicked.connect(lambda: self.open_dialog())
        top.addWidget(ab)
        root.addLayout(top)
        self._warn = L("", 12, C["danger"])
        self._warn.setVisible(False)
        root.addWidget(self._warn)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setStyleSheet("QScrollArea{background:transparent;border:none;}")
        self._ctr = QWidget()
        self._ctr.setStyleSheet("background:transparent;")
        self._cols = QHBoxLayout(self._ctr)
        self._cols.setSpacing(6)
        self._cols.setContentsMargins(0, 0, 0, 0)
        self._cols.setAlignment(Qt.AlignTop)
        sc.setWidget(self._ctr)
        root.addWidget(sc, 1)

    def refresh(self):
        while self._cols.count():
            it = self._cols.takeAt(0)
            if it.widget():
                it.widget().hide(); it.widget().deleteLater()
        today = datetime.now().weekday()
        now_min = datetime.now().hour * 60 + datetime.now().minute
        hour24 = self.W.store.S.get("hour24", False)
        conflicts = self.W.store.conflicts()
        total_min = 0
        count = 0
        for day in range(7):
            self._cols.addWidget(self._make_col(day, today, now_min, hour24, conflicts), 1)
            for e in self.W.store.entries_for_day(day):
                total_min += hm_to_min(e["end"]) - hm_to_min(e["start"])
                count += 1
        h, m = divmod(total_min, 60)
        self._stats.setText(f"{count} classes a week · {h} h {m:02d} min" if h else
                            f"{count} classes a week · {m} min")
        if conflicts:
            self._warn.setText("Some classes overlap. The highlighted entries need fixing.")
            self._warn.setVisible(True)
        else:
            self._warn.setVisible(False)

    def _make_col(self, day, today, now_min, hour24, conflicts):
        is_today = day == today
        f = QFrame()
        f.setMinimumWidth(104)
        f.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        sty = card(14)
        if is_today:
            sty = (f"background:{hex_rgba(C['accent_solid'], 18)};border:1px solid {hex_rgba(C['accent'], 90)};"
                   f"border-radius:14px;")
        f.setStyleSheet(sty)
        fl = QVBoxLayout(f)
        fl.setContentsMargins(8, 10, 8, 10)
        fl.setSpacing(6)
        fl.setAlignment(Qt.AlignTop)
        hdr = QLabel(DAYS[day][:3].upper())
        hdr.setAlignment(Qt.AlignCenter)
        hdr.setStyleSheet(f"font-size:10px;font-weight:700;letter-spacing:1.5px;"
                          f"color:{C['accent'] if is_today else C['t3']};"
                          f"background:transparent;border:none;")
        fl.addWidget(hdr)
        fl.addWidget(sep())
        for e in self.W.store.entries_for_day(day):
            s, en = hm_to_min(e["start"]), hm_to_min(e["end"])
            col = e["color"]
            in_conflict = e["id"] in conflicts
            bord = C["danger"] if in_conflict else col
            ec = QFrame()
            ec.setStyleSheet(f"background:{hex_rgba(col, 30)};border:1px solid {hex_rgba(bord, 200)};"
                             f"border-left:3px solid {bord};border-radius:7px;")
            el = QVBoxLayout(ec)
            el.setContentsMargins(8, 6, 8, 6)
            el.setSpacing(2)
            sl = QLabel(e["subject"])
            sl.setStyleSheet(f"color:{col};font-size:12px;font-weight:600;background:transparent;border:none;")
            sl.setWordWrap(True)
            el.addWidget(sl)
            tl = QLabel(f"{fmt_hm(s, hour24)} – {fmt_hm(en, hour24)}")
            tl.setWordWrap(True)
            tl.setStyleSheet(f"color:{C['t3']};font-size:10px;background:transparent;border:none;")
            el.addWidget(tl)
            meta_bits = [b for b in [e.get("teacher", ""), e.get("room", "")] if b]
            if meta_bits:
                ml = QLabel(" · ".join(meta_bits))
                ml.setStyleSheet(f"color:{C['t4']};font-size:10px;background:transparent;border:none;")
                ml.setWordWrap(True)
                el.addWidget(ml)
            if is_today:
                if s <= now_min < en:
                    st_l = L(f"Now · {fmt_duration((en - now_min) * 60)} left", 10, C["accent"], bold=True)
                    el.addWidget(st_l)
                elif now_min < s:
                    el.addWidget(L(f"in {fmt_duration((s - now_min) * 60)}", 10, C["t4"]))
            br = QHBoxLayout(); br.setSpacing(4)
            eb = QPushButton("Edit")
            eb.setFixedHeight(18)
            eb.setCursor(Qt.PointingHandCursor)
            eb.setStyleSheet(btn_ghost(18, 4, 9))
            eb.clicked.connect(lambda _, en2=e: self.open_dialog(en2))
            db = QPushButton("✕")
            db.setFixedSize(18, 18)
            db.setCursor(Qt.PointingHandCursor)
            db.setStyleSheet(f"QPushButton{{background:transparent;color:{C['t4']};border:none;"
                             f"border-radius:9px;font-size:9px;}}"
                             f"QPushButton:hover{{background:{C['danger']};color:#fff;}}")
            db.clicked.connect(lambda _, en2=e: self._delete(en2))
            br.addWidget(eb); br.addWidget(db); br.addStretch()
            el.addLayout(br)
            fl.addWidget(ec)
        ab = QPushButton("+ Add")
        ab.setCursor(Qt.PointingHandCursor)
        ab.setStyleSheet(f"QPushButton{{background:transparent;color:{C['t4']};"
                         f"border:1px dashed {C['border2']};border-radius:7px;padding:4px;font-size:10px;}}"
                         f"QPushButton:hover{{color:{C['accent']};border-color:{C['accent']};}}")
        ab.clicked.connect(lambda _, d=day: self.open_dialog(day=d))
        fl.addWidget(ab)
        fl.addStretch()
        return f

    def _delete(self, entry):
        tt = self.W.store.data["timetable"]
        if entry in tt:
            tt.remove(entry)
            self.W.store.save_soon()
            self.refresh()
            self.W.N.toast("Class removed", entry.get("subject", ""), "grid")

    def open_dialog(self, entry=None, day=None):
        hour24 = self.W.store.S.get("hour24", False)
        dlg = QDialog(self)
        dlg.setWindowTitle("Class details")
        dlg.setMinimumWidth(380)
        dlg.setStyleSheet(f"QDialog{{background:{C['s1']};border-radius:16px;}}" + inp_style(10))
        vl = QVBoxLayout(dlg)
        vl.setContentsMargins(24, 22, 24, 22)
        vl.setSpacing(12)
        vl.addWidget(L("Class details", 16, bold=True))
        frm = QFormLayout(); frm.setSpacing(10)
        subj = QLineEdit(entry["subject"] if entry else "")
        subj.setPlaceholderText("Subject name")
        dcb = QComboBox()
        dcb.addItems(DAYS)
        if entry:
            dcb.setCurrentIndex(entry["day"])
        elif day is not None:
            dcb.setCurrentIndex(day)
        else:
            dcb.setCurrentIndex(datetime.now().weekday())
        fmt = "HH:mm" if hour24 else "hh:mm AP"
        st = QTimeEdit(); st.setDisplayFormat(fmt)
        et = QTimeEdit(); et.setDisplayFormat(fmt)
        if entry:
            sh, sm = divmod(hm_to_min(entry["start"]), 60)
            eh, em = divmod(hm_to_min(entry["end"]), 60)
            st.setTime(QTime(sh, sm)); et.setTime(QTime(eh, em))
        else:
            st.setTime(QTime(8, 0)); et.setTime(QTime(9, 0))
        teacher = QLineEdit(entry.get("teacher", "") if entry else "")
        teacher.setPlaceholderText("Optional")
        room = QLineEdit(entry.get("room", "") if entry else "")
        room.setPlaceholderText("Optional")
        frm.addRow(L("Subject", 12), subj)
        frm.addRow(L("Day", 12), dcb)
        tr = QHBoxLayout(); tr.addWidget(st); tr.addWidget(L("→", 12)); tr.addWidget(et)
        frm.addRow(L("Time", 12), tr)
        frm.addRow(L("Teacher", 12), teacher)
        frm.addRow(L("Room", 12), room)
        vl.addLayout(frm)
        color = [entry["color"] if entry else SUBJ_COLS[0]]
        cr = QHBoxLayout()
        cr.addWidget(L("Color", 12))
        swatches = []
        for colr in SUBJ_COLS:
            b = QPushButton()
            b.setFixedSize(22, 22)
            b.setCursor(Qt.PointingHandCursor)

            def _sw(sw=b, c=colr):
                sw.setStyleSheet(f"QPushButton{{background:{c};border-radius:11px;border:none;}}"
                                 f"QPushButton:hover{{border:2px solid {C['t1']};}}")
            _sw()
            def pick(_, c=colr):
                color[0] = c
                for swb, sc in swatches:
                    swb.setStyleSheet(
                        f"QPushButton{{background:{sc};border-radius:11px;"
                        f"border:{'2.5px solid ' + C['t1'] if sc == c else 'none'};}}"
                        f"QPushButton:hover{{border:2px solid {C['t1']};}}")
            b.clicked.connect(pick)
            swatches.append((b, colr))
            cr.addWidget(b)
        # mark initial selection
        for swb, sc in swatches:
            if sc == color[0]:
                swb.setStyleSheet(f"QPushButton{{background:{sc};border-radius:11px;border:2.5px solid {C['t1']};}}")
        cr.addStretch()
        vl.addLayout(cr)
        err = L("", 12, C["danger"])
        err.setWordWrap(True)
        vl.addWidget(err)
        br = QHBoxLayout(); br.setSpacing(10)
        cb2 = QPushButton("Cancel"); cb2.setStyleSheet(btn_ghost()); cb2.clicked.connect(dlg.reject)
        sv = QPushButton("Save class"); sv.setStyleSheet(btn_primary())

        def save():
            s_min = st.time().hour() * 60 + st.time().minute()
            e_min = et.time().hour() * 60 + et.time().minute()
            if e_min <= s_min:
                err.setText("End time must be after the start time.")
                return
            day_idx = dcb.currentIndex()
            for other in self.W.store.entries_for_day(day_idx):
                if entry and other["id"] == entry["id"]:
                    continue
                os_, oe = hm_to_min(other["start"]), hm_to_min(other["end"])
                if s_min < oe and e_min > os_:
                    err.setText(f"Overlaps with {other['subject']} "
                                f"({fmt_hm(os_, hour24)} – {fmt_hm(oe, hour24)}) on {DAYS[day_idx]}.")
                    return
            res = {"id": entry["id"] if entry else new_id(),
                   "subject": subj.text().strip() or "Class",
                   "day": day_idx,
                   "start": min_to_hm(s_min), "end": min_to_hm(e_min),
                   "teacher": teacher.text().strip(), "room": room.text().strip(),
                   "color": color[0]}
            tt = self.W.store.data["timetable"]
            if entry:
                idx = tt.index(entry)
                tt[idx] = res
            else:
                tt.append(res)
            self.W.store.save_soon()
            self.refresh()
            dlg.accept()
            self.W.N.toast("Class saved", f"{res['subject']} · {DAYS[day_idx]} {fmt_hm(s_min, hour24)}", "grid")
        sv.clicked.connect(save)
        br.addWidget(cb2); br.addWidget(sv)
        vl.addLayout(br)
        dlg.exec()

    # ---------- import / export ----------
    def _export(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export timetable", "timetable.json",
                                              "JSON files (*.json)")
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"timetable": self.W.store.data["timetable"]}, f, indent=2, ensure_ascii=False)
            self.W.N.toast("Timetable exported", path, "grid")
        except Exception as ex:
            self.W.N.toast("Export failed", str(ex), "grid")

    def _import(self):
        path, _ = QFileDialog.getOpenFileName(self, "Import timetable", "", "JSON files (*.json)")
        if not path:
            return
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            items = data.get("timetable", data if isinstance(data, list) else [])
            tt = self.W.store.data["timetable"]
            seen = {(e["subject"].lower(), e["day"], e["start"]) for e in tt}
            added = 0
            for e in items:
                key = (str(e.get("subject", "")).lower(), int(e.get("day", 0)), e.get("start", ""))
                if key in seen:
                    continue
                tt.append({"id": new_id(), "subject": e.get("subject", "Class"),
                           "day": int(e.get("day", 0)), "start": e.get("start", "08:00"),
                           "end": e.get("end", "09:00"), "teacher": e.get("teacher", ""),
                           "room": e.get("room", ""), "color": e.get("color", SUBJ_COLS[0])})
                seen.add(key)
                added += 1
            self.W.store.save_soon()
            self.refresh()
            self.W.N.toast("Import complete", f"{added} classes added", "grid")
        except Exception as ex:
            self.W.N.toast("Import failed", str(ex), "grid")


# ═══════════════════════════════════════════════════════
#  NOTES PAGE — cards, search, pinning, floating windows
# ═══════════════════════════════════════════════════════
class NotesPage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.W = win
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._floats = []
        self._build()
        self.refresh()

    def _notes(self):
        return self.W.store.data["notes"]

    def _visible_notes(self):
        q = self._search.text().strip().lower()
        items = list(self._notes())
        items.sort(key=lambda n: (0 if n.get("pinned") else 1))
        if q:
            items = [n for n in items if q in n.get("text", "").lower()]
        return items

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 20, 28, 20)
        root.setSpacing(12)
        top = QHBoxLayout()
        top.addWidget(L("Notes", 24, bold=True))
        top.addStretch()
        self._search = QLineEdit()
        self._search.setPlaceholderText("Search notes")
        self._search.setFixedWidth(220)
        self._search.setStyleSheet(inp_style(9))
        self._search.textChanged.connect(self.refresh)
        top.addWidget(self._search)
        pb = QPushButton("Pop all out")
        pb.setStyleSheet(btn_ghost(36))
        pb.clicked.connect(self._pop_all)
        top.addWidget(pb)
        nb = QPushButton("+ New note")
        nb.setStyleSheet(btn_primary(C["warn"], 36, 10, 13))
        nb.clicked.connect(self.add_note)
        top.addWidget(nb)
        root.addLayout(top)
        root.addWidget(L("The pop-out button floats a note as its own window. Pinned notes stay first.", 12, C["t4"]))
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setStyleSheet("QScrollArea{background:transparent;border:none;}")
        self._gw = QWidget()
        self._gw.setStyleSheet("background:transparent;")
        self._grid = QGridLayout(self._gw)
        self._grid.setSpacing(14)
        self._grid.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        sc.setWidget(self._gw)
        root.addWidget(sc, 1)

    def refresh(self):
        while self._grid.count():
            it = self._grid.takeAt(0)
            if it.widget():
                it.widget().hide(); it.widget().deleteLater()
        for i, n in enumerate(self._visible_notes()):
            self._grid.addWidget(self._note_card(n), i // 3, i % 3)
        if not self._notes():
            self._grid.addWidget(L("No notes yet. Create one and it stays here, autosaved.", 13, C["t3"]), 0, 0)
        elif not self._visible_notes():
            self._grid.addWidget(L("No notes match that search.", 13, C["t3"]), 0, 0)

    def _count_label(self, note):
        words = len(note.get("text", "").split())
        return f"{words} word{'s' if words != 1 else ''}"

    def refresh_count_labels(self):
        for lab in self.findChildren(QLabel):
            name = lab.objectName()
            if name.startswith("wc-"):
                nid = name[3:]
                note = next((n for n in self._notes() if n["id"] == nid), None)
                if note:
                    lab.setText(self._count_label(note))

    def _note_card(self, note):
        c = note["color"]
        f = QFrame()
        f.setFixedSize(246, 212)
        f.setStyleSheet(f"QFrame{{background:{hex_rgba(c, 28)};border:1px solid {hex_rgba(c, 130)};"
                        f"border-radius:15px;}}")
        fl = QVBoxLayout(f)
        fl.setContentsMargins(14, 10, 14, 10)
        fl.setSpacing(6)
        top = QHBoxLayout(); top.setSpacing(6)
        dot = QLabel("●")
        dot.setStyleSheet(f"color:{c};font-size:11px;background:transparent;border:none;")
        top.addWidget(dot)
        top.addWidget(L(note.get("timestamp", ""), 10, C["t4"]), 1)
        is_open = any(isinstance(w, FloatingNote) and w.note.get("id") == note["id"]
                      for w in QApplication.topLevelWidgets())
        pinb = QPushButton("Pinned" if note.get("pinned") else "Pin")
        pinb.setCursor(Qt.PointingHandCursor)
        pinb.setStyleSheet(btn_chip(bool(note.get("pinned")), 22))
        pinb.clicked.connect(lambda _, nid=note["id"]: self._toggle_pin(nid))
        top.addWidget(pinb)
        pb = QPushButton("Pop out" if not is_open else "Open")
        pb.setFixedSize(66, 22)
        pb.setCursor(Qt.PointingHandCursor)
        pb.setStyleSheet(btn_ghost(22, 6, 9))
        pb.clicked.connect(lambda _, nid=note["id"]: self._pop(nid))
        top.addWidget(pb)
        xb = QPushButton("✕")
        xb.setFixedSize(22, 22)
        xb.setCursor(Qt.PointingHandCursor)
        xb.setStyleSheet(f"QPushButton{{background:transparent;color:{C['t4']};border:none;border-radius:11px;font-size:10px;}}"
                         f"QPushButton:hover{{background:{C['danger']};color:#fff;}}")
        xb.clicked.connect(lambda _, nid=note["id"]: self._del(nid))
        top.addWidget(xb)
        fl.addLayout(top)
        txt = QTextEdit(note["text"])
        txt.setObjectName(f"ed-{note['id']}")
        txt.setStyleSheet(f"background:transparent;border:none;color:{C['t1']};font-size:13px;")
        txt.textChanged.connect(lambda te=txt, nid=note["id"]: self._upd(nid, te))
        fl.addWidget(txt, 1)
        foot = QHBoxLayout(); foot.setSpacing(4)
        for colr in NOTE_COLS:
            b = QPushButton()
            b.setFixedSize(14, 14)
            b.setCursor(Qt.PointingHandCursor)
            sel = colr == c
            b.setStyleSheet(f"QPushButton{{background:{colr};border-radius:7px;"
                            f"border:{'2px solid ' + C['t1'] if sel else 'none'};}}")
            b.clicked.connect(lambda _, nid=note["id"], cc=colr: self._recolor(nid, cc))
            foot.addWidget(b)
        foot.addStretch()
        wc = L(self._count_label(note), 10, C["t4"])
        wc.setObjectName(f"wc-{note['id']}")
        foot.addWidget(wc)
        fl.addLayout(foot)
        return f

    def _by_id(self, nid):
        return next((n for n in self._notes() if n["id"] == nid), None)

    def _upd(self, nid, te):
        n = self._by_id(nid)
        if n:
            n["text"] = te.toPlainText()
            self.W.store.save_soon()
            self.refresh_count_labels()

    def _recolor(self, nid, color):
        n = self._by_id(nid)
        if n:
            n["color"] = color
            for w in QApplication.topLevelWidgets():
                if isinstance(w, FloatingNote) and w.note.get("id") == nid:
                    w.note["color"] = color
                    w.fr.setStyleSheet(f"QFrame{{background:{color};border-radius:14px;border:none;}}")
            self.W.store.save_soon()
            self.refresh()

    def _toggle_pin(self, nid):
        n = self._by_id(nid)
        if n:
            n["pinned"] = not n.get("pinned", False)
            self.W.store.save_soon()
            self.refresh()

    def add_note(self):
        n = {"id": new_id(), "text": "", "color": NOTE_COLS[len(self._notes()) % len(NOTE_COLS)],
             "timestamp": datetime.now().strftime("%b %d, %H:%M"), "pinned": False, "float": None}
        self._notes().insert(0, n)
        self.W.store.save_soon()
        self._search.clear()
        self.refresh()
        ed = self.findChild(QTextEdit, f"ed-{n['id']}")
        if ed:
            ed.setFocus()

    def _del(self, nid):
        n = self._by_id(nid)
        if not n:
            return
        self._notes().remove(n)
        for w in list(QApplication.topLevelWidgets()):
            if isinstance(w, FloatingNote) and w.note.get("id") == nid:
                w.hide(); w.deleteLater()
        self.W.store.save_soon()
        self.refresh()

    def _pop(self, nid):
        n = self._by_id(nid)
        if not n:
            return
        for w in QApplication.topLevelWidgets():
            if isinstance(w, FloatingNote) and w.note.get("id") == nid:
                w.show(); w.raise_(); w.activateWindow()
                return
        fw = FloatingNote(self.W, n)
        fl = n.get("float") or {}
        if fl.get("x") is not None:
            fw.move(fl["x"], fl["y"])
        else:
            scr = QApplication.primaryScreen().availableGeometry()
            off = sum(1 for w in QApplication.topLevelWidgets() if isinstance(w, FloatingNote)) * 26
            fw.move(scr.center().x() - 126 + off, scr.center().y() - 109 + off)
        fw.show()
        fw.raise_()
        self._floats.append(fw)
        n["float_open"] = True
        self.W.store.save_soon()
        self.refresh()

    def _pop_all(self):
        for n in list(self._notes()):
            self._pop(n["id"])

    def restore_floats(self):
        for n in self._notes():
            if n.get("float_open"):
                self._pop(n["id"])


# ═══════════════════════════════════════════════════════
#  SETTINGS PAGE
# ═══════════════════════════════════════════════════════
class SettingsPage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.W = win
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._geo_results = []
        self._build()

    def _card(self, title, parent_layout):
        f = QFrame(); f.setStyleSheet(card(16))
        vl = QVBoxLayout(f)
        vl.setContentsMargins(22, 16, 22, 16)
        vl.setSpacing(10)
        vl.addWidget(L(title, 15, bold=True))
        parent_layout.addWidget(f)
        return vl

    def _row(self, vl, label, desc, widget):
        row = QHBoxLayout(); row.setSpacing(12)
        tb = QVBoxLayout(); tb.setSpacing(1)
        tb.addWidget(L(label, 13))
        if desc:
            tb.addWidget(L(desc, 11, C["t3"]))
        row.addLayout(tb, 1)
        row.addWidget(widget)
        vl.addLayout(row)
        return widget

    def _build(self):
        S = self.W.store.S
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setStyleSheet("QScrollArea{background:transparent;border:none;}")
        ctr = QWidget(); ctr.setStyleSheet("background:transparent;")
        root = QVBoxLayout(ctr)
        root.setContentsMargins(28, 20, 28, 20)
        root.setSpacing(14)
        root.addWidget(L("Settings", 24, bold=True))

        # appearance
        vl = self._card("Appearance", root)
        trow = QHBoxLayout(); trow.setSpacing(8)
        self._theme_btns = {}
        for name in ("dark", "light"):
            b = QPushButton("Dark" if name == "dark" else "Light")
            b.setCheckable(True)
            b.setChecked(S.get("theme", "dark") == name)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _, n=name: self.W.set_theme(n))
            self._theme_btns[name] = b
            trow.addWidget(b)
        self._restyle_theme_btns()
        self._row(vl, "Theme", "Applies everywhere, including floating windows", trow_widget(trow))
        arow = QHBoxLayout(); arow.setSpacing(8)
        self._accent_btns = {}
        for name in ACCENTS:
            solid = ACCENTS[name][S.get("theme", "dark")][1]
            b = QPushButton()
            b.setFixedSize(26, 26)
            b.setCursor(Qt.PointingHandCursor)
            b.setToolTip(name.capitalize())
            b.setStyleSheet(f"QPushButton{{background:{solid};border-radius:13px;"
                            f"border:{'2.5px solid ' + C['t1'] if S.get('accent') == name else 'none'};}}")
            b.clicked.connect(lambda _, n=name: self.W.set_accent(n))
            self._accent_btns[name] = b
            arow.addWidget(b)
            arow.addWidget(L(name.capitalize(), 12, C["t2"]))
            arow.addSpacing(6)
        arow.addStretch()
        self._row(vl, "Accent color", "Used for selection, rings and primary actions", trow_widget(arow))

        # clock
        vl = self._card("Clock", root)
        sw1 = switch(bool(S.get("hour24", False)))
        sw1.toggled.connect(lambda on: self.W.set_setting("hour24", bool(on)))
        self._row(vl, "24-hour time", "Off shows times like 2:30 PM", sw1)
        sw2 = switch(bool(S.get("show_seconds", True)))
        sw2.toggled.connect(lambda on: self.W.set_setting("show_seconds", bool(on)))
        self._row(vl, "Show seconds", "Digital and mini clocks", sw2)

        # weather
        vl = self._card("Weather and location", root)
        self._wloc_label = L(f"{S['weather']['name']}, {S['weather'].get('country', '')}", 13, C["t2"])
        self._row(vl, "Location", "Used for weather on Clock and Today", self._wloc_label)
        grow = QHBoxLayout(); grow.setSpacing(8)
        self._geo_in = QLineEdit()
        self._geo_in.setPlaceholderText("Search a city, e.g. Pokhara")
        self._geo_in.setStyleSheet(inp_style(9))
        self._geo_in.returnPressed.connect(self._geo_search)
        grow.addWidget(self._geo_in, 1)
        gb = QPushButton("Search")
        gb.setStyleSheet(btn_ghost(34, 9, 12))
        gb.clicked.connect(self._geo_search)
        grow.addWidget(gb)
        vl.addLayout(grow)
        self._geo_combo = QComboBox()
        self._geo_combo.setStyleSheet(inp_style(9))
        self._geo_combo.setVisible(False)
        vl.addWidget(self._geo_combo)
        applyb = QPushButton("Use this location")
        applyb.setStyleSheet(btn_primary(h=34, r=9, fs=12))
        applyb.setVisible(False)
        self._geo_apply = applyb
        applyb.clicked.connect(self._geo_apply_location)
        vl.addWidget(applyb)
        urow = QHBoxLayout(); urow.setSpacing(8)
        self._unit_btns = {}
        for u in ("C", "F"):
            b = QPushButton(f"°{u}")
            b.setCheckable(True)
            b.setChecked(S.get("temp_unit", "C") == u)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _, uu=u: self.W.set_setting("temp_unit", uu))
            self._unit_btns[u] = b
            urow.addWidget(b)
        self._restyle_unit_btns()
        self._row(vl, "Temperature unit", None, trow_widget(urow))

        # behaviour
        vl = self._card("Behaviour", root)
        for key, label, desc in [
            ("close_to_tray", "Close to tray", "Closing the window keeps TimeSuite running in the tray"),
            ("sound", "Alarm sound", "Chime when alarms and timers finish"),
            ("class_alerts", "Class alerts", "A heads-up 5 minutes before class and at the start"),
            ("mini_on_start", "Mini clock on start", "Show a floating mini clock when the app opens"),
        ]:
            sw = switch(bool(S.get(key, True)))
            sw.toggled.connect(lambda on, k=key: self.W.set_setting(k, bool(on)))
            self._row(vl, label, desc, sw)
        goal = QSpinBox()
        goal.setRange(10, 600)
        goal.setSingleStep(10)
        goal.setValue(int(S.get("focus_goal_min", 120)))
        goal.setFixedWidth(100)
        goal.setStyleSheet(inp_style(8))
        goal.setAlignment(Qt.AlignCenter)
        goal.setSuffix(" min")
        goal.valueChanged.connect(lambda v: self.W.set_setting("focus_goal_min", int(v)))
        self._row(vl, "Daily focus goal", "Shown on Today and Focus", goal)

        # data
        vl = self._card("Data", root)
        drow = QHBoxLayout(); drow.setSpacing(8)
        expb = QPushButton("Export all data")
        expb.setStyleSheet(btn_ghost(36, 10, 12))
        expb.clicked.connect(self._export_all)
        impb = QPushButton("Import all data")
        impb.setStyleSheet(btn_ghost(36, 10, 12))
        impb.clicked.connect(self._import_all)
        vl.addLayout(drow)
        drow.addWidget(expb); drow.addWidget(impb); drow.addStretch()
        vl.addWidget(L("Data is stored in ~/.timesuite/data.json and autosaves as you work.", 11, C["t4"]))
        rst = QPushButton("Reset everything")
        rst.setStyleSheet("QPushButton{background:transparent;color:#E86A63;border:1px solid rgba(232,106,99,0.4);"
                          "border-radius:10px;height:36px;font-size:12px;padding:0 14px;}"
                          "QPushButton:hover{background:rgba(232,106,99,0.12);}")
        rst.clicked.connect(self._reset_all)
        vl.addWidget(rst)

        vl = self._card("About", root)
        vl.addWidget(L(f"TimeSuite {APP_VERSION} · Clock, timers, focus, timetable and notes", 13, C["t2"]))
        vl.addWidget(L("Weather from Open-Meteo. No account, no tracking.", 12, C["t3"]))
        if getattr(self.W.store, "migrated", False):
            vl.addWidget(L("Your TimeSuite v3 data was migrated automatically. "
                           "The original file is kept as timesuite3_backup.json next to your data.", 12, C["t3"]))
        root.addStretch()
        sc.setWidget(ctr)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(sc)

    def _restyle_theme_btns(self):
        for name, b in self._theme_btns.items():
            b.setStyleSheet(btn_chip(b.isChecked(), 32))

    def _restyle_unit_btns(self):
        for u, b in self._unit_btns.items():
            b.setStyleSheet(btn_chip(b.isChecked(), 32))

    def _geo_search(self):
        q = self._geo_in.text().strip()
        if not q:
            return
        self._w = GeocodeWorker(q)
        self._w.done.connect(self._geo_results_ready)
        self._w.start()

    def _geo_results_ready(self, results):
        self._geo_results = results
        self._geo_combo.clear()
        if not results:
            self._geo_combo.addItem("No places found")
            self._geo_combo.setVisible(True)
            self._geo_apply.setVisible(False)
            return
        for r in results:
            bits = [r["name"]]
            if r.get("admin1"):
                bits.append(r["admin1"])
            if r.get("country"):
                bits.append(r["country"])
            self._geo_combo.addItem(", ".join(bits))
        self._geo_combo.setVisible(True)
        self._geo_apply.setVisible(True)

    def _geo_apply_location(self):
        idx = self._geo_combo.currentIndex()
        if idx < 0 or idx >= len(self._geo_results):
            return
        r = self._geo_results[idx]
        wloc = self.W.store.S["weather"]
        wloc.update({"name": r["name"], "country": r.get("country", ""),
                     "lat": r["lat"], "lon": r["lon"]})
        self.W.store.save_soon()
        self._wloc_label.setText(f"{r['name']}, {r.get('country', '')}")
        self.W.weather_cache = None
        self.W.weather_at = 0
        if hasattr(self.W, "page_clock"):
            self.W.page_clock._fetch_weather()
        self.W.N.toast("Location updated", f"Weather now shows {r['name']}", "clock")

    def _export_all(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export all TimeSuite data",
                                              "timesuite-data.json", "JSON files (*.json)")
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(self.W.store.data, f, indent=2, ensure_ascii=False)
            self.W.N.toast("Data exported", path, "clock")
        except Exception as ex:
            self.W.N.toast("Export failed", str(ex), "clock")

    def _import_all(self):
        path, _ = QFileDialog.getOpenFileName(self, "Import TimeSuite data", "", "JSON files (*.json)")
        if not path:
            return
        try:
            with open(path, encoding="utf-8") as f:
                raw = json.load(f)
            if not isinstance(raw, dict) or "settings" not in raw:
                raise ValueError("That file does not look like TimeSuite data")
            base = default_data()
            base.update({k: raw.get(k, v) for k, v in base.items()})
            st = base["settings"]; st.update(raw.get("settings", {}))
            base["focus"].update(raw.get("focus", {}))
            self.W.store.data = base
            self.W.store.save_now()
            apply_palette(base["settings"].get("theme", "dark"), base["settings"].get("accent", "blue"))
            self.W.rebuild_shell()
            self.W.N.toast("Data imported", "Everything was replaced with the file contents", "clock")
        except Exception as ex:
            self.W.N.toast("Import failed", str(ex), "clock")

    def _reset_all(self):
        if not self.W.confirm("Reset everything?",
                              "This deletes your timetable, notes, alarms, timers and focus history. "
                              "This cannot be undone."):
            return
        self.W.store.data = default_data()
        self.W.store.save_now()
        apply_palette("dark", "blue")
        self.W.rebuild_shell()
        self.W.N.toast("Reset complete", "TimeSuite is back to a fresh state", "clock")


def trow_widget(layout):
    w = QWidget()
    w.setStyleSheet("background:transparent;border:none;")
    w.setLayout(layout)
    return w


# ═══════════════════════════════════════════════════════
#  COMMAND PALETTE  (Ctrl+K)
# ═══════════════════════════════════════════════════════
class CommandPalette(QDialog):
    def __init__(self, win):
        super().__init__(win)
        self.W = win
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedWidth(580)
        self._actions = win.palette_actions()
        self._filtered = list(self._actions)
        fr = QFrame(self)
        fr.setStyleSheet(f"QFrame{{background:{C['s1']};border:1px solid {C['border2']};border-radius:14px;}}")
        vl = QVBoxLayout(fr)
        vl.setContentsMargins(14, 12, 14, 12)
        vl.setSpacing(8)
        self._in = QLineEdit()
        self._in.setPlaceholderText("Type a command")
        self._in.setStyleSheet(inp_style(10))
        self._in.textChanged.connect(self._filter)
        self._in.returnPressed.connect(self._run_current)
        vl.addWidget(self._in)
        self._list = QListWidget()
        self._list.setStyleSheet(
            f"QListWidget{{background:transparent;border:none;font-size:13px;color:{C['t1']};}}"
            f"QListWidget::item{{padding:9px 10px;border-radius:8px;}}"
            f"QListWidget::item:selected{{background:{C['s3']};}}")
        self._list.setFixedHeight(300)
        self._list.itemClicked.connect(lambda _: self._run_current())
        vl.addWidget(self._list)
        vl.addWidget(L("Enter to run · Esc to close · Ctrl+K anywhere", 11, C["t4"]))
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(fr)
        self.setFixedSize(580, 412)
        self._filter("")
        self._in.setFocus()
        scr = QApplication.primaryScreen().availableGeometry()
        self.move(scr.center().x() - self.width() // 2, scr.top() + 130)

    def _filter(self, text):
        toks = text.lower().split()
        self._filtered = [a for a in self._actions
                          if all(t in (a["title"] + " " + a["hint"]).lower() for t in toks)]
        self._list.clear()
        for a in self._filtered:
            self._list.addItem(f"{a['title']}    ·    {a['hint']}")
        if self._list.count():
            self._list.setCurrentRow(0)

    def _run_current(self):
        row = self._list.currentRow()
        if 0 <= row < len(self._filtered):
            fn = self._filtered[row]["fn"]
            self.close()
            QTimer.singleShot(0, fn)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.close()
        elif e.key() in (Qt.Key_Down, Qt.Key_Up):
            r = self._list.currentRow()
            r = r + (1 if e.key() == Qt.Key_Down else -1)
            r = max(0, min(self._list.count() - 1, r))
            self._list.setCurrentRow(r)
        else:
            super().keyPressEvent(e)


# ═══════════════════════════════════════════════════════
#  MAIN WINDOW
# ═══════════════════════════════════════════════════════
NAV_DEFS = [("today", "Today"), ("clock", "Clock"), ("stopwatch", "Timers"),
            ("target", "Focus"), ("grid", "Timetable"), ("note", "Notes")]


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("TimeSuite")
        self.setMinimumSize(1020, 660)
        self.resize(WIN_W, WIN_H)
        self.store = Store(self)
        self.store.load()
        apply_palette(self.store.S.get("theme", "dark"), self.store.S.get("accent", "blue"))
        self.weather_cache = None
        self.weather_at = 0
        self.minis = []
        self.tray = None
        self._force_quit = False
        self._class_alert_keys = set()
        self._tray_tip = ""
        self.N = Notifier(self)
        self._save_timer = QTimer(self, timeout=self.store.save_now, interval=500)
        self._save_timer.setSingleShot(True)
        self._build_shell()
        self._setup_tray()
        self._setup_shortcuts()
        self.setStyleSheet(css())
        # engine: alarms + class alerts every second
        QTimer(self, timeout=self._engine_tick, interval=1000).start()
        self._engine_tick()
        # restore floating windows and mini clocks
        if self.store.S.get("mini_on_start", True):
            for i in range(int(self.store.data.get("minis", 1))):
                self.spawn_mini(show=True)
        self.page_notes.restore_floats()
        if self.page_timers.missed_on_load:
            names = ", ".join(self.page_timers.missed_on_load)
            QTimer.singleShot(900, lambda: self.N.toast(
                "Timer finished while TimeSuite was closed", names, "timer"))
        if self.store.migrated:
            QTimer.singleShot(1400, lambda: self.N.toast(
                "Welcome to TimeSuite 4.0", "Your v3 timetable and notes were migrated", "clock"))

    # ---------- shell ----------
    def _build_shell(self):
        root = QWidget()
        root.setObjectName("root")
        hl = QHBoxLayout(root)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(0)

        # sidebar
        self.sidebar = QFrame()
        self.sidebar.setFixedWidth(212)
        sl = QVBoxLayout(self.sidebar)
        sl.setContentsMargins(12, 18, 12, 16)
        sl.setSpacing(3)
        logo_row = QHBoxLayout()
        logo_row.setContentsMargins(8, 0, 8, 14)
        logo_row.addWidget(L("TimeSuite", 17, bold=True))
        logo_row.addWidget(L(APP_VERSION, 10, C["t4"]))
        logo_row.addStretch()
        sl.addLayout(logo_row)
        self._nav = []
        for idx, (kind, label) in enumerate(NAV_DEFS):
            b = self._nav_button(kind, label, idx)
            self._nav.append((b, kind))
            sl.addWidget(b)
        sl.addStretch()
        self._mini_btn = self._side_button("plus", "Mini clock")
        self._mini_btn.clicked.connect(lambda: self.spawn_mini(show=True))
        sl.addWidget(self._mini_btn)
        self._theme_btn = self._side_button("sun", "Light mode")
        self._theme_btn.clicked.connect(self.toggle_theme)
        sl.addWidget(self._theme_btn)
        self._settings_btn = self._side_button("sliders", "Settings")
        self._settings_btn.clicked.connect(lambda: self._goto(6))
        sl.addWidget(self._settings_btn)
        hl.addWidget(self.sidebar)
        div = QFrame()
        div.setFixedWidth(1)
        div.setStyleSheet(f"background:{C['border']};")
        self._div = div
        hl.addWidget(div)

        # pages
        self._stk = QStackedWidget()
        self.page_today = TodayPage(self)
        self.page_clock = ClockPage(self)
        self.page_timers = TimersPage(self)
        self.page_focus = FocusPage(self)
        self.page_tt = TimetablePage(self)
        self.page_notes = NotesPage(self)
        self.page_settings = SettingsPage(self)
        for pg in (self.page_today, self.page_clock, self.page_timers,
                   self.page_focus, self.page_tt, self.page_notes, self.page_settings):
            pg.setObjectName("pagebg")
            self._stk.addWidget(pg)
        hl.addWidget(self._stk, 1)

        self.setCentralWidget(root)
        self._apply_sidebar_styles()
        self._sync_theme_button()
        self._goto(0)

    def _nav_button(self, kind, label, idx):
        b = QPushButton(label)
        b.setFixedHeight(38)
        b.setCheckable(True)
        b.setCursor(Qt.PointingHandCursor)
        b.setIcon(make_icon(kind, C["t2"], 48))
        b.setIconSize(QPixmap(20, 20).size())
        b.clicked.connect(lambda _, i=idx: self._goto(i))
        return b

    def _side_button(self, kind, label):
        b = QPushButton(label)
        b.setFixedHeight(34)
        b.setCursor(Qt.PointingHandCursor)
        b.setIcon(make_icon(kind, C["t3"], 48))
        b.setIconSize(QPixmap(18, 18).size())
        b.setStyleSheet(f"QPushButton{{background:transparent;color:{C['t3']};border:none;"
                        f"border-radius:9px;text-align:left;padding:0 12px;font-size:12px;}}"
                        f"QPushButton:hover{{background:{C['s3']};color:{C['t1']};}}")
        return b

    def _apply_sidebar_styles(self):
        self.sidebar.setStyleSheet(f"QFrame{{background:{C['sidebar']};border:none;}}")
        self._div.setStyleSheet(f"background:{C['border']};")

    def _sync_theme_button(self):
        dark = self.store.S.get("theme", "dark") == "dark"
        self._theme_btn.setText("Light mode" if dark else "Dark mode")
        self._theme_btn.setIcon(make_icon("sun" if dark else "moon", C["t3"], 48))
        self._theme_btn.setIconSize(QPixmap(18, 18).size())

    def _nav_style(self, btn, kind, active):
        btn.setIcon(make_icon(kind, C["accent"] if active else C["t2"], 48))
        btn.setIconSize(QPixmap(20, 20).size())
        if active:
            btn.setStyleSheet(f"QPushButton{{background:{C['s2']};color:{C['accent']};border:none;"
                              f"border-radius:10px;text-align:left;padding:0 12px;"
                              f"font-size:13px;font-weight:600;}}")
        else:
            btn.setStyleSheet(f"QPushButton{{background:transparent;color:{C['t2']};border:none;"
                              f"border-radius:10px;text-align:left;padding:0 12px;font-size:13px;}}"
                              f"QPushButton:hover{{background:{C['s3']};color:{C['t1']};}}")

    def _goto(self, idx):
        self._stk.setCurrentIndex(idx)
        for i, (b, kind) in enumerate(self._nav):
            b.setChecked(i == idx)
            self._nav_style(b, kind, i == idx)
        self._settings_btn.setStyleSheet(
            f"QPushButton{{background:{C['s2'] if idx == 6 else 'transparent'};"
            f"color:{C['accent'] if idx == 6 else C['t3']};border:none;border-radius:9px;"
            f"text-align:left;padding:0 12px;font-size:12px;"
            f"font-weight:{600 if idx == 6 else 400};}}"
            f"QPushButton:hover{{background:{C['s3']};color:{C['t1']};}}")
        if idx == 0:
            self.page_today.refresh()
        elif idx == 1:
            self.page_clock._tick()
        elif idx == 3:
            self.page_focus._update_stats()
        elif idx == 4:
            self.page_tt.refresh()

    def goto(self, idx):
        self._goto(idx)
        self.show()
        self.raise_()
        self.activateWindow()

    # ---------- theme / settings ----------
    def set_theme(self, theme):
        if self.store.S.get("theme") == theme:
            return
        self.store.S["theme"] = theme
        self.store.save_soon()
        apply_palette(theme, self.store.S.get("accent", "blue"))
        self.rebuild_shell()

    def toggle_theme(self):
        self.set_theme("light" if self.store.S.get("theme", "dark") == "dark" else "dark")

    def set_accent(self, name):
        if self.store.S.get("accent") == name:
            return
        self.store.S["accent"] = name
        self.store.save_soon()
        apply_palette(self.store.S.get("theme", "dark"), name)
        self.rebuild_shell()

    def set_setting(self, key, value):
        self.store.S[key] = value
        self.store.save_soon()
        if key in ("hour24", "show_seconds"):
            self.page_tt.refresh()
            self.page_today.refresh()
            self.page_timers._refresh_alarms()
            self.page_clock._tick()
            for m in self.minis:
                m._tick()
        elif key == "temp_unit":
            if self.weather_cache:
                self.page_clock._set_weather(self.weather_cache)
            self.page_today.refresh()
        elif key == "focus_goal_min":
            self.page_focus._update_stats()
            self.page_today.refresh()

    def rebuild_shell(self):
        idx = self._stk.currentIndex()
        focus_cap = self.page_focus.capture() if hasattr(self, "page_focus") else None
        sw_cap = self.page_timers.sw_capture() if hasattr(self, "page_timers") else None
        old = self.centralWidget()
        self._build_shell()
        self.setStyleSheet(css())
        if old is not None and old is not self.centralWidget():
            old.hide()
            old.deleteLater()
        self.page_timers.sw_restore(sw_cap)
        if focus_cap:
            self.page_focus.restore(focus_cap)
        for m in self.minis:
            m.restyle()
        if self.tray is not None:
            self.tray.setIcon(QIcon(make_pixmap("clock", 64, C["accent"])))
        self._goto(idx)

    # ---------- tray ----------
    def _setup_tray(self):
        if not QSystemTrayIcon.isSystemTrayAvailable():
            self.tray = None
            return
        self.tray = QSystemTrayIcon(self)
        self.tray.setIcon(QIcon(make_pixmap("clock", 64, C["accent"])))
        self.tray.setToolTip("TimeSuite")
        menu = QMenu()
        act_show = QAction("Show TimeSuite", self)
        act_show.triggered.connect(lambda: self.goto(self._stk.currentIndex()))
        menu.addAction(act_show)
        act_mini = QAction("New mini clock", self)
        act_mini.triggered.connect(lambda: self.spawn_mini(show=True))
        menu.addAction(act_mini)
        act_note = QAction("New note", self)

        def _new_note():
            self.goto(5)
            self.page_notes.add_note()
        act_note.triggered.connect(_new_note)
        menu.addAction(act_note)
        menu.addSeparator()
        act_quit = QAction("Quit TimeSuite", self)
        act_quit.triggered.connect(self._quit_app)
        menu.addAction(act_quit)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(lambda r: self._tray_activated(r) if r else None)
        self.tray.show()

    def _tray_activated(self, reason):
        if reason == QSystemTrayIcon.DoubleClick:
            if self.isVisible():
                self.hide()
            else:
                self.goto(self._stk.currentIndex())

    def _quit_app(self):
        self._force_quit = True
        self.store.save_now()
        if self.isVisible():
            self.close()
        else:
            self._final_close()

    def _final_close(self):
        ring_stop()
        self.store.save_now()
        for m in list(self.minis):
            try:
                m.hide(); m.deleteLater()
            except Exception:
                pass
        for w in list(QApplication.topLevelWidgets()):
            if isinstance(w, FloatingNote):
                try:
                    w._save_geom(); w.hide(); w.deleteLater()
                except Exception:
                    pass
        if self.tray is not None:
            self.tray.hide()
        QApplication.instance().quit()

    # ---------- shortcuts ----------
    def _setup_shortcuts(self):
        def sc(seq, fn):
            s = QShortcut(QKeySequence(seq), self)
            s.activated.connect(fn)
            return s
        sc("Ctrl+K", self.open_palette)
        for i in range(7):
            sc(f"Ctrl+{i + 1}", lambda _, ii=i: self._goto(ii))
        sc("Ctrl+,", lambda: self._goto(6))
        sc("Ctrl+N", lambda: (self._goto(5), self.page_notes.add_note()))
        sc("Ctrl+Q", self._quit_app)

    def open_palette(self):
        CommandPalette(self).exec()

    def palette_actions(self):
        acts = []
        for i, label in enumerate(["Today"] + [n for _, n in NAV_DEFS[1:]] + ["Settings"]):
            acts.append({"title": f"Go to {label}", "hint": f"Ctrl+{i + 1}",
                         "fn": lambda ii=i: self._goto(ii)})
        acts += [
            {"title": "New timer", "hint": "Timers", "fn": lambda: self.page_timers.focus_new_timer()},
            {"title": "Open stopwatch", "hint": "Timers", "fn": lambda: (self._goto(2), self.page_timers.show_tab(1))},
            {"title": "Set an alarm", "hint": "Alarms", "fn": lambda: (self._goto(2), self.page_timers.show_tab(2))},
            {"title": "Add a class", "hint": "Timetable", "fn": lambda: self.page_tt.open_dialog()},
            {"title": "New note", "hint": "Notes", "fn": lambda: (self._goto(5), self.page_notes.add_note())},
            {"title": "New mini clock", "hint": "Floating clock", "fn": lambda: self.spawn_mini(show=True)},
            {"title": "Toggle dark / light", "hint": "Appearance", "fn": self.toggle_theme},
            {"title": "Start 25 minute focus", "hint": "Focus", "fn": lambda: self.start_quick_focus(25)},
            {"title": "Start Pomodoro", "hint": "Focus", "fn": lambda: (self._goto(3), self.page_focus._start_preset("pomodoro"))},
            {"title": "Export all data", "hint": "Backup", "fn": lambda: (self._goto(6), self.page_settings._export_all())},
        ]
        return acts

    # ---------- helpers used by pages ----------
    def confirm(self, title, body):
        mb = QMessageBox(self)
        mb.setWindowTitle(title)
        mb.setText(body)
        mb.setIcon(QMessageBox.Question)
        mb.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
        mb.setDefaultButton(QMessageBox.No)
        mb.setStyleSheet(f"QMessageBox{{background:{C['s1']};color:{C['t1']};}}"
                         f"QMessageBox QPushButton{{min-width:84px;height:32px;border-radius:8px;}}")
        return mb.exec() == QMessageBox.Yes

    def start_quick_focus(self, mins):
        self._goto(3)
        self.page_focus.start_quick(mins)

    def spawn_mini(self, show=True):
        mc = MiniClock(self, offset=len(self.minis))
        self.minis.append(mc)
        self.store.data["minis"] = len(self.minis)
        self.store.save_soon()
        if show:
            mc.show()
        return mc

    def next_alarm_dt(self):
        now = datetime.now()
        best = None
        for a in self.store.data["alarms"]:
            if not a.get("enabled", True):
                continue
            cand = alarm_next_dt(a, now)
            if cand and (best is None or cand < best):
                best = cand
        return best

    # ---------- engine ----------
    def _engine_tick(self):
        now = datetime.now()
        hour24 = self.store.S.get("hour24", False)
        changed = False
        # alarms
        for a in self.store.data["alarms"]:
            su = a.get("snooze_until", 0) or 0
            fire = False
            if su and _time.time() >= su:
                a["snooze_until"] = 0
                a["last_fired"] = now.strftime("%Y-%m-%d %H:%M")
                fire = True
            elif a.get("enabled", True):
                rep = a.get("repeat") or []
                day_ok = (now.weekday() in rep) if rep else True
                if day_ok and a.get("time") == now.strftime("%H:%M"):
                    key = now.strftime("%Y-%m-%d ") + a["time"]
                    if a.get("last_fired") != key:
                        a["last_fired"] = key
                        fire = True
                        if not rep:
                            a["enabled"] = False
            if fire:
                changed = True
                self.N.alarm(a.get("label", "Alarm"),
                             f"Alarm · {fmt_hm(hm_to_min(a['time']), hour24)}",
                             "bell",
                             snooze_cb=lambda mins, al=a: self.page_timers.snooze_alarm(al, mins))
        if changed:
            self.store.save_soon()
            try:
                self.page_timers._refresh_alarms()
            except Exception:
                pass
        # class alerts
        if self.store.S.get("class_alerts", True):
            now_min = now.hour * 60 + now.minute
            for e in self.store.entries_for_day(now.weekday()):
                s = hm_to_min(e["start"])
                meta = " · ".join(b for b in [e.get("teacher", ""), e.get("room", "")] if b)
                for delta, verb in ((5, "in 5 minutes"), (0, "has started")):
                    if now_min == s - delta:
                        key = f"{now.strftime('%Y-%m-%d')}-{e['id']}-{delta}"
                        if key not in self._class_alert_keys:
                            self._class_alert_keys.add(key)
                            self.N.toast(f"{e['subject']} {verb}",
                                         meta or "Class starting soon",
                                         "grid", tray=True)
        # tray tooltip
        if self.tray is not None:
            entry, start_dt, state, end_dt = self.store.next_class(now)
            na = self.next_alarm_dt()
            parts = []
            if entry:
                parts.append(f"{entry['subject']} at {fmt_hm(hm_to_min(entry['start']), hour24)}"
                             if state == "next" else f"Now: {entry['subject']}")
            if na:
                parts.append(f"Alarm {na.strftime('%H:%M')}")
            tip = "TimeSuite" + (f" — {' · '.join(parts)}" if parts else "")
            if tip != self._tray_tip:
                self._tray_tip = tip
                self.tray.setToolTip(tip)

    def closeEvent(self, e):
        if self.store.S.get("close_to_tray", True) and self.tray is not None and not self._force_quit:
            e.ignore()
            self.hide()
            if not self.store.S.get("tray_hint_shown", False):
                self.store.S["tray_hint_shown"] = True
                self.store.save_soon()
                self.tray.showMessage("TimeSuite is in the tray",
                                     "Double-click the tray icon to reopen. Quit from the tray menu.",
                                     QSystemTrayIcon.Information, 5000)
            return
        self._force_quit = True
        super().closeEvent(e)
        self._final_close()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName("TimeSuite")
    app.setStyle("Fusion")
    app.setQuitOnLastWindowClosed(False)
    lock_path = os.path.join(os.path.expanduser("~"), ".timesuite", "instance.lock")
    os.makedirs(os.path.dirname(lock_path), exist_ok=True)
    lock = QLockFile(lock_path)
    lock.setStaleLockTime(1000)
    if not lock.tryLock(100):
        QMessageBox.information(
            None, "TimeSuite",
            "TimeSuite is already running. Look for its icon in the system tray, "
            "near the clock.")
        return 0
    win = MainWindow()
    win.show()
    globals()["_instance_lock"] = lock
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())

