"""Select the full HH or mm field on a single click."""
from PyQt6.QtCore import QEvent, Qt
from PyQt6.QtWidgets import QTimeEdit


class SectionTimeEdit(QTimeEdit):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.lineEdit().installEventFilter(self)

    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)
        if event.button() == Qt.MouseButton.LeftButton and self.lineEdit().geometry().contains(event.pos()):
            self.setSelectedSection(self.currentSection())

    def eventFilter(self, field, event):
        handled = super().eventFilter(field, event)
        if (event.type() == QEvent.Type.MouseButtonRelease
                and event.button() == Qt.MouseButton.LeftButton and field is self.lineEdit()):
            self.setSelectedSection(self.currentSection())
            return True
        return handled
