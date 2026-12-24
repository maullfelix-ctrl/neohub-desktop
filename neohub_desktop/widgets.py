"""The Afterglow components, painted by hand so they match the boards."""
import math

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QBrush, QColor, QFontMetrics, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkRequest
from PySide6.QtWidgets import QAbstractButton, QFrame, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from . import theme as T


def qc(c, a=None):
    c = QColor(c)
    if a is not None:
        c.setAlpha(a)
    return c


def glow(p, rect, radius, color=T.LIME, strength=1.0, rings=7, spread=2.6):
    """A soft halo around a rounded rect (the breathing focus glow, painted)."""
    p.save()
    p.setPen(Qt.NoPen)
    for i in range(rings, 0, -1):
        g = i * spread
        p.setBrush(qc(color, int(16 * strength * (1 - i / (rings + 1)) + 3)))
        p.drawRoundedRect(rect.adjusted(-g, -g, g, g), radius + g, radius + g)
    p.restore()


def glass_brush(r):
    a = math.radians(160 - 90)                     # CSS 160deg: down and a little right
    c = r.center()
    d = (abs(r.width() * math.cos(a)) + abs(r.height() * math.sin(a))) / 2
    g = QLinearGradient(QPointF(c.x() - d * math.cos(a), c.y() - d * math.sin(a)),
                        QPointF(c.x() + d * math.cos(a), c.y() + d * math.sin(a)))
    g.setColorAt(0, QColor(T.GLASS_A))
    g.setColorAt(0.72, QColor(T.GLASS_B))
    g.setColorAt(1, QColor(T.GLASS_B))
    return QBrush(g)


# ---------------------------------------------------------------- text
PIXEL_LABELS = []                  # NeoPixel labels: refreshed when the font arrives from NeonMo


def refresh_pixel():
    import shiboken6
    for w, size, spacing in list(PIXEL_LABELS):
        if shiboken6.isValid(w):
            w.setFont(T.font("pixel", size, spacing=spacing))
        else:
            PIXEL_LABELS.remove((w, size, spacing))


def label(text="", kind="ui", size=15, color=T.MINT, weight=500, upper=False, wrap=False, spacing=None):
    w = QLabel(text.upper() if upper else text)
    w.setFont(T.font(kind, size, weight, spacing))
    if kind == "pixel":
        PIXEL_LABELS.append((w, size, spacing))
    w.setStyleSheet(f"color: {color if isinstance(color, str) else color.name()}; background: transparent;")
    w.setWordWrap(wrap)
    w.setTextInteractionFlags(Qt.NoTextInteraction)
    return w


def hud(text, lime=False, size=12):
    return label(text.upper(), "mono", size, T.LIME if lime else T.GREY)


def ptitle(text, size=24):
    w = label(text.upper(), "pixel", size, T.LIME)
    w.setGraphicsEffect(None)
    return w


def body(text, size=15, color=T.GREY, wrap=True):
    return label(text, "ui", size, color, 500, wrap=wrap)


def hbox(*items, spacing=8, margins=(0, 0, 0, 0)):
    lay = QHBoxLayout()
    lay.setSpacing(spacing)
    lay.setContentsMargins(*margins)
    for it in items:
        if it is None:
            lay.addStretch(1)
        elif isinstance(it, int):
            lay.addSpacing(it)
        elif isinstance(it, QWidget):
            lay.addWidget(it)
        else:
            lay.addLayout(it)
    return lay


def vbox(*items, spacing=8, margins=(0, 0, 0, 0)):
    lay = QVBoxLayout()
    lay.setSpacing(spacing)
    lay.setContentsMargins(*margins)
    for it in items:
        if it is None:
            lay.addStretch(1)
        elif isinstance(it, int):
            lay.addSpacing(it)
        elif isinstance(it, QWidget):
            lay.addWidget(it)
        else:
            lay.addLayout(it)
    return lay


