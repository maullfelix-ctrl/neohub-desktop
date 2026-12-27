"""Neon Hub Afterglow: the tokens, fonts and icons (from the design handoff)."""
import os
import sys

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

# ---- color
GROUND = "#000000"
SURFACE = "#050805"
GLASS_A, GLASS_B = "#10200C", "#050805"          # glass: 160deg, A -> B at 72 %
LINE1 = "#1D3D0C"                                # hairlines
LINE2 = "#2A5A12"                                # borders of things you can press
LIME = "#66FF00"                                 # the one lit thing
DIM = "#16300A"                                  # empty progress, unlit blocks
TINT = QColor(102, 255, 0, 28)                   # selected, not focused
TINT_LINE = QColor(102, 255, 0, 122)
MINT = "#EFFFFF"                                 # main text
GREY = "#9FBF8F"                                 # secondary text
FRAME = QColor(255, 255, 255, 235)               # the white frame (focused tile; Samsung keys)
ALERT = "#FF8A00"

# ---- type: NeoPixel (titles), Share Tech Mono (labels, numbers), Chakra Petch (reading)
PIXEL, MONO, UI = "NeoPixel", "Share Tech Mono", "Chakra Petch"

HERE = os.path.dirname(os.path.abspath(__file__))
if getattr(sys, "frozen", False):                # the installed app (PyInstaller)
    HERE = os.path.join(sys._MEIPASS, "neohub_desktop")
FONT_DIR = os.path.join(HERE, "fonts")


def data_dir():
    base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), ".local", "share")
    d = os.path.join(base, "NeoHub")
    os.makedirs(d, exist_ok=True)
    return d


PIXEL_FILE = os.path.join(data_dir(), "NeoPixel-Regular.otf")   # copied from NeonMo (personal-use font)


def load_fonts():
    for f in ("ShareTechMono-Regular.ttf", "ChakraPetch-Medium.ttf", "ChakraPetch-SemiBold.ttf"):
        QFontDatabase.addApplicationFont(os.path.join(FONT_DIR, f))
    load_pixel()


def load_pixel():
    """NeoPixel if we have it; until then titles fall back to Share Tech Mono."""
    if os.path.isfile(PIXEL_FILE) and QFontDatabase.addApplicationFont(PIXEL_FILE) >= 0:
        return True
    return False


def has_pixel():
    return PIXEL in QFontDatabase.families()


def font(kind="ui", size=15, weight=500, spacing=None):
    if kind == "pixel":
        f = QFont(PIXEL if has_pixel() else MONO)
        f.setLetterSpacing(QFont.AbsoluteSpacing, 3 if spacing is None else spacing)
    elif kind == "mono":
        f = QFont(MONO)
        f.setLetterSpacing(QFont.AbsoluteSpacing, 1.5 if spacing is None else spacing)
    else:
        f = QFont(UI)
        f.setWeight(QFont.Weight(600 if weight >= 600 else 500))
    f.setPixelSize(size)
    f.setHintingPreference(QFont.PreferNoHinting)
    return f


QSS = f"""
* {{ outline: none; }}
QWidget {{ background: transparent; color: {MINT}; }}
QMainWindow, #root {{ background: {GROUND}; }}
QToolTip {{ background: {SURFACE}; color: {MINT}; border: 1px solid {LINE2}; padding: 6px 8px; border-radius: 8px; }}
QScrollArea {{ border: 0; }}
QScrollBar:vertical {{ width: 8px; background: transparent; margin: 4px 0; }}
QScrollBar::handle:vertical {{ background: {LINE2}; border-radius: 4px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ height: 0; background: none; }}
QScrollBar:horizontal {{ height: 0; }}
QLineEdit {{ background: {SURFACE}; border: 1px solid {LINE2}; border-radius: 14px; padding: 0 14px; min-height: 44px;
  color: {MINT}; selection-background-color: {LINE2}; font-family: "{UI}"; font-size: 16px; }}
QLineEdit:focus {{ border: 2px solid {LIME}; }}
QMenu {{ background: {SURFACE}; border: 1px solid {LINE2}; border-radius: 12px; padding: 6px; }}
QMenu::item {{ padding: 8px 18px; border-radius: 8px; }}
QMenu::item:selected {{ background: rgba(102,255,0,28); }}
"""

