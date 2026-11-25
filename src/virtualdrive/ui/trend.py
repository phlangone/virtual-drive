"""Gráfico de tendência leve e limitado com QPainter; sem web view ou pilha gráfica adicional."""
from collections import deque
from math import ceil, floor, log10

from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import QColor, QPainter, QPen, QPainterPath
from PySide6.QtWidgets import QWidget


def frequency_axis(values):
    """Divisões arredondadas com margem; zero permanece a base para sinais positivos."""
    lo, hi = min(0, min(values, default=0)), max(0, max(values, default=0))
    pad = max(1, (hi-lo)*0.15)
    lower = lo-pad if lo < 0 else 0
    upper = hi+pad if hi > 0 else (pad if lo < 0 else 10)
    span = max(10, upper-lower)
    target = span/5
    magnitude = 10**floor(log10(target))
    step = next(n*magnitude for n in (1, 2, 2.5, 5, 10) if n*magnitude >= target)
    start, stop = floor(lower/step), ceil(upper/step)
    if stop-start < 2:
        stop = start+2
    ticks = tuple(i*step for i in range(start, stop+1))
    return ticks[0], ticks[-1], ticks


class Trend(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(145)
        self.points = deque(maxlen=1200)
        self.window = 30
        self.visible = [True, True, False]

    def add(self, snapshot):
        if self.points and snapshot.time < self.points[-1][0]:
            self.points.clear()
        if not self.points or snapshot.time > self.points[-1][0] + 0.075:
            self.points.append((snapshot.time, snapshot.reference,
                                snapshot.frequency, snapshot.motor.current))
            self.update()

    def set_series(self, index, visible):
        self.visible[index] = visible
        self.update()

    def set_window(self, seconds):
        self.window = seconds
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(43, 13, max(1, self.width()-84), max(1, self.height()-38))
        fg = self.palette().text().color()
        p.fillRect(self.rect(), self.palette().base())
        end = self.points[-1][0] if self.points else 0.0
        start = end-self.window
        points = [v for v in self.points if v[0] >= start]
        freqs = [v[i] for v in points for i in (1, 2) if self.visible[i-1]]
        low, high, ticks = frequency_axis(freqs)
        amps = max(1, max((v[3] for v in points), default=0))*1.1
        for tick in ticks:
            ratio = (tick-low)/(high-low)
            y = r.bottom()-ratio*r.height()
            p.setPen(QPen(self.palette().mid().color(), 0.6))
            p.drawLine(QPointF(r.left(), y), QPointF(r.right(), y))
            p.setPen(fg)
            if self.visible[0] or self.visible[1]:
                p.drawText(QRectF(0, y-9, 38, 18), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                           f"{tick:.4g}")
            if self.visible[2]:
                p.drawText(QRectF(r.right()+4, y-9, 36, 18), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                           f"{amps*ratio:.1f}")
        divisions = 5 if self.window==5 else 6
        for i in range(divisions+1):
            x = r.left()+i*r.width()/divisions
            p.setPen(QPen(self.palette().mid().color(), 0.6))
            p.drawLine(QPointF(x, r.top()), QPointF(x, r.bottom()))
            p.setPen(fg)
            p.drawText(QRectF(x-19, r.bottom()+4, 38, 16), Qt.AlignmentFlag.AlignCenter,
                       f"{-self.window+self.window*i/divisions:.0f}")
        p.drawText(QPointF(5, 11), "Hz")
        if self.visible[2]:
            p.drawText(QPointF(r.right()+8, 11), "A")
        p.drawText(QPointF(r.right()-8, self.height()-1), "s")
        p.save()
        p.setClipRect(r)
        for i, color in enumerate(("#89939e", "#377e9a", "#c28432"), 1):
            if not self.visible[i-1] or not points:
                continue
            pen = QPen(QColor(color), 1.7)
            if i == 1:
                pen.setStyle(Qt.PenStyle.DashLine)
            p.setPen(pen)
            path = QPainterPath()
            for j, v in enumerate(points):
                x = r.left()+(v[0]-start)/self.window*r.width()
                ratio = v[i]/amps if i == 3 else (v[i]-low)/(high-low)
                y = r.bottom()-ratio*r.height()
                if j == 0:
                    path.moveTo(x, y)
                else:
                    path.lineTo(x, y)
            p.drawPath(path)
        p.restore()
        p.end()