# ---------------------------------------------------------------- surfaces
class Card(QFrame):
    """surface (rows, panels), glass (featured), focus (lime border + glow), dashed (empty states)."""

    def __init__(self, mode="surface", radius=16, parent=None):
        super().__init__(parent)
        self.mode, self.radius = mode, radius
        self.alert = False
        self.setAttribute(Qt.WA_StyledBackground, False)

    def set_mode(self, mode):
        self.mode = mode
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        if self.mode == "dashed":
            pen = QPen(qc(T.LINE2), 1.5, Qt.DashLine)
            pen.setDashPattern([5, 4])
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(r, self.radius, self.radius)
            return
        if self.mode == "glass":
            p.setBrush(glass_brush(r))
        elif self.mode == "focus":
            p.setBrush(glass_brush(r))
        else:
            p.setBrush(qc(T.SURFACE))
        border = T.ALERT if self.alert else (T.LIME if self.mode == "focus" else T.LINE1)
        p.setPen(QPen(qc(border, 140 if self.alert else 255), 2 if self.mode == "focus" else 1))
        p.drawRoundedRect(r, self.radius, self.radius)
        if self.mode in ("glass", "focus"):                    # the faint top highlight
            p.setPen(QPen(qc(T.MINT, 20), 1))
            p.drawLine(QPointF(r.left() + self.radius, r.top() + 1.5), QPointF(r.right() - self.radius, r.top() + 1.5))


