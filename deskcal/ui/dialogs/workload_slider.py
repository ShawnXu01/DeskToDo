"""Discrete workload control with clickable labels and QSlider keyboard navigation."""
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import QSlider

from deskcal.core.workload import LEVELS

TINTS = ("#70b7ff", "#57d5b0", "#81d79a", "#ffc65c", "#ffa15b", "#ff736d")


class WorkloadSlider(QSlider):
    def __init__(self, level):
        super().__init__(Qt.Orientation.Horizontal)
        self.setRange(0, len(LEVELS))
        self.setPageStep(1)
        self.setFixedHeight(41)
        self.setAccessibleName("工作量，0 自动，1 很轻至 5 很重")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setValue(level or 0)

    @property
    def level(self):
        return self.value() or None

    def _step(self):
        return max(1, self.width() - 36) / self.maximum()

    def _move_to(self, event):
        self.setValue(round((event.position().x() - 18) / self._step()))
        event.accept()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.setSliderDown(True)
            self._move_to(event)
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.isSliderDown():
            self._move_to(event)

    def mouseReleaseEvent(self, event):
        if self.isSliderDown() and event.button() == Qt.MouseButton.LeftButton:
            self._move_to(event)
            self.setSliderDown(False)
        else:
            super().mouseReleaseEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        selected = self.value()
        tint = QColor(TINTS[selected])
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#515156"))
        p.drawRoundedRect(QRectF(18, 9, self.width()-36, 4), 2, 2)
        p.setBrush(tint)
        p.drawRoundedRect(QRectF(18, 9, self._step()*selected, 4), 2, 2)
        font = self.font()
        font.setPixelSize(12)
        for i in range(self.maximum()+1):
            x = 18 + self._step()*i
            active = i == selected
            if active and self.hasFocus():
                p.setPen(QPen(tint, 1))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawEllipse(QPointF(x, 11), 10, 10)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#ffffff" if active else TINTS[selected] if i < selected else "#89898f"))
            radius = 7.5 if active else 3
            p.drawEllipse(QPointF(x, 11), radius, radius)
            font.setBold(active)
            p.setFont(font)
            p.setPen(tint if active else QColor("#bdbdc4"))
            p.drawText(QRectF(x-18, 22, 36, 18), Qt.AlignmentFlag.AlignCenter,
                       LEVELS[i].label if i else "自动")
        p.end()
