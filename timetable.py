"""
TimeSuite v3  —  by Kaustup Dhakal
Silicon Valley quality clock app.
Psychology: Fitts's Law · Miller's Law · Zeigarnik Effect · Von Restorff
APIs: Open-Meteo weather (free, no key)
"""
import sys
import json
import os
import math
import threading
import random
from datetime import datetime, date
import urllib.request
import pytz
from PyQt5.QtWidgets import *
from PyQt5.QtCore import *
from PyQt5.QtGui import *

DATA = os.path.join(os.path.expanduser("~"), "timesuite3.json")
WIN_W, WIN_H = 1100, 720

# ── Kathmandu coordinates for weather ──────────────────────────────
LAT, LON = 27.7172, 85.3240
WMO_CODES = {0: "Clear", 1: "Mostly Clear", 2: "Partly Cloudy", 3: "Overcast",
             45: "Foggy", 48: "Icy Fog", 51: "Light Drizzle", 53: "Drizzle",
             55: "Heavy Drizzle", 61: "Light Rain", 63: "Rain", 65: "Heavy Rain",
             71: "Light Snow", 73: "Snow", 75: "Heavy Snow", 80: "Rain Showers",
             81: "Rain Showers", 82: "Heavy Showers", 95: "Thunderstorm",
             96: "Hail Storm", 99: "Hail Storm"}
WMO_ICON = {0: "☀", 1: "🌤", 2: "⛅", 3: "☁", 45: "🌫", 48: "🌫",
            51: "🌦", 53: "🌧", 55: "🌧", 61: "🌧", 63: "🌧", 65: "🌧",
            71: "🌨", 73: "❄", 75: "❄", 80: "🌦", 81: "🌧", 82: "⛈",
            95: "⛈", 96: "⛈", 99: "⛈"}

# ═══════════════════════════════════════════════════════
#  DESIGN SYSTEM
# ═══════════════════════════════════════════════════════
DARK = {
    "bg":      "#0c0c0e", "s1": "#141416", "s2": "#1c1c1f",
    "s3":      "#242428", "s4": "#2c2c32",
    "border":  "rgba(255,255,255,0.06)",
    "border2": "rgba(255,255,255,0.11)",
    "t1":      "#fafafa", "t2": "#a1a1aa",
    "t3":      "#71717a", "t4": "#3f3f46",
    "blue":    "#3b82f6", "green": "#22c55e",
    "amber":   "#f59e0b", "red": "#ef4444",
    "purple":  "#a855f7", "cyan": "#06b6d4",
    "pink":    "#ec4899", "sidebar": "#0e0e11",
    "sel":     "rgba(59,130,246,0.12)",
}
LIGHT = {
    "bg":      "#f8f8fa", "s1": "#ffffff", "s2": "#f4f4f6",
    "s3":      "#ececef", "s4": "#e4e4e8",
    "border":  "rgba(0,0,0,0.07)",
    "border2": "rgba(0,0,0,0.13)",
    "t1":      "#111113", "t2": "#52525b",
    "t3":      "#71717a", "t4": "#a1a1aa",
    "blue":    "#2563eb", "green": "#16a34a",
    "amber":   "#d97706", "red": "#dc2626",
    "purple":  "#9333ea", "cyan": "#0891b2",
    "pink":    "#db2777", "sidebar": "#f2f2f5",
    "sel":     "rgba(37,99,235,0.09)",
}
C = DARK


def css():
    return f"""
QWidget {{ font-family:'Segoe UI Variable','Segoe UI',Arial; color:{C['t1']}; }}
QMainWindow,QWidget#root {{ background:{C['bg']}; }}
QScrollBar:vertical   {{ background:transparent;width:5px;border-radius:2px; }}
QScrollBar::handle:vertical {{ background:{C['border2']};border-radius:2px;min-height:20px; }}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {{ height:0; }}
QScrollBar:horizontal {{ background:transparent;height:5px;border-radius:2px; }}
QScrollBar::handle:horizontal {{ background:{C['border2']};border-radius:2px; }}
QScrollBar::add-line:horizontal,QScrollBar::sub-line:horizontal {{ width:0; }}
QToolTip {{ background:{C['s2']};color:{C['t1']};border:1px solid {C['border2']};
    border-radius:7px;padding:5px 9px;font-size:12px; }}
"""

# ── Style helpers ─────────────────────────────────────


def card(r=14):
    return f"background:{C['s1']};border:1px solid {C['border']};border-radius:{r}px;"


def btn_primary(color=None, h=38, r=10, fs=13):
    bg = color or C['blue']
    return (f"QPushButton{{background:{bg};color:#fff;border:none;border-radius:{r}px;"
            f"height:{h}px;font-size:{fs}px;font-weight:600;padding:0 18px;}}"
            f"QPushButton:hover{{background:{bg}cc;}}"
            f"QPushButton:pressed{{background:{bg}99;}}")


def btn_ghost(h=34, r=10, fs=12):
    return (f"QPushButton{{background:transparent;color:{C['t2']};border:1px solid {C['border2']};"
            f"border-radius:{r}px;height:{h}px;font-size:{fs}px;padding:0 14px;}}"
            f"QPushButton:hover{{background:{C['s3']};color:{C['t1']};}}"
            f"QPushButton:pressed{{background:{C['s4']};}}")