# ---------------------------------------------------------------- buttons
class Button(QAbstractButton):
    """primary (lime pill) | white (Samsung) | secondary | round | big | ghost | mini | tab"""

    def __init__(self, text="", icon=None, kind="secondary", key=None, small=None, parent=None, tip=None):
        super().__init__(parent)
        self.kind, self.icon_name, self.key, self.small = kind, icon, key, small
        self.selected = False
        self.hover = False
        self.setText(text)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.NoFocus)
        if tip:
            self.setToolTip(tip)
        self.setMouseTracking(True)
        self._size()

    def _size(self):
        k = self.kind
        if k == "big":
            self.setFixedSize(92, 92)
        elif k == "round":
            self.setFixedSize(48, 48)
        elif k == "ghost":
            self.setFixedSize(58, 58)
        else:
            fm = QFontMetrics(self._font())
            w = fm.horizontalAdvance(self.text()) + (32 if self.text() else 24)
            if self.icon_name:
                w += 22 + (6 if self.text() else 0)
            if self.key:
                w += QFontMetrics(T.font("mono", 10)).horizontalAdvance(self.key) + 22
            if k == "tab":                               # drawn in ui 16, words only, room for the lit dot
                w = QFontMetrics(T.font("ui", 16)).horizontalAdvance(self.text()) + 52
            h = {"mini": 30, "tab": 42}.get(k, 40)
            self.setMinimumSize(max(w, h), h)
            self.setFixedHeight(h)
        self.setSizePolicy(QSizePolicy.Preferred if k == "tab" else QSizePolicy.Fixed, QSizePolicy.Fixed)

    def _font(self):
        if self.kind == "mini":
            return T.font("mono", 11, spacing=1)
        if self.kind in ("primary", "white"):
            return T.font("ui", 14, 600)
        return T.font("ui", 14)

    def set_icon(self, name):
        self.icon_name = name
        self.update()

    def set_text(self, t):
        self.setText(t)
        self._size()
        self.update()

    def set_selected(self, on):
        self.selected = on
        self.update()

    def sizeHint(self):
        return self.minimumSize() if self.kind not in ("big", "round", "ghost") else self.size()

    def enterEvent(self, e):
        self.hover = True
        self.update()

    def leaveEvent(self, e):
        self.hover = False
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if not self.isEnabled():
            p.setOpacity(0.38)
        down = self.isDown()
        r = QRectF(self.rect())
        k = self.kind
        if k in ("round", "big"):
            inset = 8 if k == "big" else 0
            c = r.adjusted(inset, inset, -inset, -inset)
            if k == "big":
                glow(p, c, c.width() / 2, strength=1.25 if self.hover else 1.0, rings=6, spread=1.4)
            p.setPen(Qt.NoPen)
            p.setBrush(qc("#8CFF40" if down else T.LIME))
            p.drawEllipse(c)
            s = c.width() * (0.4 if k == "big" else 0.42)
            T.draw_icon(p, self.icon_name or "play", QRectF(c.center().x() - s / 2, c.center().y() - s / 2, s, s), "#000000")
            return
        if k == "ghost":
            c = r.adjusted(1, 1, -1, -1)
            p.setPen(QPen(qc(T.LIME if down else (T.LINE2 if not self.hover else "#3f7f1c")), 1))
            p.setBrush(qc("#0b1a07" if (down or self.hover) else T.SURFACE))
            p.drawEllipse(c)
            if self.small:
                T.draw_icon(p, self.icon_name, QRectF(c.center().x() - 10, c.top() + 11, 20, 20))
                p.setFont(T.font("mono", 9, spacing=1))
                p.setPen(qc(T.GREY))
                p.drawText(QRectF(c.left(), c.top() + 33, c.width(), 14), Qt.AlignCenter, self.small.upper())
            else:
                T.draw_icon(p, self.icon_name, QRectF(c.center().x() - 11, c.center().y() - 11, 22, 22))
            return
        if k == "tab":                                   # a section list item (Settings), like the TV's
            pr = r.adjusted(1, 1, -1, -1)
            on = self.selected or self.isChecked()
            if on:
                p.setBrush(T.TINT)
                p.setPen(QPen(T.TINT_LINE, 1))
                p.drawRoundedRect(pr, 12, 12)
                d = QRectF(pr.right() - 22, pr.center().y() - 4, 8, 8)
                glow(p, d, 4, T.LIME, 0.8, 3, 1.4)
                p.setPen(Qt.NoPen)
                p.setBrush(qc(T.LIME))
                p.drawEllipse(d)
            elif self.hover:
                p.setBrush(qc(T.SURFACE))
                p.setPen(QPen(qc(T.LINE1), 1))
                p.drawRoundedRect(pr, 12, 12)
            p.setFont(T.font("ui", 16))
            p.setPen(qc(T.MINT if on or self.hover else T.GREY))
            p.drawText(pr.adjusted(16, 0, -30, 0), Qt.AlignVCenter | Qt.AlignLeft, self.text())
            return
        # pills
        pr = r.adjusted(1, 1, -1, -1)
        rad = pr.height() / 2
        fg, icon_c = T.MINT, T.LIME
        if k == "primary":
            glow(p, pr, rad, strength=0.7, rings=4, spread=1.5) if pr.width() > 0 else None
            p.setPen(Qt.NoPen)
            p.setBrush(qc("#8CFF40" if down else T.LIME))
            fg = icon_c = "#000000"
        elif k == "white":
            p.setPen(Qt.NoPen)
            p.setBrush(qc("#FFFFFF" if down else T.MINT))
            fg = icon_c = "#000000"
        else:
            if self.selected or self.isChecked():
                p.setBrush(T.TINT)
                p.setPen(QPen(T.TINT_LINE, 1))
            else:
                p.setBrush(qc("#0b1a07" if down else T.SURFACE))
                p.setPen(QPen(qc(T.LIME if down else ("#3f7f1c" if self.hover else T.LINE2)), 1))
        p.drawRoundedRect(pr, rad, rad)
        # contents: [icon] text [key]
        p.setFont(self._font())
        fm = QFontMetrics(self._font())
        kfont = T.font("mono", 10, spacing=1)
        kw = QFontMetrics(kfont).horizontalAdvance(self.key) + 12 if self.key else 0
        tw = fm.horizontalAdvance(self.text())
        iw = 18 if self.icon_name else 0
        total = iw + (8 if iw and tw else 0) + tw + (8 + kw if kw else 0)
        x = pr.center().x() - total / 2
        if iw:
            T.draw_icon(p, self.icon_name, QRectF(x, pr.center().y() - 9, 18, 18), icon_c)
            x += iw + (8 if tw else 0)
        if tw:
            p.setPen(qc(fg))
            p.drawText(QRectF(x, pr.top(), tw + 2, pr.height()), Qt.AlignVCenter | Qt.AlignLeft, self.text())
            x += tw + 8
        if kw:
            KeyCap.paint_cap(p, QRectF(x, pr.center().y() - 10, kw, 20), self.key,
                             "dark" if k in ("primary", "white") else "normal", small=True)


