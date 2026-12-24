"""Small vector tiles for Settings. Paths use a 24 × 24 coordinate system."""
from PyQt6.QtCore import Qt, QRectF
from PyQt6.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPixmap
from PyQt6.QtSvg import QSvgRenderer

SYMBOLS = {
    "桌面组件": ("#48b8ff", "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z"),
    "月历与外观": ("#ff6961", "M3 5h18v16H3z M3 10h18 M7 3v4 M17 3v4 M8 14h2 M14 14h2 M8 17h2"),
    "数据同步": ("#50baff", "M3 10a9 9 0 0 1 16-3l2 3m0-6v6h-6 M21 14a9 9 0 0 1-16 3l-2-3m0 6v-6h6"),
    "节假日信息": ("#ffb341", "M12 2l3 6.5 7 1-5 5 1.2 7-6.2-3.4-6.2 3.4 1.2-7-5-5 7-1Z"),
    "显示屏设置": ("#aa92ff", "M2 4h20v13H2z M12 17v4m-5 0h10"),
    "日程类别": ("#ff769e", "M3 3h9l10 10-9 9L3 12z M8 7a1 1 0 1 0 .01 0"),
    "统计分析": ("#42d994", "M4 20v-7h3v7z M11 20V4h3v16z M18 20V9h3v11z"),
    "关于": ("#c0c2ca", "M12 2a10 10 0 1 0 .01 0 M10 10h2v7m-2 0h4 M12 6v.5"),
    "progress": ("#54daa0", "M2 8h20v8H2z M5 12h9"),
    "countdown": ("#ff9c48", "M5 3h14M5 21h14M6 3c0 7 3 6 6 9-3 3-6 2-6 9M18 3c0 7-3 6-6 9 3 3 6 2 6 9"),
    "clock": ("#e2e2e7", "M12 2a10 10 0 1 0 .01 0 M12 6v6l4 3"),
    "weather": ("#64caff", "M6 19a4 4 0 1 1 0-8 6 6 0 0 1 12 0 4 4 0 0 1 0 8z"),
    "floating_todo": ("#5dafff", "M3 6l2 2 3-4M3 15l2 2 3-4 M11 7h10M11 16h10"),
    "schedule": ("#c798ff", "M3 4h18v16H3z M3 9h18M3 14h18 M9 9v11M15 9v11"),
}


def tile(name, size):
    color, path = SYMBOLS[name]
    pix = QPixmap(size * 2, size * 2)
    pix.setDevicePixelRatio(2)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    gradient = QLinearGradient(0, 0, 0, size)
    gradient.setColorAt(0, QColor("#353539"))
    gradient.setColorAt(1, QColor("#09090b"))
    painter.setBrush(gradient)
    painter.setPen(QColor("#424246"))
    painter.drawRoundedRect(QRectF(.5, .5, size-1, size-1), size*.26, size*.26)
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path stroke="{color}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" fill="none" d="{path}"/></svg>'
    QSvgRenderer(svg.encode()).render(painter, QRectF(size*.14, size*.14, size*.72, size*.72))
    painter.end()
    return pix


def navigation_icon(name):
    pix = tile(name, 23)
    icon = QIcon(pix)
    icon.addPixmap(pix, QIcon.Mode.Selected)
    return icon