def inp_style(r=10):
    return (f"QLineEdit,QTextEdit,QSpinBox,QTimeEdit,QComboBox{{"
            f"background:{C['s2']};color:{C['t1']};border:1px solid {C['border2']};"
            f"border-radius:{r}px;padding:7px 12px;font-size:13px;"
            f"selection-background-color:{C['blue']};}}"
            f"QLineEdit:focus,QTextEdit:focus,QSpinBox:focus,QTimeEdit:focus,QComboBox:focus{{"
            f"border:1.5px solid {C['blue']};}}"
            f"QSpinBox::up-button,QSpinBox::down-button{{width:18px;}}"
            f"QComboBox::drop-down{{border:none;width:22px;}}"
            f"QComboBox QAbstractItemView{{background:{C['s2']};color:{C['t1']};"
            f"selection-background-color:{C['blue']};border:1px solid {C['border2']};"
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
    f.setStyleSheet(
        f"background:{C['border']};max-height:1px;border:none;margin:0;")
    return f


ACCENT_CYCLE = ["blue", "green", "amber", "purple", "cyan", "pink", "red"]

# ═══════════════════════════════════════════════════════
#  AUDIO  —  winsound loop in thread, stops on event
# ═══════════════════════════════════════════════════════
_stop_ev = threading.Event()


def ring_start():
    _stop_ev.clear()

    def _run():
        pattern = [(523, 150), (659, 150), (784, 240), (0, 100),
                   (523, 150), (659, 150), (784, 300), (0, 400)]
        while not _stop_ev.is_set():
            try:
                import winsound
                for f, d in pattern:
                    if _stop_ev.is_set():
                        break
                    if f:
                        winsound.Beep(f, d)
                    else:
                        _stop_ev.wait(d/1000)
            except Exception:
                print('\a', end='', flush=True)
                _stop_ev.wait(1.0)
    threading.Thread(target=_run, daemon=True).start()


def ring_stop(): _stop_ev.set()

# ═══════════════════════════════════════════════════════
#  DISMISS OVERLAY
# ═══════════════════════════════════════════════════════


class DismissOverlay(QWidget):
    def __init__(self, title, body, icon="⏰", snooze_cb=None):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self._drag = None
        self._p = 0
        self._pd = 1
        self._snooze_cb = snooze_cb
        self.setFixedSize(360, 320)
        scr = QApplication.desktop().availableGeometry()
        self.move(scr.center().x()-180, scr.center().y()-160)
        self._build(title, body, icon)

    def _build(self, title, body, icon):
        self.fr = QFrame(self)
        self.fr.setGeometry(0, 0, 360, 320)
        self.fr.setStyleSheet(
            "QFrame{background:qlineargradient(x1:0,y1:0,x2:0,y2:1,"
            "stop:0 #13131c,stop:1 #18101f);"
            "border:1.5px solid rgba(139,92,246,0.3);border-radius:24px;}")
        vl = QVBoxLayout(self.fr)
        vl.setContentsMargins(26, 18, 26, 22)
        vl.setSpacing(0)

        # top bar
        tr = QHBoxLayout()
        tr.addStretch()
        xb = QPushButton("✕")
        xb.setFixedSize(24, 24)
        xb.setStyleSheet("QPushButton{background:rgba(255,255,255,0.08);border:none;"
                         "border-radius:12px;color:rgba(255,255,255,0.3);font-size:10px;}"
                         "QPushButton:hover{background:rgba(239,68,68,0.6);color:white;}")
        xb.clicked.connect(self._dismiss)
        tr.addWidget(xb)
        vl.addLayout(tr)
        vl.addSpacing(4)

        # icon
        self.ic = QLabel(icon)
        self.ic.setAlignment(Qt.AlignCenter)
        self.ic.setFixedSize(80, 80)
        self._set_ring(30)
        vl.addWidget(self.ic, alignment=Qt.AlignCenter)
        vl.addSpacing(14)

        # title
        tl = QLabel(title)
        tl.setAlignment(Qt.AlignCenter)
        tl.setWordWrap(True)
        tl.setStyleSheet(
            "font-size:19px;font-weight:700;color:#fafafa;background:transparent;border:none;")
        vl.addWidget(tl)
        vl.addSpacing(5)

        # body
        bl = QLabel(body)
        bl.setAlignment(Qt.AlignCenter)
        bl.setStyleSheet(
            "font-size:12px;color:#71717a;background:transparent;border:none;")
        vl.addWidget(bl)
        vl.addSpacing(4)

        # live clock
        self.ck = QLabel()
        self.ck.setAlignment(Qt.AlignCenter)
        self.ck.setStyleSheet("font-size:32px;font-weight:200;color:rgba(168,85,247,0.8);"
                              "letter-spacing:-1px;background:transparent;border:none;")
        vl.addWidget(self.ck)
        vl.addSpacing(16)

        # dismiss button (Fitts's Law: BIG)
        db = QPushButton("Dismiss")
        db.setFixedHeight(50)
        db.setStyleSheet("QPushButton{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,"
                         "stop:0 #7c3aed,stop:1 #4f46e5);color:white;border:none;"
                         "border-radius:14px;font-size:15px;font-weight:700;}"
                         "QPushButton:hover{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,"
                         "stop:0 #6d28d9,stop:1 #4338ca);}"
                         "QPushButton:pressed{background:rgba(109,40,217,0.8);}")
        db.clicked.connect(self._dismiss)
        vl.addWidget(db)

        if self._snooze_cb:
            vl.addSpacing(7)
            sb = QPushButton("Snooze 5 min")
            sb.setFixedHeight(32)
            sb.setStyleSheet("QPushButton{background:transparent;color:rgba(255,255,255,0.25);"
                             "border:1px solid rgba(255,255,255,0.09);border-radius:9px;font-size:11px;}"
                             "QPushButton:hover{color:rgba(255,255,255,0.55);"
                             "border-color:rgba(255,255,255,0.22);}")
            sb.clicked.connect(self._snooze)
            vl.addWidget(sb)

        self._pt = QTimer(self, timeout=self._pulse, interval=30)
        self._pt.start()
        self._ct = QTimer(self, timeout=lambda: self.ck.setText(
            datetime.now().strftime("%H:%M:%S")), interval=1000)
        self._ct.start()
        self.ck.setText(datetime.now().strftime("%H:%M:%S"))

    def _set_ring(self, a):
        self.ic.setStyleSheet(f"font-size:36px;background:rgba(139,92,246,{a});"
                              f"border:2px solid rgba(139,92,246,{min(255, a*2)});border-radius:40px;")

    def _pulse(self):
        self._p += self._pd*4
        if self._p >= 100:
            self._pd = -1
        if self._p <= 0:
            self._pd = 1
        self._set_ring(int(20+self._p*0.5))

    def _dismiss(self): self._pt.stop(
    ); self._ct.stop(); ring_stop(); self.close()

    def _snooze(self):
        self._pt.stop()
        self._ct.stop()
        ring_stop()
        if self._snooze_cb:
            self._snooze_cb()
        self.close()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag = e.globalPos()-self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self._drag and e.buttons() == Qt.LeftButton:
            self.move(e.globalPos()-self._drag)

    def mouseReleaseEvent(self, _): self._drag = None

# ═══════════════════════════════════════════════════════
#  NOTIFIER
# ═══════════════════════════════════════════════════════


class Notifier(QObject):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._p = parent

    def alarm(self, title, body, icon="⏰", snooze_cb=None):
        ring_start()
        w = DismissOverlay(title, body, icon, snooze_cb)
        w.show()
        w.raise_()

    def toast(self, title, body=""):
        t = QDialog(self._p, Qt.FramelessWindowHint |
                    Qt.WindowStaysOnTopHint | Qt.Tool)
        t.setAttribute(Qt.WA_TranslucentBackground)
        t.setFixedSize(310, 68)
        fr = QFrame(t)
        fr.setGeometry(0, 0, 310, 68)
        fr.setStyleSheet(f"QFrame{{background:{C['s1']};border:1px solid {C['border2']};"
                         f"border-radius:14px;}}")
        hl = QHBoxLayout(fr)
        hl.setContentsMargins(14, 10, 14, 10)
        hl.setSpacing(10)
        hl.addWidget(L("🔔", 18))
        vb = QVBoxLayout()
        vb.setSpacing(2)
        vb.addWidget(L(title, 13, bold=True))
        if body:
            vb.addWidget(L(body, 11, C['t3']))
        hl.addLayout(vb, 1)
        scr = QApplication.desktop().availableGeometry()
        t.move(scr.right()-330, scr.bottom()-84)
        t.show()
        QTimer.singleShot(4000, t.close)

# ═══════════════════════════════════════════════════════
#  ANALOG CLOCK WIDGET
# ═══════════════════════════════════════════════════════


class AnalogClock(QWidget):
    def __init__(self, size=180, tz=None):
        super().__init__()
        self.tz = tz
        self.sz = size
        self.setFixedSize(size, size)
        QTimer(self, timeout=self.update, interval=1000).start()

    def paintEvent(self, _):
        now = datetime.now(self.tz) if self.tz else datetime.now()
        h, m, s = now.hour % 12, now.minute, now.second
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = self.sz/2-4
        cx = cy = self.sz/2
        p.translate(cx, cy)

        # face
        g = QRadialGradient(0, 0, r)
        g.setColorAt(0, QColor(30, 30, 40, 230))
        g.setColorAt(1, QColor(16, 16, 24, 230))
        p.setBrush(QBrush(g))
        p.setPen(QPen(QColor(255, 255, 255, 15), 1))
        p.drawEllipse(QRectF(-r, -r, r*2, r*2))

        # ticks
        for i in range(60):
            a = math.radians(i*6)
            big = i % 5 == 0
            l1 = r*(.78 if big else .87)
            l2 = r*.93
            p.setPen(QPen(QColor(255, 255, 255, 160 if big else 55),
                     2.5 if big else 1, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(math.sin(a)*l1, -math.cos(a)*l1),
                       QPointF(math.sin(a)*l2, -math.cos(a)*l2))

        def hand(deg, ln, w, col):
            a = math.radians(deg-90)
            p.setPen(QPen(QColor(col), w, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(0, 0), QPointF(
                math.cos(a)*r*ln, math.sin(a)*r*ln))

        hand(h*30+m*.5, .50, 4.5, "#ffffff")
        hand(m*6+s*.1, .68, 3.0, "#e4e4e7")
        hand(s*6, .80, 1.5, C['blue'])
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(C['blue']))
        p.drawEllipse(QRectF(-5, -5, 10, 10))
        p.setBrush(QColor("#ffffff"))
        p.drawEllipse(QRectF(-2, -2, 4, 4))

# ═══════════════════════════════════════════════════════
#  CIRCULAR PROGRESS RING  (Zeigarnik effect)
# ═══════════════════════════════════════════════════════


class RingWidget(QWidget):
    def __init__(self, sz=140):
        super().__init__()
        self.sz = sz
        self.setFixedSize(sz, sz)
        self._prog = 1.0
        self._col = C['blue']
        self._txt = ""
        self._sub = ""

    def set(self, txt, sub, prog, col):
        self._txt = txt
        self._sub = sub
        self._prog = max(0, min(1, prog))
        self._col = col
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        sz = self.sz
        cx = cy = sz/2
        r = sz/2-9
        p.setPen(QPen(QColor(255, 255, 255, 12), 8, Qt.SolidLine, Qt.RoundCap))
        p.drawEllipse(QRectF(cx-r, cy-r, r*2, r*2))
        if self._prog > 0:
            pen = QPen(QColor(self._col), 8, Qt.SolidLine, Qt.RoundCap)
            p.setPen(pen)
            span = int(self._prog*360*16)
            p.drawArc(QRectF(cx-r, cy-r, r*2, r*2), 90*16, -span)
        p.setPen(QColor(C['t1']))
        f = QFont()
        f.setPixelSize(int(sz*.185))
        f.setWeight(QFont.Thin)
        p.setFont(f)
        p.drawText(QRectF(0, cy-sz*.15, sz, sz*.24), Qt.AlignCenter, self._txt)
        if self._sub:
            f2 = QFont()
            f2.setPixelSize(int(sz*.095))
            p.setFont(f2)
            p.setPen(QColor(C['t3']))
            p.drawText(QRectF(0, cy+sz*.07, sz, sz*.18),
                       Qt.AlignCenter, self._sub)

# ═══════════════════════════════════════════════════════
#  MINI CLOCK  (floating, multiple)
# ═══════════════════════════════════════════════════════


class MiniClock(QWidget):
    def __init__(self, offset=0):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(200, 100)
        self._drag = None
        fr = QFrame(self)
        fr.setGeometry(0, 0, 200, 100)
        fr.setStyleSheet("QFrame{background:rgba(14,14,18,0.94);"
                         "border:1px solid rgba(255,255,255,0.08);border-radius:18px;}")
        vl = QVBoxLayout(fr)
        vl.setContentsMargins(0, 9, 0, 10)
        vl.setSpacing(2)
        vl.setAlignment(Qt.AlignCenter)
        top = QHBoxLayout()
        top.setContentsMargins(12, 0, 10, 0)
        self._dl = QLabel()
        self._dl.setStyleSheet(
            "font-size:10px;color:#3f3f46;background:transparent;border:none;")
        top.addWidget(self._dl)
        top.addStretch()
        xb = QPushButton("✕")
        xb.setFixedSize(16, 16)
        xb.setStyleSheet("QPushButton{background:rgba(255,255,255,0.06);border:none;border-radius:8px;"
                         "color:#3f3f46;font-size:8px;}QPushButton:hover{background:rgba(239,68,68,0.6);color:white;}")
        xb.clicked.connect(self.hide)
        top.addWidget(xb)
        vl.addLayout(top)
        self._tl = QLabel()
        self._tl.setAlignment(Qt.AlignCenter)
        self._tl.setStyleSheet("font-size:34px;font-weight:200;color:#fafafa;"
                               "letter-spacing:-1.5px;background:transparent;border:none;")
        vl.addWidget(self._tl)
        self._dayl = QLabel()
        self._dayl.setAlignment(Qt.AlignCenter)
        self._dayl.setStyleSheet(
            "font-size:9px;color:#27272a;letter-spacing:2px;background:transparent;border:none;")
        vl.addWidget(self._dayl)
        QTimer(self, timeout=self._tick, interval=1000).start()
        self._tick()
        scr = QApplication.desktop().availableGeometry()
        self.move(scr.right()-220-offset*25, scr.top()+30+offset*28)

    def _tick(self):
        n = datetime.now()
        self._tl.setText(n.strftime("%H:%M:%S"))
        self._dl.setText(n.strftime("%b %d"))
        self._dayl.setText(n.strftime("%A").upper())

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag = e.globalPos()-self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self._drag and e.buttons() == Qt.LeftButton:
            self.move(e.globalPos()-self._drag)

    def mouseReleaseEvent(self, _): self._drag = None

# ═══════════════════════════════════════════════════════
#  WEATHER WORKER  (Open-Meteo, no API key)
# ═══════════════════════════════════════════════════════


class WeatherWorker(QThread):
    done = pyqtSignal(dict)

    def run(self):
        try:
            url = (f"https://api.open-meteo.com/v1/forecast?latitude={LAT}&longitude={LON}"
                   f"&current=temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m"
                   f"&wind_speed_unit=kmh&timezone=Asia/Kathmandu")
            with urllib.request.urlopen(url, timeout=6) as r:
                data = json.loads(r.read())
            cur = data["current"]
            self.done.emit({"temp": round(cur["temperature_2m"]),
                            "hum": round(cur["relative_humidity_2m"]),
                            "wind": round(cur["wind_speed_10m"]),
                            "code": cur["weather_code"]})
        except Exception:
            self.done.emit({})


# ═══════════════════════════════════════════════════════
#  CLOCK PAGE
# ═══════════════════════════════════════════════════════
WORLD_ZONES = [("New York", "America/New_York"), ("London", "Europe/London"),
               ("Tokyo", "Asia/Tokyo"), ("Dubai", "Asia/Dubai"),
               ("Sydney", "Australia/Sydney"), ("Paris", "Europe/Paris"),
               ("Kathmandu", "Asia/Kathmandu"), ("Los Angeles", "America/Los_Angeles"),
               ("Singapore", "Asia/Singapore"), ("Moscow", "Europe/Moscow"),
               ("São Paulo", "America/Sao_Paulo"), ("Toronto", "America/Toronto")]


class ClockPage(QWidget):
    def __init__(self):
        super().__init__()
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._wc = []
        self._build()
        QTimer(self, timeout=self._tick, interval=1000).start()
        self._tick()
        self._ww = WeatherWorker()
        self._ww.done.connect(self._set_weather)
        self._ww.start()
        QTimer(self, timeout=self._fetch_weather, interval=600000).start()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 20, 28, 18)
        root.setSpacing(16)

        # top row: digital + analog + weather
        top = QHBoxLayout()
        top.setSpacing(14)

        # digital
        dc = QFrame()
        dc.setStyleSheet(card(18))
        dl = QVBoxLayout(dc)
        dl.setContentsMargins(28, 22, 28, 22)
        dl.setSpacing(5)
        dl.setAlignment(Qt.AlignCenter)
        self._tl = QLabel()
        self._tl.setAlignment(Qt.AlignCenter)
        self._tl.setStyleSheet(f"font-size:68px;font-weight:100;color:{C['t1']};"
                               f"letter-spacing:-3px;background:transparent;")
        dl.addWidget(self._tl)
        self._dtl = QLabel()
        self._dtl.setAlignment(Qt.AlignCenter)
        self._dtl.setStyleSheet(
            f"font-size:15px;color:{C['t3']};font-weight:300;background:transparent;")
        dl.addWidget(self._dtl)
        self._dayl = QLabel()
        self._dayl.setAlignment(Qt.AlignCenter)
        self._dayl.setStyleSheet(f"font-size:10px;color:{C['blue']};letter-spacing:3px;"
                                 f"font-weight:600;background:transparent;")
        dl.addWidget(self._dayl)
        top.addWidget(dc, 3)

        # analog
        ac = QFrame()
        ac.setStyleSheet(card(18))
        al = QVBoxLayout(ac)
        al.setAlignment(Qt.AlignCenter)
        al.setContentsMargins(16, 16, 16, 16)
        al.addWidget(AnalogClock(180), alignment=Qt.AlignCenter)
        top.addWidget(ac, 2)

        # weather card
        wc = QFrame()
        wc.setStyleSheet(card(18))
        wl = QVBoxLayout(wc)
        wl.setContentsMargins(22, 18, 22, 18)
        wl.setSpacing(8)
        wl.addWidget(L("Kathmandu", 11, C['t3']))
        self._w_icon = QLabel("—")
        self._w_icon.setStyleSheet(
            f"font-size:42px;background:transparent;border:none;")
        wl.addWidget(self._w_icon)
        self._w_temp = QLabel("Fetching…")
        self._w_temp.setStyleSheet(
            f"font-size:28px;font-weight:200;color:{C['t1']};background:transparent;border:none;")
        wl.addWidget(self._w_temp)
        self._w_desc = QLabel()
        self._w_desc.setStyleSheet(
            f"font-size:12px;color:{C['t3']};background:transparent;border:none;")
        wl.addWidget(self._w_desc)
        wl.addStretch()
        self._w_extra = QLabel()
        self._w_extra.setStyleSheet(
            f"font-size:11px;color:{C['t4']};background:transparent;border:none;")
        wl.addWidget(self._w_extra)
        top.addWidget(wc, 1)
        root.addLayout(top)

        # world clocks
        root.addWidget(L("World Clocks", 14, bold=True))
        grid = QGridLayout()
        grid.setSpacing(9)
        for i, (city, tz) in enumerate(WORLD_ZONES):
            f = QFrame()
            f.setStyleSheet(card(11))
            vl = QVBoxLayout(f)
            vl.setContentsMargins(13, 10, 13, 10)
            vl.setSpacing(2)
            cl = L(city, 10, C['t3'])
            cl.setStyleSheet(
                f"font-size:10px;color:{C['t3']};font-weight:500;letter-spacing:0.4px;background:transparent;border:none;")
            vl.addWidget(cl)
            tl = QLabel("--:--")
            tl.setStyleSheet(
                f"font-size:21px;font-weight:300;color:{C['t1']};background:transparent;border:none;")
            vl.addWidget(tl)
            dl2 = QLabel()
            dl2.setStyleSheet(
                f"font-size:10px;color:{C['t4']};background:transparent;border:none;")
            vl.addWidget(dl2)
            self._wc.append((tl, dl2, tz))
            grid.addWidget(f, i//4, i % 4)
        root.addLayout(grid)
        root.addStretch()

    def _tick(self):
        n = datetime.now()
        self._tl.setText(n.strftime("%H:%M:%S"))
        self._dtl.setText(n.strftime("%B %d, %Y"))
        self._dayl.setText(n.strftime("%A").upper())
        for tl, dl, tz in self._wc:
            try:
                t = datetime.now(pytz.timezone(tz))
                tl.setText(t.strftime("%H:%M"))
                dl.setText(t.strftime("%a, %b %d"))
            except:
                tl.setText("--:--")

    def _fetch_weather(self): self._ww = WeatherWorker(
    ); self._ww.done.connect(self._set_weather); self._ww.start()

    def _set_weather(self, d):
        if not d:
            self._w_temp.setText("Unavailable")
            return
        code = d.get("code", 0)
        self._w_icon.setText(WMO_ICON.get(code, "🌡"))
        self._w_temp.setText(f"{d['temp']}°C")
        self._w_desc.setText(WMO_CODES.get(code, ""))
        self._w_extra.setText(f"💧 {d['hum']}%   💨 {d['wind']} km/h")

# ═══════════════════════════════════════════════════════
#  TIMERS PAGE
# ═══════════════════════════════════════════════════════


class TimersPage(QWidget):
    def __init__(self, N):
        super().__init__()
        self.N = N
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._timers = []
        self._alarms = []
        self._sw_ms = 0
        self._sw_t0 = 0
        self._sw_on = False
        self._laps = []
        self._build()
        QTimer(self, timeout=self._chk_alarms, interval=1000).start()

    def _build(self):
        vl = QVBoxLayout(self)
        vl.setContentsMargins(0, 0, 0, 0)
        vl.setSpacing(0)
        tb = QTabBar()
        tb.addTab("  Timers  ")
        tb.addTab("  Stopwatch  ")
        tb.addTab("  Alarms  ")
        tb.setStyleSheet(f"""QTabBar::tab{{background:transparent;color:{C['t3']};
            padding:12px 10px;font-size:13px;font-weight:500;border:none;
            border-bottom:2px solid transparent;margin-right:4px;}}
            QTabBar::tab:selected{{color:{C['blue']};border-bottom:2px solid {C['blue']};}}
            QTabBar::tab:hover{{color:{C['t1']};}}""")
        tb.currentChanged.connect(lambda i: self._st.setCurrentIndex(i))
        vl.addWidget(tb)
        vl.addWidget(sep())
        self._st = QStackedWidget()
        self._st.addWidget(self._build_timers())
        self._st.addWidget(self._build_sw())
        self._st.addWidget(self._build_alarms())
        vl.addWidget(self._st, 1)

    # ── TIMERS ──────────────────────────────────────────
    def _build_timers(self):
        w = QWidget()
        root = QVBoxLayout(w)
        root.setContentsMargins(24, 16, 24, 16)
        root.setSpacing(12)
        # input card
        ic = QFrame()
        ic.setStyleSheet(card(14))
        il = QHBoxLayout(ic)
        il.setContentsMargins(16, 12, 16, 12)
        il.setSpacing(10)
        self._nh = QSpinBox()
        self._nh.setRange(0, 99)
        self._nh.setFixedWidth(60)
        self._nh.setStyleSheet(inp_style(8))
        self._nh.setAlignment(Qt.AlignCenter)
        self._nm = QSpinBox()
        self._nm.setRange(0, 59)
        self._nm.setFixedWidth(60)
        self._nm.setStyleSheet(inp_style(8))
        self._nm.setAlignment(Qt.AlignCenter)
        self._ns = QSpinBox()
        self._ns.setRange(0, 59)
        self._ns.setFixedWidth(60)
        self._ns.setStyleSheet(inp_style(8))
        self._ns.setAlignment(Qt.AlignCenter)
        for sb, lx in [(self._nh, "H"), (self._nm, "M"), (self._ns, "S")]:
            vb = QVBoxLayout()
            vb.setSpacing(2)
            lb = L(lx, 10, C['t4'], align=Qt.AlignCenter)
            vb.addWidget(lb)
            vb.addWidget(sb)
            il.addLayout(vb)
        self._nl = QLineEdit()
        self._nl.setPlaceholderText("Timer name…")
        self._nl.setStyleSheet(inp_style(8))
        il.addWidget(self._nl, 1)
        ab = QPushButton("+ Add")
        ab.setStyleSheet(btn_primary(h=36, r=9, fs=12))
        ab.clicked.connect(self._add_timer)
        il.addWidget(ab)
        root.addWidget(ic)
        # presets
        pr = QHBoxLayout()
        pr.setSpacing(7)
        for lx, s in [("1 min", 60), ("5 min", 300), ("10 min", 600), ("25 min", 1500), ("45 min", 2700), ("1 hr", 3600)]:
            b = QPushButton(lx)
            b.setStyleSheet(btn_ghost(29, 8, 11))
            b.clicked.connect(lambda _, v=s: (self._nh.setValue(
                v//3600), self._nm.setValue((v % 3600)//60), self._ns.setValue(v % 60)))
            pr.addWidget(b)
        pr.addStretch()
        root.addLayout(pr)
        # list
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

    def _add_timer(self):
        tot = self._nh.value()*3600+self._nm.value()*60+self._ns.value()
        if tot == 0:
            return
        name = self._nl.text().strip() or f"Timer {len(self._timers)+1}"
        col = C[ACCENT_CYCLE[len(self._timers) % len(ACCENT_CYCLE)]]
        st = {"name": name, "total": tot, "rem": tot,
              "running": False, "col": col, "qt": QTimer()}
        idx = len(self._timers)
        st["qt"].setInterval(1000)
        st["qt"].timeout.connect(lambda i=idx: self._ttick(i))
        self._timers.append(st)
        self._render_timer(st, idx)
        self._nh.setValue(0)
        self._nm.setValue(0)
        self._ns.setValue(0)
        self._nl.clear()

    def _render_timer(self, s, idx):
        card_w = QFrame()
        card_w.setStyleSheet(card(16))
        hl = QHBoxLayout(card_w)
        hl.setContentsMargins(18, 14, 18, 14)
        hl.setSpacing(14)
        ring = RingWidget(120)
        ring.set(self._hms(s["rem"]), s["name"], 1.0, s["col"])
        s["ring"] = ring
        hl.addWidget(ring)
        info = QVBoxLayout()
        info.setSpacing(8)
        nl = L(s["name"], 14, bold=True)
        s["nlbl"] = nl
        info.addWidget(nl)
        pb = QProgressBar()
        pb.setRange(0, s["total"])
        pb.setValue(s["rem"])
        pb.setFixedHeight(3)
        pb.setTextVisible(False)
        pb.setStyleSheet(
            f"QProgressBar{{background:{C['border2']};border-radius:2px;border:none;}}QProgressBar::chunk{{background:{s['col']};border-radius:2px;}}")
        s["pb"] = pb
        info.addWidget(pb)
        hl.addLayout(info, 1)
        br = QVBoxLayout()
        br.setSpacing(7)
        br.setAlignment(Qt.AlignCenter)
        play = QPushButton("▶")
        play.setFixedSize(44, 44)
        play.setStyleSheet(
            f"QPushButton{{background:{s['col']};border:none;border-radius:22px;color:#fff;font-size:16px;}}QPushButton:hover{{opacity:0.85;}}")
        s["play"] = play
        play.clicked.connect(lambda _, i=idx: self._ttoggle(i))
        rst = QPushButton("↺")
        rst.setFixedSize(32, 32)
        rst.setStyleSheet(btn_ghost(32, 16, 14))
        rst.clicked.connect(lambda _, i=idx: self._treset(i))
        dl = QPushButton("✕")
        dl.setFixedSize(26, 26)
        dl.setStyleSheet(
            f"QPushButton{{background:transparent;border:1px solid {C['border2']};border-radius:13px;color:{C['t4']};font-size:9px;}}QPushButton:hover{{background:{C['red']};color:#fff;border-color:{C['red']};}}")
        dl.clicked.connect(lambda _, i=idx: self._tdel(i))
        br.addWidget(play)
        br.addWidget(rst)
        br.addWidget(dl)
        hl.addLayout(br)
        s["card_w"] = card_w
        self._tlay.addWidget(card_w)

    def _ttoggle(self, i):
        if i >= len(self._timers):
            return
        s = self._timers[i]
        if s["running"]:
            s["qt"].stop()
            s["running"] = False
            s["play"].setText("▶")
            s["play"].setStyleSheet(
                f"QPushButton{{background:{s['col']};border:none;border-radius:22px;color:#fff;font-size:16px;}}")
        else:
            if s["rem"] == 0:
                return
            s["qt"].start()
            s["running"] = True
            s["play"].setText("⏸")
            s["play"].setStyleSheet(
                f"QPushButton{{background:{C['amber']};border:none;border-radius:22px;color:#fff;font-size:16px;}}")

    def _treset(self, i):
        if i >= len(self._timers):
            return
        s = self._timers[i]
        s["qt"].stop()
        s["running"] = False
        s["rem"] = s["total"]
        s["ring"].set(self._hms(s["rem"]), s["name"], 1.0, s["col"])
        s["pb"].setValue(s["rem"])
        s["play"].setText("▶")
        s["play"].setStyleSheet(
            f"QPushButton{{background:{s['col']};border:none;border-radius:22px;color:#fff;font-size:16px;}}")

    def _tdel(self, i):
        if i >= len(self._timers):
            return
        s = self._timers[i]
        s["qt"].stop()
        s["card_w"].deleteLater()
        self._timers.pop(i)
        for j in range(i, len(self._timers)):
            self._timers[j]["qt"].disconnect()
            self._timers[j]["qt"].timeout.connect(lambda jj=j: self._ttick(jj))
            self._timers[j]["play"].clicked.disconnect()
            self._timers[j]["play"].clicked.connect(
                lambda _, jj=j: self._ttoggle(jj))

    def _ttick(self, i):
        if i >= len(self._timers):
            return
        s = self._timers[i]
        s["rem"] = max(0, s["rem"]-1)
        r = s["rem"]
        t = s["total"]
        col = C['red'] if r <= 10 else (C['amber'] if r <= 60 else s["col"])
        s["ring"].set(self._hms(r), s["name"], r/t if t else 0, col)
        s["pb"].setValue(r)
        if r == 0:
            s["qt"].stop()
            s["running"] = False
            s["play"].setText("▶")
            s["play"].setStyleSheet(
                f"QPushButton{{background:{C['red']};border:none;border-radius:22px;color:#fff;font-size:16px;}}")
            self.N.alarm(f"⏱  {s['name']} finished!",
                         "Tap Dismiss to stop the alarm", "⏱")

    def _hms(self, s):
        h = s//3600
        m = (s % 3600)//60
        ss = s % 60
        return f"{h}:{m:02d}:{ss:02d}" if h else f"{m:02d}:{ss:02d}"

    # ── STOPWATCH ────────────────────────────────────────
    def _build_sw(self):
        w = QWidget()
        root = QVBoxLayout(w)
        root.setContentsMargins(28, 24, 28, 18)
        root.setSpacing(20)
        root.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
        card_w = QFrame()
        card_w.setStyleSheet(card(18))
        cl = QVBoxLayout(card_w)
        cl.setContentsMargins(28, 26, 28, 26)
        cl.setSpacing(18)
        cl.setAlignment(Qt.AlignCenter)
        self._sw_ring = RingWidget(200)
        self._sw_ring.set("00:00.000", "", 1.0, C['cyan'])
        cl.addWidget(self._sw_ring, alignment=Qt.AlignCenter)
        br = QHBoxLayout()
        br.setSpacing(14)
        br.setAlignment(Qt.AlignCenter)
        self._sw_play = QPushButton("▶  Start")
        self._sw_play.setFixedHeight(46)
        self._sw_play.setMinimumWidth(130)
        self._sw_play.setStyleSheet(btn_primary(C['green'], 46, 13, 14))
        self._sw_play.clicked.connect(self._sw_toggle)
        lap_b = QPushButton("Lap")
        lap_b.setStyleSheet(btn_ghost(46, 13, 13))
        lap_b.clicked.connect(self._sw_lap)
        rst_b = QPushButton("Reset")
        rst_b.setStyleSheet(btn_ghost(46, 13, 13))
        rst_b.clicked.connect(self._sw_reset)
        br.addWidget(self._sw_play)
        br.addWidget(lap_b)
        br.addWidget(rst_b)
        cl.addLayout(br)
        root.addWidget(card_w)
        self._lap_lw = QListWidget()
        self._lap_lw.setStyleSheet(
            f"QListWidget{{background:{C['s1']};border:1px solid {C['border']};border-radius:12px;color:{C['t1']};font-size:13px;padding:4px;}}QListWidget::item{{padding:8px 14px;border-radius:6px;}}QListWidget::item:alternate{{background:{C['s2']};}}")
        self._lap_lw.setAlternatingRowColors(True)
        self._lap_lw.setMaximumHeight(170)
        root.addWidget(self._lap_lw)
        self._sw_qt = QTimer(self, timeout=self._sw_tick, interval=30)
        return w

    def _sw_toggle(self):
        if self._sw_on:
            self._sw_qt.stop()
            self._sw_ms += QDateTime.currentMSecsSinceEpoch()-self._sw_t0
            self._sw_on = False
            self._sw_play.setText("▶  Resume")
            self._sw_play.setStyleSheet(btn_primary(C['green'], 46, 13, 14))
        else:
            self._sw_t0 = QDateTime.currentMSecsSinceEpoch()
            self._sw_on = True
            self._sw_qt.start()
            self._sw_play.setText("⏸  Stop")
            self._sw_play.setStyleSheet(btn_primary(C['red'], 46, 13, 14))

    def _sw_lap(self):
        if not self._sw_on:
            return
        ms = self._sw_ms+(QDateTime.currentMSecsSinceEpoch()-self._sw_t0)
        n = self._lap_lw.count()+1
        self._lap_lw.insertItem(0, f"  Lap {n:02d}     {self._fmsw(ms)}")

    def _sw_reset(self):
        self._sw_qt.stop()
        self._sw_on = False
        self._sw_ms = 0
        self._sw_ring.set("00:00.000", "", 1.0, C['cyan'])
        self._sw_play.setText("▶  Start")
        self._sw_play.setStyleSheet(btn_primary(C['green'], 46, 13, 14))
        self._lap_lw.clear()

    def _sw_tick(self):
        ms = self._sw_ms+(QDateTime.currentMSecsSinceEpoch()-self._sw_t0)
        self._sw_ring.set(self._fmsw(ms), "", 1.0, C['cyan'])

    def _fmsw(
        self, ms): return f"{ms//60000:02d}:{(ms % 60000)//1000:02d}.{ms % 1000:03d}"

    # ── ALARMS ───────────────────────────────────────────
    def _build_alarms(self):
        w = QWidget()
        root = QVBoxLayout(w)
        root.setContentsMargins(24, 16, 24, 16)
        root.setSpacing(12)
        ac = QFrame()
        ac.setStyleSheet(card(14))
        al = QHBoxLayout(ac)
        al.setContentsMargins(16, 12, 16, 12)
        al.setSpacing(12)
        self._ate = QTimeEdit()
        self._ate.setDisplayFormat("hh:mm AP")
        self._ate.setTime(QTime.currentTime().addSecs(300))
        self._ate.setStyleSheet(inp_style(9))
        self._ate.setFixedWidth(140)
        self._ale = QLineEdit()
        self._ale.setPlaceholderText("Alarm label…")
        self._ale.setStyleSheet(inp_style(9))
        aab = QPushButton("+ Set Alarm")
        aab.setStyleSheet(btn_primary(h=38, r=10, fs=13))
        aab.clicked.connect(self._add_alarm)
        al.addWidget(self._ate)
        al.addWidget(self._ale, 1)
        al.addWidget(aab)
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

    def _add_alarm(self):
        t = self._ate.time().toString("hh:mm AP")
        l = self._ale.text().strip() or "Alarm"
        self._alarms.append(
            {"time": t, "label": l, "active": True, "fired": False})
        self._refresh_alarms()
        self._ale.clear()

    def _refresh_alarms(self):
        while self._alay.count():
            it = self._alay.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        for i, a in enumerate(self._alarms):
            row = QFrame()
            row.setStyleSheet(card(14))
            rl = QHBoxLayout(row)
            rl.setContentsMargins(18, 12, 18, 12)
            rl.setSpacing(14)
            tog = QCheckBox()
            tog.setChecked(a["active"])
            tog.setStyleSheet(
                f"QCheckBox::indicator{{width:22px;height:22px;border-radius:11px;border:2px solid {C['border2']};}}QCheckBox::indicator:checked{{background:{C['blue']};border-color:{C['blue']};}}")
            tog.stateChanged.connect(
                lambda s, idx=i: self._toggle_alarm(idx, s))
            rl.addWidget(tog)
            tl = QLabel(a["time"])
            tl.setStyleSheet(
                f"font-size:24px;font-weight:300;color:{C['t1'] if a['active'] else C['t4']};background:transparent;border:none;")
            rl.addWidget(tl)
            ll = L(a["label"], 13, C['t3'])
            rl.addWidget(ll, 1)
            dl = QPushButton("✕")
            dl.setFixedSize(28, 28)
            dl.setStyleSheet(
                f"QPushButton{{background:{C['s3']};color:{C['t4']};border:none;border-radius:14px;font-size:10px;}}QPushButton:hover{{background:{C['red']};color:#fff;}}")
            dl.clicked.connect(lambda _, idx=i: self._del_alarm(idx))
            rl.addWidget(dl)
            self._alay.addWidget(row)

    def _toggle_alarm(self, i, s): self._alarms[i]["active"] = (
        s == Qt.Checked); self._refresh_alarms()

    def _del_alarm(self, i): self._alarms.pop(i); self._refresh_alarms()

    def _chk_alarms(self):
        now = QTime.currentTime().toString("hh:mm AP")
        for a in self._alarms:
            if a["active"] and a["time"] == now and not a["fired"]:
                a["fired"] = True

                def snooze(alarm=a):
                    t = QTime.fromString(
                        alarm["time"], "hh:mm AP").addSecs(300)
                    alarm["time"] = t.toString("hh:mm AP")
                    alarm["fired"] = False
                    self._refresh_alarms()
                self.N.alarm(f"⏰  {a['label']}",
                             f"Alarm · {a['time']}", "⏰", snooze)
        for a in self._alarms:
            if a["fired"] and a["time"] != now:
                a["fired"] = False


# ═══════════════════════════════════════════════════════
#  FOCUS PAGE  — fixed with QStackedWidget (no bleed)
# ═══════════════════════════════════════════════════════
FOCUS_MODES = {
    "coding": {"name": "Coding Focus", "icon": "⌨", "col": "blue", "acol": "green",
               "tip": "52-min deep work matches your brain's 96-min ultradian spatial-cognitive rhythm.",
               "sched": [("Deep Work", 52*60, False), ("Break", 10*60, True), ("Deep Work", 52*60, False),
                         ("Break", 10*60, True), ("Deep Work", 52*60, False), ("Long Break", 20*60, True)]},
    "reading": {"name": "Reading Focus", "icon": "📖", "col": "purple", "acol": "amber",
                "tip": "25-min bursts with 5-min breaks align with the 80-min verbal processing cycle.",
                "sched": [("Read", 25*60, False), ("Break", 5*60, True), ("Read", 25*60, False), ("Break", 5*60, True),
                          ("Read", 25*60, False), ("Break", 5*60, True), ("Read", 25*60, False), ("Long Break", 30*60, True)]},
}


class FocusPage(QWidget):
    def __init__(self, N):
        super().__init__()
        self.N = N
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._mode = None
        self._phase = 0
        self._rem = 0
        self._on = False
        self._total_min = 0
        self._streak = 0
        self._tasks = []
        self._qt = QTimer(self, interval=1000, timeout=self._tick)
        # Use QStackedWidget so home and session never overlap
        self._stack = QStackedWidget()
        self._stack.setStyleSheet("background:transparent;")
        self._home_w = self._build_home()
        self._session_w = QWidget()
        self._stack.addWidget(self._home_w)   # idx 0
        self._stack.addWidget(self._session_w)  # idx 1
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._stack)

    def _build_home(self):
        w = QWidget()
        w.setAttribute(Qt.WA_StyledBackground, True)
        root = QVBoxLayout(w)
        root.setContentsMargins(28, 20, 28, 18)
        root.setSpacing(16)
        root.addWidget(L("Focus", 26, bold=True))
        root.addWidget(L("Science-backed deep work sessions", 13, C['t3']))
        root.addSpacing(8)

        cards = QHBoxLayout()
        cards.setSpacing(14)
        for key, m in FOCUS_MODES.items():
            col = C[m['col']]
            acol = C[m['acol']]
            cf = QFrame()
            cf.setCursor(Qt.PointingHandCursor)
            cf.setStyleSheet(
                f"QFrame{{background:{C['s1']};border:1.5px solid {C['border']};border-radius:18px;}}QFrame:hover{{border-color:{col}55;}}")
            cl = QVBoxLayout(cf)
            cl.setContentsMargins(22, 20, 22, 20)
            cl.setSpacing(10)

            # header
            hl = QHBoxLayout()
            hl.setSpacing(10)
            il = QLabel(m['icon'])
            il.setStyleSheet(
                f"font-size:28px;background:transparent;border:none;")
            hl.addWidget(il)
            nl = L(m['name'], 17, bold=True)
            hl.addWidget(nl, 1)
            cl.addLayout(hl)

            # color accent bar
            bar = QFrame()
            bar.setFixedHeight(3)
            bar.setStyleSheet(
                f"background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 {col},stop:1 {acol});border-radius:2px;border:none;")
            cl.addWidget(bar)

            cl.addWidget(L(m['tip'], 11, C['t3']))
            cl.addWidget(L("Schedule", 10, col))
            for pn, ps, pb in m['sched'][:5]:
                r = QHBoxLayout()
                r.setSpacing(7)
                dot = L("●" if not pb else "○", 8, acol if pb else col)
                r.addWidget(dot)
                r.addWidget(L(f"{pn}  ·  {ps//60} min", 12,
                            C['t2'] if not pb else C['t3']))
                r.addStretch()
                cl.addLayout(r)
            if len(m['sched']) > 5:
                cl.addWidget(
                    L(f"  + {len(m['sched'])-5} more phases", 10, C['t4']))
            cl.addSpacing(10)
            sb = QPushButton(f"Start {m['name']}")
            sb.setStyleSheet(btn_primary(col, 44, 13, 14))
            sb.clicked.connect(lambda _, k=key: self._start(k))
            cl.addWidget(sb)
            cards.addWidget(cf)
        root.addLayout(cards)

        # stats row
        sf = QFrame()
        sf.setStyleSheet(card(14))
        sl = QHBoxLayout(sf)
        sl.setContentsMargins(22, 14, 22, 14)
        sl.setSpacing(0)
        self._stat_labels = {}
        for lx, key in [("Today", "today"), ("Streak", "streak"), ("Sessions", "sess")]:
            vb = QVBoxLayout()
            vb.setSpacing(3)
            vl = QLabel("0")
            vl.setAlignment(Qt.AlignCenter)
            vl.setStyleSheet(
                f"font-size:28px;font-weight:200;color:{C['t1']};background:transparent;border:none;")
            ll = L(lx, 10, C['t4'], align=Qt.AlignCenter)
            ll.setStyleSheet(
                f"font-size:10px;color:{C['t4']};letter-spacing:1.5px;text-transform:uppercase;background:transparent;border:none;")
            vb.addWidget(vl)
            vb.addWidget(ll)
            sl.addLayout(vb, 1)
            self._stat_labels[key] = vl
            if lx != "Sessions":
                d = QFrame()
                d.setFrameShape(QFrame.VLine)
                d.setStyleSheet(
                    f"background:{C['border2']};max-width:1px;border:none;")
                sl.addWidget(d)
        root.addWidget(sf)
        root.addStretch()
        return w

    def _update_stats(self):
        self._stat_labels["today"].setText(f"{int(self._total_min)} min")
        self._stat_labels["streak"].setText(f"{self._streak} days")
        self._stat_labels["sess"].setText(
            str(max(0, int(self._total_min)//25)))

    def _start(self, key):
        self._mode = key
        self._phase = 0
        self._on = False
        self._rem = FOCUS_MODES[key]['sched'][0][1]
        self._tasks = []
        self._rebuild_session()
        self._stack.setCurrentIndex(1)

    def _rebuild_session(self):
        # Fully replace session widget contents
        old = self._stack.widget(1)
        new = self._build_session_widget()
        self._stack.removeWidget(old)
        old.deleteLater()
        self._stack.insertWidget(1, new)
        self._session_w = new

    def _build_session_widget(self):
        m = FOCUS_MODES[self._mode]
        col = C[m['col']]
        acol = C[m['acol']]
        pname, psecs, pbreak = m['sched'][self._phase]
        w = QWidget()
        w.setAttribute(Qt.WA_StyledBackground, True)
        root = QVBoxLayout(w)
        root.setContentsMargins(28, 16, 28, 16)
        root.setSpacing(14)

        # back + mode label
        tr = QHBoxLayout()
        back = QPushButton("← Back")
        back.setStyleSheet(btn_ghost(32, 8, 12))
        back.clicked.connect(self._go_home)
        tr.addWidget(back)
        tr.addStretch()
        ml = L(f"{m['icon']}  {m['name']}", 13, col, bold=True)
        tr.addWidget(ml)
        root.addLayout(tr)

        # main card
        mc = QFrame()
        mc.setStyleSheet(
            f"QFrame{{background:{C['s1']};border:1px solid {C['border']};border-radius:20px;}}")
        mcl = QVBoxLayout(mc)
        mcl.setContentsMargins(28, 22, 28, 22)
        mcl.setSpacing(14)
        mcl.setAlignment(Qt.AlignCenter)

        # phase badge
        br = QHBoxLayout()
        br.setAlignment(Qt.AlignCenter)
        badge = QLabel(
            f"  {'☕ BREAK' if pbreak else '🔥 FOCUS'}  ·  Phase {self._phase+1} of {len(m['sched'])}  ")
        badge.setStyleSheet(f"background:{acol if pbreak else col}22;color:{acol if pbreak else col};"
                            f"border-radius:11px;padding:4px 14px;font-size:11px;font-weight:600;letter-spacing:1px;")
        br.addWidget(badge)
        mcl.addLayout(br)

        self._f_pname = L(pname, 17, bold=True, align=Qt.AlignCenter)
        mcl.addWidget(self._f_pname)

        # ring
        self._f_ring = RingWidget(170)
        self._f_ring.set(
            f"{self._rem//60:02d}:{self._rem % 60:02d}", "", 1.0, col)
        mcl.addWidget(self._f_ring, alignment=Qt.AlignCenter)

        # progress bar
        self._f_pb = QProgressBar()
        self._f_pb.setRange(0, psecs)
        self._f_pb.setValue(self._rem)
        self._f_pb.setFixedHeight(4)
        self._f_pb.setTextVisible(False)
        self._f_pb.setStyleSheet(
            f"QProgressBar{{background:{C['border2']};border-radius:2px;border:none;}}QProgressBar::chunk{{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 {col},stop:1 {acol});border-radius:2px;}}")
        self._f_pbmax = psecs
        mcl.addWidget(self._f_pb)

        self._f_tip = L(f"💡 {m['tip']}", 11, C['t4'], align=Qt.AlignCenter)
        self._f_tip.setWordWrap(True)
        mcl.addWidget(self._f_tip)

        # buttons
        bb = QHBoxLayout()
        bb.setSpacing(12)
        bb.setAlignment(Qt.AlignCenter)
        self._f_play = QPushButton("▶  Start")
        self._f_play.setFixedHeight(48)
        self._f_play.setMinimumWidth(140)
        self._f_play.setStyleSheet(btn_primary(col, 48, 14, 14))
        self._f_play.clicked.connect(self._f_toggle)
        skip = QPushButton("⏭  Skip")
        skip.setStyleSheet(btn_ghost(48, 13, 13))
        skip.clicked.connect(lambda: self._next(False))
        end = QPushButton("■  End")
        end.setStyleSheet(btn_ghost(48, 13, 13))
        end.clicked.connect(self._go_home)
        bb.addWidget(self._f_play)
        bb.addWidget(skip)
        bb.addWidget(end)
        mcl.addLayout(bb)
        root.addWidget(mc)

        # timeline
        root.addWidget(L("Timeline", 11, C['t3']))
        tl = QHBoxLayout()
        tl.setSpacing(4)
        for i, (pn, ps, pb) in enumerate(m['sched']):
            seg = QFrame()
            mn = ps//60
            if i == self._phase:
                seg.setStyleSheet(
                    f"background:{col};border-radius:3px;border:none;")
            elif i < self._phase:
                seg.setStyleSheet(
                    f"background:{col}44;border-radius:3px;border:none;")
            else:
                tc = acol if pb else col
                seg.setStyleSheet(
                    f"background:{tc}18;border:1px solid {tc}33;border-radius:3px;")
            seg.setFixedHeight(6)
            seg.setMinimumWidth(max(16, mn*3))
            seg.setToolTip(f"{pn} · {mn} min")
            tl.addWidget(seg)
        tl.addStretch()
        root.addLayout(tl)

        # tasks
        th = QHBoxLayout()
        th.addWidget(L("Tasks", 12, C['t3'], bold=True))
        th.addStretch()
        atb = QPushButton("+ Add")
        atb.setStyleSheet(btn_ghost(27, 8, 11))
        atb.clicked.connect(self._add_task)
        th.addWidget(atb)
        root.addLayout(th)
        self._f_tlay = QVBoxLayout()
        self._f_tlay.setSpacing(5)
        for t in self._tasks:
            self._rtask(t)
        root.addLayout(self._f_tlay)
        root.addStretch()
        return w

    def _f_toggle(self):
        if self._on:
            self._qt.stop()
            self._on = False
            self._f_play.setText("▶  Resume")
        else:
            self._qt.start()
            self._on = True
            self._f_play.setText("⏸  Pause")

    def _tick(self):
        self._rem = max(0, self._rem-1)
        self._total_min += 1/60
        m = FOCUS_MODES[self._mode]
        pname, psecs, pbreak = m['sched'][self._phase]
        col = C[m['col']]
        prog = self._rem/psecs if psecs else 0
        self._f_ring.set(
            f"{self._rem//60:02d}:{self._rem % 60:02d}", "", prog, col)
        self._f_pb.setValue(self._rem)
        if self._rem == 0:
            self._next(True)

    def _next(self, auto):
        self._qt.stop()
        self._on = False
        m = FOCUS_MODES[self._mode]
        if self._phase+1 >= len(m['sched']):
            if auto:
                self.N.toast("🎉 Session complete!",
                             f"{int(self._total_min)} min focused today")
            self._go_home()
            return
        self._phase += 1
        pname, psecs, pbreak = m['sched'][self._phase]
        self._rem = psecs
        self._rebuild_session()
        self._stack.setCurrentIndex(1)
        if auto:
            ring_start()
            self.N.alarm(f"{m['icon']}  {'Break time! ☕' if pbreak else 'Back to focus! 🔥'}",
                         f"Next: {pname} · {psecs//60} min", m['icon'])

    def _go_home(self):
        self._qt.stop()
        self._on = False
        self._update_stats()
        self._stack.setCurrentIndex(0)

    def _add_task(self):
        txt, ok = QInputDialog.getText(
            self, "Add Task", "What are you working on?")
        if ok and txt.strip():
            self._tasks.append({"text": txt.strip(), "done": False})
            self._rtask(self._tasks[-1])

    def _rtask(self, task):
        rl = QHBoxLayout()
        cb = QCheckBox(task["text"])
        cb.setChecked(task["done"])
        cb.setStyleSheet(
            f"QCheckBox{{color:{C['t1']};font-size:13px;}}QCheckBox::indicator{{width:16px;height:16px;border-radius:8px;border:1.5px solid {C['border2']};}}QCheckBox::indicator:checked{{background:{C['green']};border-color:{C['green']};}}")
        cb.stateChanged.connect(
            lambda s, t=task: t.update({"done": s == Qt.Checked}))
        rl.addWidget(cb, 1)
        self._f_tlay.addLayout(rl)


# ═══════════════════════════════════════════════════════
#  TIMETABLE PAGE
# ═══════════════════════════════════════════════════════
DAYS = ["Monday", "Tuesday", "Wednesday",
        "Thursday", "Friday", "Saturday", "Sunday"]
SUBJ_COLS = ["#3b82f6", "#22c55e", "#f59e0b", "#ef4444",
             "#a855f7", "#06b6d4", "#ec4899", "#f97316"]


class TimetablePage(QWidget):
    def __init__(self):
        super().__init__()
        self.entries = []
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._build()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 18, 24, 18)
        root.setSpacing(14)
        top = QHBoxLayout()
        top.addWidget(L("Timetable", 24, bold=True))
        top.addStretch()
        ab = QPushButton("+ Add Class")
        ab.setStyleSheet(btn_primary(h=38, r=10, fs=13))
        ab.clicked.connect(lambda: self._dlg())
        top.addWidget(ab)
        root.addLayout(top)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setStyleSheet("QScrollArea{background:transparent;border:none;}")
        self._ctr = QWidget()
        self._ctr.setStyleSheet("background:transparent;")
        self._cols = QHBoxLayout(self._ctr)
        self._cols.setSpacing(8)
        self._cols.setContentsMargins(0, 0, 0, 0)
        self._cols.setAlignment(Qt.AlignTop)
        sc.setWidget(self._ctr)
        root.addWidget(sc)
        self._refresh()

    def _refresh(self):
        while self._cols.count():
            it = self._cols.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        for day in DAYS:
            self._cols.addWidget(self._make_col(day))

    def _make_col(self, day):
        f = QFrame()
        f.setMinimumWidth(140)
        f.setStyleSheet(card(14))
        fl = QVBoxLayout(f)
        fl.setContentsMargins(8, 10, 8, 10)
        fl.setSpacing(6)
        fl.setAlignment(Qt.AlignTop)
        hdr = QLabel(day[:3].upper())
        hdr.setAlignment(Qt.AlignCenter)
        hdr.setStyleSheet(
            f"font-size:10px;font-weight:700;letter-spacing:2px;color:{C['blue']};background:{C['sel']};border-radius:7px;padding:5px 0;background:transparent;border:none;")
        fl.addWidget(hdr)
        fl.addWidget(sep())
        for e in sorted([x for x in self.entries if x["day"] == day], key=lambda x: x["start"]):
            col = e["color"]
            ec = QFrame()
            ec.setStyleSheet(
                f"background:{col}18;border-left:3px solid {col};border-radius:6px;border-top:none;border-right:none;border-bottom:none;")
            el = QVBoxLayout(ec)
            el.setContentsMargins(8, 6, 8, 6)
            el.setSpacing(2)
            sl = QLabel(e["subject"])
            sl.setStyleSheet(
                f"color:{col};font-size:11px;font-weight:600;background:transparent;border:none;")
            sl.setWordWrap(True)
            el.addWidget(sl)
            tl = QLabel(f"{e['start']}–{e['end']}")
            tl.setStyleSheet(
                f"color:{C['t4']};font-size:10px;background:transparent;border:none;")
            el.addWidget(tl)
            br = QHBoxLayout()
            br.setSpacing(4)
            eb = QPushButton("Edit")
            eb.setFixedHeight(18)
            eb.setStyleSheet(btn_ghost(18, 4, 9))
            eb.clicked.connect(lambda _, en=e: self._dlg(en))
            db = QPushButton("✕")
            db.setFixedSize(18, 18)
            db.setStyleSheet(
                f"QPushButton{{background:transparent;color:{C['t4']};border:none;border-radius:9px;font-size:9px;}}QPushButton:hover{{background:{C['red']};color:#fff;}}")
            db.clicked.connect(lambda _, en=e: (
                self.entries.remove(en), self._refresh()))
            br.addWidget(eb)
            br.addWidget(db)
            br.addStretch()
            el.addLayout(br)
            fl.addWidget(ec)
        ab = QPushButton("+ Add")
        ab.setStyleSheet(
            f"QPushButton{{background:transparent;color:{C['t4']};border:1px dashed {C['border2']};border-radius:7px;padding:4px;font-size:10px;}}QPushButton:hover{{color:{C['blue']};border-color:{C['blue']};}}")
        ab.clicked.connect(lambda _, d=day: self._dlg(day=d))
        fl.addWidget(ab)
        fl.addStretch()
        return f

    def _dlg(self, entry=None, day=None):
        dlg = QDialog(self)
        dlg.setWindowTitle("Class Entry")
        dlg.setMinimumWidth(360)
        dlg.setStyleSheet(
            f"QDialog{{background:{C['s1']};border-radius:16px;}}" + inp_style(10))
        dlg.res = None
        vl = QVBoxLayout(dlg)
        vl.setContentsMargins(24, 22, 24, 22)
        vl.setSpacing(12)
        vl.addWidget(L("Class Details", 16, bold=True))
        frm = QFormLayout()
        frm.setSpacing(10)
        subj = QLineEdit(entry["subject"] if entry else "")
        subj.setPlaceholderText("Subject name")
        dcb = QComboBox()
        dcb.addItems(DAYS)
        if entry:
            dcb.setCurrentText(entry["day"])
        elif day:
            dcb.setCurrentText(day)
        st = QTimeEdit()
        st.setDisplayFormat("HH:mm")
        et = QTimeEdit()
        et.setDisplayFormat("HH:mm")
        if entry:
            st.setTime(QTime.fromString(entry["start"], "HH:mm"))
            et.setTime(QTime.fromString(entry["end"], "HH:mm"))
        else:
            st.setTime(QTime(8, 0))
            et.setTime(QTime(9, 0))
        teacher = QLineEdit(entry.get("teacher", "") if entry else "")
        teacher.setPlaceholderText("Optional")
        frm.addRow(L("Subject", 12), subj)
        frm.addRow(L("Day", 12), dcb)
        tr = QHBoxLayout()
        tr.addWidget(st)
        tr.addWidget(L("→", 12))
        tr.addWidget(et)
        frm.addRow(L("Time", 12), tr)
        frm.addRow(L("Teacher", 12), teacher)
        vl.addLayout(frm)
        color = [entry["color"] if entry else SUBJ_COLS[0]]
        cr = QHBoxLayout()
        cr.addWidget(L("Color", 12))
        swatches = []
        for col in SUBJ_COLS:
            b = QPushButton()
            b.setFixedSize(22, 22)
            b.setStyleSheet(
                f"QPushButton{{background:{col};border-radius:11px;border:2.5px solid {'white' if col == color[0] else 'transparent'};}}QPushButton:hover{{border:2.5px solid white;}}")

            def pick(_, c=col):
                color[0] = c
                for sw, sc in swatches:
                    sw.setStyleSheet(
                        f"QPushButton{{background:{sc};border-radius:11px;border:2.5px solid {'white' if sc == c else 'transparent'};}}QPushButton:hover{{border:2.5px solid white;}}")
            b.clicked.connect(pick)
            swatches.append((b, col))
            cr.addWidget(b)
        cr.addStretch()
        vl.addLayout(cr)
        br = QHBoxLayout()
        br.setSpacing(10)
        cb2 = QPushButton("Cancel")
        cb2.setStyleSheet(btn_ghost())
        cb2.clicked.connect(dlg.reject)
        sv = QPushButton("Save")
        sv.setStyleSheet(btn_primary())

        def save():
            dlg.res = {"subject": subj.text().strip() or "Class", "day": dcb.currentText(),
                       "start": st.time().toString("HH:mm"), "end": et.time().toString("HH:mm"),
                       "teacher": teacher.text().strip(), "color": color[0]}
            dlg.accept()
        sv.clicked.connect(save)
        br.addWidget(cb2)
        br.addWidget(sv)
        vl.addLayout(br)
        if dlg.exec_() and dlg.res:
            if entry:
                idx = self.entries.index(entry)
                self.entries[idx] = dlg.res
            else:
                self.entries.append(dlg.res)
            self._refresh()


# ═══════════════════════════════════════════════════════
#  STICKY NOTES
# ═══════════════════════════════════════════════════════
NOTE_COLS = ["#fbbf24", "#34d399", "#60a5fa", "#f87171",
             "#c084fc", "#fb923c", "#38bdf8", "#f472b6"]


class FloatingNote(QWidget):
    def __init__(self, note):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.note = note
        self._drag = None
        self.setMinimumSize(220, 180)
        self.resize(250, 215)
        self._build()

    def _build(self):
        c = self.note["color"]
        self.fr = QFrame(self)
        self.fr.setStyleSheet(
            f"QFrame{{background:{c};border-radius:14px;border:none;}}")
        fl = QVBoxLayout(self.fr)
        fl.setContentsMargins(12, 8, 12, 12)
        fl.setSpacing(5)
        top = QHBoxLayout()
        dl = QLabel("⠿")
        dl.setStyleSheet(
            "color:rgba(0,0,0,0.28);font-size:13px;background:transparent;")
        top.addWidget(dl)
        ts = QLabel(self.note.get("timestamp", ""))
        ts.setStyleSheet(
            "color:rgba(0,0,0,0.38);font-size:10px;background:transparent;")
        top.addWidget(ts, 1)
        xb = QPushButton("✕")
        xb.setFixedSize(20, 20)
        xb.setStyleSheet(
            "QPushButton{background:rgba(0,0,0,0.12);border:none;border-radius:10px;color:rgba(0,0,0,0.4);font-size:9px;}QPushButton:hover{background:rgba(0,0,0,0.3);color:white;}")
        xb.clicked.connect(self.hide)
        top.addWidget(xb)
        fl.addLayout(top)
        self.txt = QTextEdit(self.note.get("text", ""))
        self.txt.setStyleSheet(
            "background:transparent;border:none;color:rgba(0,0,0,0.82);font-size:13px;")
        self.txt.setPlaceholderText("Write here…")
        self.txt.textChanged.connect(
            lambda: self.note.update({"text": self.txt.toPlainText()}))
        fl.addWidget(self.txt, 1)

    def resizeEvent(self, _): self.fr.setGeometry(
        0, 0, self.width(), self.height())

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag = e.globalPos()-self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self._drag and e.buttons() == Qt.LeftButton:
            self.move(e.globalPos()-self._drag)

    def mouseReleaseEvent(self, _): self._drag = None


class NotesPage(QWidget):
    def __init__(self):
        super().__init__()
        self.notes = []
        self._floats = []
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._build()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 20, 28, 20)
        root.setSpacing(14)
        top = QHBoxLayout()
        top.addWidget(L("Sticky Notes", 24, bold=True))
        top.addStretch()
        pb = QPushButton("⊞  Pop All")
        pb.setStyleSheet(btn_ghost(36))
        pb.clicked.connect(self._pop_all)
        top.addWidget(pb)
        nb = QPushButton("+ New Note")
        nb.setStyleSheet(btn_primary(C['amber'], 36, 10, 13))
        nb.clicked.connect(self._add)
        top.addWidget(nb)
        root.addLayout(top)
        root.addWidget(
            L("Click ⊞ on a note to float it as a draggable window", 12, C['t4']))
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setStyleSheet("QScrollArea{background:transparent;border:none;}")
        self._gw = QWidget()
        self._gw.setStyleSheet("background:transparent;")
        self._grid = QGridLayout(self._gw)
        self._grid.setSpacing(14)
        self._grid.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        sc.setWidget(self._gw)
        root.addWidget(sc)
        self._refresh()

    def _refresh(self):
        while self._grid.count():
            it = self._grid.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        for i, n in enumerate(self.notes):
            self._grid.addWidget(self._note_card(n, i), i//3, i % 3)

    def _note_card(self, note, idx):
        c = note["color"]
        f = QFrame()
        f.setFixedSize(240, 205)
        f.setStyleSheet(
            f"QFrame{{background:{c}20;border:1.5px solid {c}50;border-radius:15px;}}")
        fl = QVBoxLayout(f)
        fl.setContentsMargins(14, 10, 14, 12)
        fl.setSpacing(6)
        top = QHBoxLayout()
        dot = QLabel("●")
        dot.setStyleSheet(
            f"color:{c};font-size:11px;background:transparent;border:none;")
        top.addWidget(dot)
        ts = L(note.get("timestamp", ""), 10, C['t4'])
        top.addWidget(ts, 1)
        pb = QPushButton("⊞")
        pb.setFixedSize(22, 22)
        pb.setStyleSheet(
            f"QPushButton{{background:transparent;color:{C['t4']};border:none;border-radius:11px;font-size:11px;}}QPushButton:hover{{background:{c}33;color:{c};}}")
        pb.clicked.connect(lambda _, i=idx: self._pop(i))
        top.addWidget(pb)
        xb = QPushButton("✕")
        xb.setFixedSize(22, 22)
        xb.setStyleSheet(
            f"QPushButton{{background:transparent;color:{C['t4']};border:none;border-radius:11px;font-size:10px;}}QPushButton:hover{{background:{C['red']}22;color:{C['red']};}}")
        xb.clicked.connect(lambda _, i=idx: self._del(i))
        top.addWidget(xb)
        fl.addLayout(top)
        txt = QTextEdit(note["text"])
        txt.setStyleSheet(
            f"background:transparent;border:none;color:{C['t1']};font-size:13px;")
        txt.textChanged.connect(lambda te=txt, i=idx: self._upd(i, te))
        fl.addWidget(txt, 1)
        return f

    def _add(self):
        self.notes.append({"text": "", "color": random.choice(
            NOTE_COLS), "timestamp": datetime.now().strftime("%b %d, %H:%M")})
        self._refresh()

    def _del(self, i): self.notes.pop(i); self._refresh()

    def _upd(self, i, te):
        if i < len(self.notes):
            self.notes[i]["text"] = te.toPlainText()

    def _pop(self, i):
        if i >= len(self.notes):
            return
        fw = FloatingNote(self.notes[i])
        scr = QApplication.desktop().availableGeometry()
        fw.move(scr.center().x()-125+len(self._floats)*22,
                scr.center().y()-107+len(self._floats)*22)
        fw.show()
        self._floats.append(fw)

    def _pop_all(self):
        for i in range(len(self.notes)):
            self._pop(i)

# ═══════════════════════════════════════════════════════
#  MAIN WINDOW
# ═══════════════════════════════════════════════════════


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("TimeSuite")
        self.setMinimumSize(WIN_W, WIN_H)
        self._theme = "dark"
        self._minis = []
        self.N = Notifier(self)
        mc = MiniClock(0)
        mc.show()
        self._minis.append(mc)
        self._build()
        self._apply_theme()
        self._load()

    def _build(self):
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        hl = QHBoxLayout(root)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(0)

        # sidebar
        self._sb = QFrame()
        self._sb.setFixedWidth(200)
        sl = QVBoxLayout(self._sb)
        sl.setContentsMargins(10, 18, 10, 18)
        sl.setSpacing(3)
        logo = QLabel("TimeSuite")
        logo.setStyleSheet(
            f"font-size:16px;font-weight:700;color:{C['t1']};padding:0 8px 16px 8px;background:transparent;")
        sl.addWidget(logo)
        self._nav = []
        for icon, text, idx in [("🕐", "Clock", 0), ("⏱", "Timers", 1), ("🧘", "Focus", 2), ("📅", "Timetable", 3), ("📝", "Notes", 4)]:
            b = QPushButton(f"  {icon}   {text}")
            b.setFixedHeight(44)
            b.setCheckable(True)
            b.setStyleSheet(self._nav_style(False))
            b.clicked.connect(lambda _, i=idx: self._goto(i))
            self._nav.append(b)
            sl.addWidget(b)
        sl.addStretch()
        spawn = QPushButton("⊞  New Mini Clock")
        spawn.setFixedHeight(34)
        spawn.setStyleSheet(
            f"QPushButton{{background:transparent;color:{C['t3']};border:none;border-radius:9px;text-align:left;padding:0 12px;font-size:12px;}}QPushButton:hover{{background:{C['s3']};color:{C['t1']};}}")
        spawn.clicked.connect(self._spawn_mini)
        sl.addWidget(spawn)
        self._thb = QPushButton("☀  Light Mode")
        self._thb.setFixedHeight(34)
        self._thb.setStyleSheet(
            f"QPushButton{{background:transparent;color:{C['t3']};border:none;border-radius:9px;text-align:left;padding:0 12px;font-size:12px;}}QPushButton:hover{{background:{C['s3']};color:{C['t1']};}}")
        self._thb.clicked.connect(self._toggle_theme)
        sl.addWidget(self._thb)
        hl.addWidget(self._sb)
        div = QFrame()
        div.setFixedWidth(1)
        div.setStyleSheet(f"background:{C['border']};")
        self._div = div
        hl.addWidget(div)

        # pages
        self._stk = QStackedWidget()
        self._pg_clock = ClockPage()
        self._pg_timer = TimersPage(self.N)
        self._pg_focus = FocusPage(self.N)
        self._pg_tt = TimetablePage()
        self._pg_notes = NotesPage()
        for pg in [self._pg_clock, self._pg_timer, self._pg_focus, self._pg_tt, self._pg_notes]:
            self._stk.addWidget(pg)
        hl.addWidget(self._stk, 1)
        self._goto(0)

    def _nav_style(self, active):
        if active:
            return (f"QPushButton{{background:{C['sel']};color:{C['blue']};border:none;border-radius:10px;"
                    f"text-align:left;font-size:13px;font-weight:600;}}")
        return (f"QPushButton{{background:transparent;color:{C['t3']};border:none;border-radius:10px;"
                f"text-align:left;font-size:13px;font-weight:400;}}"
                f"QPushButton:hover{{background:{C['s3']};color:{C['t1']};}}")

    def _goto(self, idx):
        self._stk.setCurrentIndex(idx)
        for i, b in enumerate(self._nav):
            b.setChecked(i == idx)
            b.setStyleSheet(self._nav_style(i == idx))

    def _apply_theme(self):
        global C
        C = DARK if self._theme == "dark" else LIGHT
        self.setStyleSheet(css())
        self._sb.setStyleSheet(
            f"QFrame{{background:{C['sidebar']};border:none;border-right:1px solid {C['border']};}}")
        self._div.setStyleSheet(f"background:{C['border']};")

    def _toggle_theme(self):
        self._theme = "light" if self._theme == "dark" else "dark"
        self._thb.setText("🌙  Dark Mode" if self._theme ==
                          "light" else "☀  Light Mode")
        self._apply_theme()

    def _spawn_mini(self):
        mc = MiniClock(len(self._minis))
        mc.show()
        self._minis.append(mc)

    def _save(self):
        try:
            with open(DATA, "w") as f:
                json.dump({"entries": self._pg_tt.entries, "notes": self._pg_notes.notes,
                           "alarms": self._pg_timer._alarms, "theme": self._theme}, f, indent=2)
        except:
            pass

    def _load(self):
        if not os.path.exists(DATA):
            return
        try:
            with open(DATA) as f:
                d = json.load(f)
            self._pg_tt.entries = d.get("entries", [])
            self._pg_tt._refresh()
            self._pg_notes.notes = d.get("notes", [])
            self._pg_notes._refresh()
            self._pg_timer._alarms = d.get("alarms", [])
            self._pg_timer._refresh_alarms()
            t = d.get("theme", "dark")
            if t != self._theme:
                self._theme = t
                self._apply_theme()
        except:
            pass

    def closeEvent(self, e):
        self._save()
        for mc in self._minis:
            try:
                mc.close()
            except:
                pass
        for fw in self._pg_notes._floats:
            try:
                fw.close()
            except:
                pass
        super().closeEvent(e)

# ═══════════════════════════════════════════════════════


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("TimeSuite")
    app.setStyle("Fusion")
    try:
        import pytz
    except ImportError:
        os.system(f'"{sys.executable}" -m pip install pytz -q')
    win = MainWindow()
    win.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()