class KeyCap(QWidget):
    """A small round keycap: normal, lime (A), sent (lit), white-mode (on the Samsung strip)."""

    def __init__(self, text, mode="normal", parent=None):
        super().__init__(parent)
        self.text, self.mode = text, mode
        w = QFontMetrics(T.font("mono", 11)).horizontalAdvance(text) + 16
        self.setFixedSize(max(24, w), 24)

    def set_mode(self, m):
        self.mode = m
        self.update()

    @staticmethod
    def paint_cap(p, r, text, mode="normal", small=False):
        p.save()
        rad = r.height() / 2
        if mode == "lime":
            p.setPen(Qt.NoPen)
            p.setBrush(qc(T.LIME))
            fg = "#000000"
        elif mode == "sent":
            p.setPen(QPen(T.TINT_LINE, 1))
            p.setBrush(T.TINT)
            fg = T.LIME
        elif mode == "dark":
            p.setPen(QPen(qc("#000000", 110), 1))
            p.setBrush(Qt.NoBrush)
            fg = "#000000"
        else:
            p.setPen(QPen(qc(T.LINE2), 1))
            p.setBrush(Qt.NoBrush)
            fg = T.MINT
        p.drawRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), rad, rad)
        p.setPen(qc(fg))
        p.setFont(T.font("mono", 10 if small else 11, spacing=1))
        p.drawText(r, Qt.AlignCenter, text)
        p.restore()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        self.paint_cap(p, QRectF(self.rect()), self.text, self.mode)


class Chip(QWidget):
    """Status chip: a dot and a word. ok = lime dot, off = hollow grey ring, warn = orange dot."""

    def __init__(self, text="", state="ok", parent=None):
        super().__init__(parent)
        self.text, self.state = text, state
        self.setFixedHeight(30)
        self._fit()

    def _fit(self):
        self.setFixedWidth(QFontMetrics(T.font("ui", 13)).horizontalAdvance(self.text) + (40 if self.state else 26))

    def set(self, text, state):
        if (text, state) != (self.text, self.state):
            self.text, self.state = text, state
            self._fit()
            self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(qc(T.LINE1), 1))
        p.setBrush(qc(T.SURFACE))
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        x = 13
        if self.state:
            d = QRectF(x, r.center().y() - 4, 8, 8)
            if self.state == "off":
                p.setPen(QPen(qc(T.GREY), 1.5))
                p.setBrush(Qt.NoBrush)
            else:
                c = T.LIME if self.state == "ok" else T.ALERT
                glow(p, d, 4, c, 0.8, 3, 1.4)
                p.setPen(Qt.NoPen)
                p.setBrush(qc(c))
            p.drawEllipse(d)
            x += 16
        p.setPen(qc(T.MINT))
        p.setFont(T.font("ui", 13))
        p.drawText(QRectF(x, 0, r.width() - x, r.height()), Qt.AlignVCenter, self.text)


# ---------------------------------------------------------------- progress
class Track(QWidget):
    """4 px (or 6) lime-dim track with a lime fill; with a knob, it seeks on click and drag."""
    seek = Signal(float)

    def __init__(self, fat=False, knob=False, color=T.LIME, parent=None):
        super().__init__(parent)
        self.value, self.fat, self.knob, self.color = 0.0, fat, knob, color
        self.drag = None
        self.setFixedHeight(18 if knob else (6 if fat else 4))
        if knob:
            self.setCursor(Qt.PointingHandCursor)

    def set_value(self, v):
        v = max(0.0, min(1.0, v or 0.0))
        if self.drag is None and abs(v - self.value) > 1e-4:
            self.value = v
            self.update()

    def _frac(self, x):
        return max(0.0, min(1.0, (x - 7) / max(1, self.width() - 14)))

    def mousePressEvent(self, e):
        if self.knob and self.isEnabled():
            self.drag = self._frac(e.position().x())
            self.update()

    def mouseMoveEvent(self, e):
        if self.drag is not None:
            self.drag = self._frac(e.position().x())
            self.update()

    def mouseReleaseEvent(self, e):
        if self.drag is not None:
            v = self._frac(e.position().x())
            self.drag = None
            self.value = v
            self.update()
            self.seek.emit(v)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        h = 6 if self.fat else 4
        x0 = 7 if self.knob else 0
        w = self.width() - 2 * x0
        y = (self.height() - h) / 2
        v = self.drag if self.drag is not None else self.value
        p.setPen(Qt.NoPen)
        p.setBrush(qc(T.DIM if self.color == T.LIME else "#2a2a2a"))
        p.drawRoundedRect(QRectF(x0, y, w, h), h / 2, h / 2)
        if v > 0:
            fill = QRectF(x0, y, max(h, w * v), h)
            if self.color == T.LIME:
                glow(p, fill, h / 2, T.LIME, 0.5, 3, 1.3)
            p.setBrush(qc(self.color))
            p.drawRoundedRect(fill, h / 2, h / 2)
        if self.knob and self.isEnabled():
            c = QPointF(x0 + w * v, self.height() / 2)
            glow(p, QRectF(c.x() - 7, c.y() - 7, 14, 14), 7, self.color, 0.8, 3, 1.5)
            p.setBrush(qc(self.color))
            p.drawEllipse(c, 7, 7)