# ---- icons: simple line drawings, 1.8 px stroke (24 x 24 grid)
P = {
    "up": '<path d="M6 15l6-6 6 6"/>', "down": '<path d="M6 9l6 6 6-6"/>',
    "left": '<path d="M15 6l-6 6 6 6"/>', "right": '<path d="M9 6l6 6-6 6"/>',
    "pause": '<rect x="6.5" y="5" width="3.5" height="14" rx="1"/><rect x="14" y="5" width="3.5" height="14" rx="1"/>',
    "play": '<path d="M7 5l12 7-12 7z"/>',
    "b10": '<path d="M4 12a8 8 0 1 0 3-6.2"/><path d="M4 4v5h5"/>', "f10": '<path d="M20 12a8 8 0 1 1-3-6.2"/><path d="M20 4v5h-5"/>',
    "rw": '<path d="M11 6l-7 6 7 6zM20 6l-7 6 7 6z"/>', "ff": '<path d="M13 6l7 6-7 6zM4 6l7 6-7 6z"/>',
    "prev": '<path d="M18 6l-9 6 9 6zM6 6v12"/>', "next": '<path d="M6 6l9 6-9 6zM18 6v12"/>',
    "tv": '<rect x="2" y="5" width="20" height="14" rx="2"/><path d="M10 9.5l4.5 2.5-4.5 2.5z"/>',
    "apps": '<rect x="3" y="3" width="7" height="7" rx="2"/><rect x="14" y="3" width="7" height="7" rx="2"/>'
            '<rect x="3" y="14" width="7" height="7" rx="2"/><rect x="14" y="14" width="7" height="7" rx="2"/>',
    "music": '<path d="M9 18V5l11-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="17" cy="16" r="3"/>',
    "mo": '<rect x="5" y="5" width="14" height="14" rx="2"/><path d="M9 9h6v6H9zM9 2v3M15 2v3M9 19v3M15 19v3M2 9h3M2 15h3M19 9h3M19 15h3"/>',
    "gear": '<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9l2.1 2.1M17 17l2.1 2.1M4.9 19.1L7 17M17 7l2.1-2.1"/>',
    "kb": '<rect x="3" y="6" width="18" height="12" rx="2"/><path d="M7 10h.01M11 10h.01M15 10h.01M8 14h8"/>',
    "back": '<path d="M10 7l-5 5 5 5M5 12h14"/>', "home": '<path d="M3 11l9-7 9 7v9h-6v-6H9v6H3z"/>',
    "subs": '<rect x="2" y="5" width="20" height="14" rx="2"/><path d="M6 13h5M13 13h5M6 16h8"/>',
    "audio": '<path d="M4 9h4l5-4v14l-5-4H4z"/><path d="M17 9a4 4 0 0 1 0 6"/>',
    "speed": '<path d="M4 17a8 8 0 1 1 16 0"/><path d="M12 17l4-5"/>', "chap": '<path d="M4 6h16M4 12h16M4 18h10"/>',
    "skip": '<path d="M5 5l9 7-9 7zM18 5v14"/>', "full": '<path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/>',
    "stop": '<rect x="6" y="6" width="12" height="12" rx="2"/>',
    "vol": '<path d="M4 9h4l5-4v14l-5-4H4z"/><path d="M17 9a4 4 0 0 1 0 6M19.5 6.5a8 8 0 0 1 0 11"/>',
    "laptop": '<rect x="4" y="5" width="16" height="11" rx="1.5"/><path d="M2 19h20"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="M16 16l5 5"/>',
    "queue": '<path d="M4 6h12M4 12h12M4 18h8M18 15v6M15 18h6"/>',
    "input": '<rect x="3" y="5" width="18" height="12" rx="2"/><path d="M8 21h8M12 8v5M9.5 10.5L12 13l2.5-2.5"/>',
    "game": '<path d="M6 11h4M8 9v4M15 12h.01M18 10h.01"/><path d="M5 6h14a3 3 0 0 1 3 3v6a3 3 0 0 1-3 3H5a3 3 0 0 1-3-3V9a3 3 0 0 1 3-3z"/>',
    "pc": '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/>',
    "moon": '<path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/>',
    "sun": '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.5 1.5M17.5 17.5L19 19M5 19l1.5-1.5M17.5 6.5L19 5"/>',
    "key": '<circle cx="8" cy="15" r="4"/><path d="M11 12l9-9M17 6l3 3"/>',
    "stream": '<path d="M5 12a7 7 0 0 1 14 0M8.5 12a3.5 3.5 0 0 1 7 0"/><circle cx="12" cy="12" r="1"/>',
    "heartbeat": '<path d="M3 12h4l2-5 4 10 2-5h6"/>',
    "pin": '<path d="M9 3h6l-1 6 3 3H7l3-3z"/><path d="M12 12v9"/>',
    "power": '<path d="M12 3v8M6.3 6.3a8 8 0 1 0 11.4 0"/>', "ok": '<circle cx="12" cy="12" r="9"/><path d="M8.5 12l2.5 2.5 4.5-5"/>',
    "chev": '<path d="M6 9l6 6 6-6"/>', "samsung": '<rect x="2" y="4" width="20" height="13" rx="2"/><path d="M8 21h8M12 17v4"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>', "minus": '<path d="M5 12h14"/>', "x": '<path d="M6 6l12 12M18 6L6 18"/>',
    "drop": '<path d="M12 3v12M7 10l5 5 5-5"/><rect x="3" y="17" width="18" height="4" rx="1"/>',
    "film": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 4v16M17 4v16M3 9h4M3 15h4M17 9h4M17 15h4"/>',
    "cursor": '<path d="M5 3l14 8-6 2-2 6z"/>', "visual": '<path d="M3 12h3l3-7 4 14 3-9 2 2h3"/>',
    "heart": '<path d="M12 20s-7-4.5-7-10a4 4 0 0 1 7-2.5A4 4 0 0 1 19 10c0 5.5-7 10-7 10z"/>',
    "link": '<path d="M10 14a4 4 0 0 0 5.6 0l3-3a4 4 0 0 0-5.6-5.6l-1 1"/><path d="M14 10a4 4 0 0 0-5.6 0l-3 3a4 4 0 0 0 5.6 5.6l1-1"/>',
    "refresh": '<path d="M20 12a8 8 0 1 1-2.3-5.7"/><path d="M20 4v5h-5"/>',
}


