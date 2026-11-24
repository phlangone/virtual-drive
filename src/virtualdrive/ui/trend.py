"""Bounded, lightweight QPainter trend monitor; no web view or plotting stack."""
from collections import deque

from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import QColor, QPainter, QPen, QPainterPath
from PySide6.QtWidgets import QWidget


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
        low = min(0, min(freqs, default=0))
        high = max(1, max(freqs, default=0))
        if high-low < 10:
            high = low+10
        amps = max(1, max((v[3] for v in points), default=0))*1.1
        for i in range(5):
            y = r.bottom()-i*r.height()/4
            p.setPen(QPen(self.palette().mid().color(), 0.6))
            p.drawLine(QPointF(r.left(), y), QPointF(r.right(), y))
            p.setPen(fg)
            if self.visible[0] or self.visible[1]:
                p.drawText(QRectF(0, y-9, 38, 18), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                           f"{low+(high-low)*i/4:.0f}")
            if self.visible[2]:
                p.drawText(QRectF(r.right()+4, y-9, 36, 18), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                           f"{amps*i/4:.1f}")
        for i in range(7):
            x = r.left()+i*r.width()/6
            p.setPen(QPen(self.palette().mid().color(), 0.6))
            p.drawLine(QPointF(x, r.top()), QPointF(x, r.bottom()))
            p.setPen(fg)
            p.drawText(QRectF(x-19, r.bottom()+4, 38, 16), Qt.AlignmentFlag.AlignCenter,
                       f"{-self.window+self.window*i/6:.0f}")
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