class Led(QWidget):
    """The LED meter: small rounded blocks, lit lime; the last lit block glows."""

    def __init__(self, blocks=16, parent=None):
        super().__init__(parent)
        self.blocks, self.value = blocks, 0.0
        self.setFixedSize(blocks * 10 - 3, 16)

    def set_value(self, v):
        v = max(0.0, min(1.0, v or 0.0))
        if abs(v - self.value) > 1e-3:
            self.value = v
            self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        lit = round(self.value * self.blocks)
        p.setPen(Qt.NoPen)
        for i in range(self.blocks):
            r = QRectF(i * 10, 1, 7, 14)
            if i == lit - 1:
                glow(p, r, 2, T.LIME, 0.9, 3, 1.4)
            p.setBrush(qc(T.LIME if i < lit else T.DIM))
            p.drawRoundedRect(r, 2, 2)


class Toggle(QAbstractButton):
    def __init__(self, on=False, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(on)
        self.setFixedSize(52, 28)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.NoFocus)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(0.5, 0.5, 51, 27)
        if self.isChecked():
            p.setPen(Qt.NoPen)
            p.setBrush(qc(T.LIME))
            p.drawRoundedRect(r, 14, 14)
            p.setBrush(qc("#000000"))
            p.drawEllipse(QRectF(27, 4, 20, 20))
        else:
            p.setPen(QPen(qc(T.LINE2), 1))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(r, 14, 14)
            p.setPen(Qt.NoPen)
            p.setBrush(qc(T.GREY))
            p.drawEllipse(QRectF(4, 4, 20, 20))


class Picker(QWidget):
    """◀ value ▶ in mono; the arrows step through the choices."""
    changed = Signal(int)

    def __init__(self, choices, index=0, parent=None):
        super().__init__(parent)
        self.choices, self.index = list(choices), index
        self.setFixedHeight(36)
        self.setCursor(Qt.PointingHandCursor)
        fm = QFontMetrics(T.font("mono", 14))
        self.setFixedWidth(max(fm.horizontalAdvance(c) for c in self.choices) + 64)

    def set_index(self, i):
        self.index = max(0, min(len(self.choices) - 1, i))
        self.update()

    def mousePressEvent(self, e):
        step = -1 if e.position().x() < self.width() / 2 else 1
        i = max(0, min(len(self.choices) - 1, self.index + step))
        if i != self.index:
            self.index = i
            self.update()
            self.changed.emit(i)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setFont(T.font("mono", 14))
        p.setPen(qc(T.GREY))
        p.drawText(QRectF(0, 0, 22, self.height()), Qt.AlignCenter, "◀")
        p.drawText(QRectF(self.width() - 22, 0, 22, self.height()), Qt.AlignCenter, "▶")
        p.setPen(qc(T.MINT))
        p.drawText(QRectF(22, 0, self.width() - 44, self.height()), Qt.AlignCenter, self.choices[self.index])


# ---------------------------------------------------------------- pictures
NET = None


def net():
    global NET
    if NET is None:
        NET = QNetworkAccessManager()
    return NET