def svg(name, color=LIME, width=1.8, fill=False):
    body = P.get(name, P["x"])
    if fill:
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="{color}" stroke="none">{body}</svg>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" '
            f'stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round">{body}</svg>')


_CACHE = {}


def pix(name, color=LIME, size=20, dpr=2.0, fill=False):
    key = (name, str(color), size, dpr, fill)
    if key not in _CACHE:
        r = QSvgRenderer(QByteArray(svg(name, color if isinstance(color, str) else color.name(), fill=fill).encode()))
        pm = QPixmap(int(size * dpr), int(size * dpr))
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        r.render(p, QRectF(0, 0, size * dpr, size * dpr))
        p.end()
        pm.setDevicePixelRatio(dpr)
        _CACHE[key] = pm
    return _CACHE[key]


def draw_icon(p, name, rect, color=LIME, fill=False):
    """Draw an icon centered in rect (any QRect/QRectF)."""
    s = int(min(rect.width(), rect.height()))
    pm = pix(name, color, s, max(2.0, p.device().devicePixelRatioF()), fill)
    p.drawPixmap(int(rect.x() + (rect.width() - s) / 2), int(rect.y() + (rect.height() - s) / 2), pm)


_N_CELLS = ((0, 0), (1, 0), (2, 0), (3, 0), (4, 0), (1, 1), (2, 2), (3, 3), (0, 4), (1, 4), (2, 4), (3, 4), (4, 4))


def _draw_a(p, size, state):
    """NeoHub's icon A (the pixel N with the magenta glitch in the cut-corner frame), drawn on a
    72-unit grid; for the tray a dot on its corner says how NeonMo is."""
    from PySide6.QtGui import QPainterPath, QPen
    p.save()
    p.scale(size / 72.0, size / 72.0)
    if state == "off":
        p.setOpacity(0.45)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(GROUND))
    p.drawRoundedRect(QRectF(0, 0, 72, 72), 16, 16)
    frame = QPainterPath()
    frame.moveTo(18, 12)
    for x, y in ((54, 12), (60, 18), (60, 54), (54, 60), (18, 60), (12, 54), (12, 18)):
        frame.lineTo(x, y)
    frame.closeSubpath()
    p.setBrush(Qt.NoBrush)
    if size >= 32:                                     # the glow, where there's room for it
        glow = QColor(LIME)
        glow.setAlpha(70)
        p.setPen(QPen(glow, 7, Qt.SolidLine, Qt.FlatCap, Qt.MiterJoin))
        p.drawPath(frame)
    p.setPen(QPen(QColor(LIME), 3.2 if size < 32 else 2.6, Qt.SolidLine, Qt.FlatCap, Qt.MiterJoin))
    p.drawPath(frame)
    p.setPen(Qt.NoPen)
    layers = ((LIME, 21.0, 0.0),) if size < 24 else (("#FF2BD6", 19.4, 0.0), (LIME, 21.0, 1.6))   # no glitch when tiny
    for colour, x0, shift in layers:
        p.setBrush(QColor(colour))
        for r, c in _N_CELLS:
            dx = shift if (r == 2 and colour == LIME) else 0.0
            p.drawRect(QRectF(x0 + c * 6 + dx, 21 + r * 6, 5.2, 5.2))
    p.setOpacity(1.0)
    if state in ("ok", "warn", "alert", "bad"):
        p.setBrush(QColor(GROUND))
        p.drawEllipse(QRectF(38, 38, 36, 36))
        p.setBrush(QColor(LIME if state == "ok" else ALERT))
        p.drawEllipse(QRectF(43, 43, 26, 26))
    p.restore()


def app_icon(state="plain"):
    """Icon A. 'plain' for the window, taskbar and notices; for the tray 'ok' (lime dot: fine),
    'off' (faded: asleep or away) or anything else (orange dot: needs a look)."""
    if state not in ("plain", "ok", "off"):
        state = "alert"
    icon = QIcon()
    for size in (16, 20, 24, 32, 40, 48, 64, 128, 256):
        pm = QPixmap(size, size)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        _draw_a(p, size, state)
        p.end()
        icon.addPixmap(pm)
    return icon