class Art(QWidget):
    """Artwork (from a URL), else the lime tile mark (pixel name), else lime-dim stripes with a label."""

    def __init__(self, w, h, radius=12, parent=None):
        super().__init__(parent)
        self.setFixedSize(w, h)
        self.radius = radius
        self.pm, self.url, self.mark, self.tag = None, "", "", ""
        self._reply = None

    def show_mark(self, text, tag=""):
        self.pm, self.url, self.mark, self.tag = None, "", text, tag
        self.update()

    def show_stripes(self, tag=""):
        self.pm, self.url, self.mark, self.tag = None, "", "", tag
        self.update()

    def show_url(self, url, tag="", fallback_mark=""):
        self.tag, self.mark = tag, fallback_mark
        if url == self.url:
            self.update()
            return
        self.url, self.pm = url, None
        self.update()
        if not url:
            return
        reply = net().get(QNetworkRequest(QUrl(url)))
        self._reply = reply

        def done(r=reply, u=url):
            if u == self.url and r.error() == r.NetworkError.NoError:
                pm = QPixmap()
                if pm.loadFromData(r.readAll()):
                    self.pm = pm
                    self.update()
            r.deleteLater()
        reply.finished.connect(done)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        r = QRectF(self.rect())
        path = QPainterPath()
        path.addRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), self.radius, self.radius)
        p.setClipPath(path)
        if self.pm is not None:
            s = self.pm.size().scaled(QSize(int(r.width()), int(r.height())), Qt.KeepAspectRatioByExpanding)
            p.drawPixmap(QRectF((r.width() - s.width()) / 2, (r.height() - s.height()) / 2, s.width(), s.height()),
                         self.pm, QRectF(self.pm.rect()))
        elif self.mark:
            p.fillRect(r, qc(T.LIME))
            p.setPen(qc("#000000"))
            size = max(10, int(min(r.width(), r.height()) / 5.2))
            p.setFont(T.font("pixel", size, spacing=1))
            p.drawText(r.adjusted(6, 6, -6, -6), Qt.AlignCenter | Qt.TextWordWrap, self.mark.upper())
        else:
            p.fillRect(r, qc("#0b1607"))
            p.setPen(QPen(qc(T.DIM), 8))
            step = 16
            for x in range(-int(r.height()), int(r.width()) + 16, step):
                p.drawLine(QPointF(x, r.height()), QPointF(x + r.height(), 0))
        p.setClipping(False)
        p.setPen(QPen(qc(T.LINE1), 1))
        p.setBrush(Qt.NoBrush)
        if not self.mark or self.pm is not None:
            p.drawPath(path)
        if self.tag:
            p.setFont(T.font("mono", 10, spacing=1))
            fm = QFontMetrics(p.font())
            tw = fm.horizontalAdvance(self.tag.upper()) + 12
            tr = QRectF(0, r.height() - 18, tw, 18)
            p.setClipPath(path)
            p.fillRect(tr, qc("#000000", 200))
            p.setPen(qc(T.GREY))
            p.drawText(tr, Qt.AlignCenter, self.tag.upper())


class Pill(QAbstractButton):
    """Category pills: grey pixel text, the current one in a lime-tint pill."""

    def __init__(self, text, parent=None):
        super().__init__(parent)
        self.setText(text.upper())
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.NoFocus)
        fm = QFontMetrics(T.font("pixel", 13, spacing=1.5))
        self.setFixedSize(fm.horizontalAdvance(self.text()) + 30, 34)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        if self.isChecked():
            glow(p, r, r.height() / 2, T.LIME, 0.3, 3, 1.5)
            p.setBrush(T.TINT)
            p.setPen(QPen(T.TINT_LINE, 1))
            p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        p.setPen(qc(T.MINT if self.isChecked() else T.GREY))
        p.setFont(T.font("pixel", 13, spacing=1.5))
        p.drawText(r, Qt.AlignCenter, self.text())


class Tile(QAbstractButton):
    """An app or site: glass square with the lime pixel mark; lit when it's what's on the TV."""

    def __init__(self, name, kind="", parent=None):
        super().__init__(parent)
        self.name, self.kind = name, kind
        self.lit = False
        self.hover = False
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.NoFocus)
        self.setFixedSize(148, 148)
        self.setToolTip(name)

    def set_lit(self, on):
        if on != self.lit:
            self.lit = on
            self.update()

    def enterEvent(self, e):
        self.hover = True
        self.update()

    def leaveEvent(self, e):
        self.hover = False
        self.update()

    @staticmethod
    def mark_text(name):
        words = name.upper().replace("+", "+ ").split()
        lines, cur = [], ""
        for w in words:
            if len(cur) + len(w) + (1 if cur else 0) <= 10:
                cur = f"{cur} {w}".strip()
            else:
                if cur:
                    lines.append(cur)
                cur = w[:10]
        if cur:
            lines.append(cur)
        return "\n".join(lines[:2]).replace("+ ", "+")

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(10, 10, -10, -10)
        if self.lit:
            glow(p, r, 22, T.LIME, 1.0, 5, 1.6)
            p.setBrush(qc("#7dff2a" if self.isDown() else T.LIME))
            p.setPen(QPen(T.FRAME, 2))
            p.drawRoundedRect(r, 22, 22)
            fg = "#000000"
        else:
            p.setBrush(glass_brush(r))
            p.setPen(QPen(qc(T.LIME if self.isDown() else ("#4c9a22" if self.hover else T.LINE2)), 1))
            p.drawRoundedRect(r, 18, 18)
            p.setPen(QPen(qc(T.MINT, 20), 1))
            p.drawLine(QPointF(r.left() + 18, r.top() + 1.5), QPointF(r.right() - 18, r.top() + 1.5))
            fg = T.LIME
        p.setPen(qc(fg))
        p.setFont(T.font("pixel", 15, spacing=1))
        p.drawText(r.adjusted(8, 8, -8, -8), Qt.AlignCenter, self.mark_text(self.name))


class Toast(QWidget):
    """A notice: surface at 95 %, lime border at 50 %, a small lime square, a bold line and a grey line."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.title, self.sub, self.mark = "", "", "NEO"
        self.setFixedSize(340, 72)
        self.hide()
        self.timer = QTimer(self, singleShot=True, timeout=self.hide)

    def show_notice(self, title, sub="", mark="NEO"):
        self.title, self.sub, self.mark = title, sub, mark
        par = self.parentWidget()
        self.move(par.width() - self.width() - 24, par.height() - self.height() - 70)
        self.raise_()
        self.show()
        self.update()
        self.timer.start(5000)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(6, 6, -6, -6)
        glow(p, r, 14, T.LIME, 0.35, 3, 1.5)
        p.setBrush(qc(T.SURFACE, 242))
        p.setPen(QPen(qc(T.LIME, 128), 1))
        p.drawRoundedRect(r, 14, 14)
        m = QRectF(r.left() + 12, r.center().y() - 17, 34, 34)
        p.setPen(Qt.NoPen)
        p.setBrush(qc(T.LIME))
        p.drawRoundedRect(m, 8, 8)
        p.setPen(qc("#000000"))
        p.setFont(T.font("pixel", 10, spacing=0.5))
        p.drawText(m, Qt.AlignCenter, self.mark)
        x = m.right() + 12
        p.setPen(qc(T.MINT))
        p.setFont(T.font("ui", 14, 600))
        fm = QFontMetrics(p.font())
        p.drawText(QRectF(x, r.top() + (10 if self.sub else 0), r.right() - x - 10, 22 if self.sub else r.height()),
                   Qt.AlignVCenter, fm.elidedText(self.title, Qt.ElideRight, int(r.right() - x - 10)))
        if self.sub:
            p.setPen(qc(T.GREY))
            p.setFont(T.font("ui", 12))
            fm = QFontMetrics(p.font())
            p.drawText(QRectF(x, r.top() + 31, r.right() - x - 10, 20), Qt.AlignVCenter,
                       fm.elidedText(self.sub, Qt.ElideRight, int(r.right() - x - 10)))


def clock(s):
    if s is None:
        return "--:--"
    s = max(0, int(round(s)))
    h, m, sec = s // 3600, s % 3600 // 60, s % 60
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"
