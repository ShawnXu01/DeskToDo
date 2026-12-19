"""Local calendar analytics, with selectable daily workload bars."""
from datetime import date, timedelta
from calendar import monthrange
from collections import Counter
from math import ceil

from PyQt6.QtCore import Qt, QRectF, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPen, QFont
from PyQt6.QtWidgets import (
    QButtonGroup, QComboBox, QDialog, QListWidget, QDoubleSpinBox, QFrame, QHBoxLayout, QLabel, QPushButton,
    QProgressBar, QToolTip, QVBoxLayout, QWidget,
)
from deskcal.core.schedule_storage import ScheduleStore
from deskcal.core.workload import EXAM_TYPES, LEVELS, breakdown, estimate, plan
from deskcal.ui.dialogs.workload_slider import TINTS
from deskcal.ui.style_utils import ElidingLabel

WEEK = "一二三四五六日"
ONE = timedelta(days=1)
COLORS = {"red": "#ff6961", "orange": "#ffad48", "green": "#53d68c", "white": "#c4c7d0"}


def color(category):
    return COLORS.get(category.id, category.color)


def label(text, size=13, tint="#f3f3f5", bold=False):
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setStyleSheet(f"font-size:{size}px;color:{tint};font-weight:{600 if bold else 400}")
    return widget


def card(parent, stretch=0):
    frame = QFrame()
    frame.setObjectName("settingsCard")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(14, 12, 14, 12)
    layout.setSpacing(7)
    parent.addWidget(frame, stretch)
    return layout


def clear(layout):
    while layout.count():
        item = layout.takeAt(0)
        if item.widget():
            item.widget().hide()
            item.widget().deleteLater()
        elif item.layout():
            clear(item.layout())


class Bars(QWidget):
    selected = pyqtSignal(int)

    def __init__(self):
        super().__init__()
        self.days = []
        self.index = 0
        self.setFixedHeight(182)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName("按日负载，左右方向键切换日期")

    def paintEvent(self, event):
        if not self.days:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        font = QFont(self.font())
        font.setPixelSize(11)
        painter.setFont(font)
        cap = self.capacity
        scale = max(1.25, ceil(max(day.effort for day in self.days) / cap * 2) / 2)
        base = self.height() - 25
        height = (base - 12) / scale
        step = (self.width() - 46) / len(self.days)
        for tick in (0, .5, 1, scale):
            if tick == scale and scale < 1.5:
                continue
            y = base - tick * height
            painter.setPen(QColor("#aaaab1"))
            painter.drawText(QRectF(0, y - 9, 41, 18), Qt.AlignmentFlag.AlignVCenter, f"{tick:.0%}")
            painter.setPen(QPen(QColor("#8d9098" if tick == 1 else "#404044"), 1, Qt.PenStyle.DashLine))
            painter.drawLine(46, int(y), self.width(), int(y))
        for i, day in enumerate(self.days):
            center = 46 + (i + .5) * step
            width = min(46, step * .68)
            selected = i == self.index
            painter.setPen(Qt.PenStyle.NoPen)
            if selected:
                painter.setBrush(QColor(80, 158, 255, 35))
                painter.drawRoundedRect(QRectF(center-step/2, 1, step, base+2), 5, 5)
            y = base
            for category, effort in sorted(day.by_category().items(), key=lambda pair: pair[0].id):
                h = height * effort / cap
                y -= h
                painter.setBrush(QColor(color(category)))
                r = min(4, h/3)
                painter.drawRoundedRect(QRectF(center-width/2, y, width, max(.5, h-1)), r, r)
            if step > 45 or selected or (i % 4 == 0 and abs(i-self.index) > 1):
                text = f"{day.day.day}日" if step <= 45 else f"{day.day.day} 周{WEEK[day.day.weekday()]}"
                painter.setPen(QColor("#74baff" if selected else "#babac2"))
                painter.drawText(QRectF(center-25, base+4, 50, 20), Qt.AlignmentFlag.AlignCenter, text)
        painter.end()

    def hit(self, event):
        x = event.position().x() - 46
        if self.days and 0 <= x < self.width() - 46:
            return int(x * len(self.days) / (self.width() - 46))

    def mouseMoveEvent(self, event):
        i = self.hit(event)
        if i is not None:
            day = self.days[i]
            QToolTip.showText(event.globalPosition().toPoint(),
                              f"{day.day:%m/%d}   {day.effort/self.capacity:.0%}   {day.hours:.1f} 小时", self)

    def mousePressEvent(self, event):
        i = self.hit(event)
        if i is not None and event.button() == Qt.MouseButton.LeftButton:
            self.selected.emit(i)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Left, Qt.Key.Key_Right):
            self.selected.emit(self.index + (1 if event.key() == Qt.Key.Key_Right else -1))
        else:
            super().keyPressEvent(event)


class History(QWidget):
    """52 columns ending with the week of the selected period's last day."""
    picked = pyqtSignal(object)

    def __init__(self):
        super().__init__()
        self.days = []
        self.setFixedHeight(121)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName("52 周负载热力图，点击查看对应周")

    def cell_width(self):
        return (self.width()-28)/52

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setFont(QFont(self.font().family(), 10))
        width = self.cell_width()
        for i, d in enumerate(self.days):
            x, y = 26 + i//7*width, 20 + i%7*14
            painter.setPen(QColor("#babac2"))
            if i%7 == 0 and d.day.day <= 7 and i < 350:
                painter.drawText(int(x), 13, f"{d.day.month}月")
            if i in (0, 2, 4, 6):
                painter.drawText(0, y+10, WEEK[i])
            ratio = d.effort / self.capacity
            fill = "#414145" if not ratio else (
                "#ff796c" if ratio > 1 else ("#204e79", "#2676b9", "#399cff", "#85caff")[ceil(ratio*4)-1])
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(fill))
            painter.drawRoundedRect(QRectF(x, y, width-2, 12), 2, 2)
        painter.end()

    def hit(self, event):
        x, y = event.position().x()-26, event.position().y()-20
        if self.days and 0 <= x < self.cell_width()*52 and 0 <= y < 98:
            return self.days[int(x/self.cell_width())*7 + int(y//14)]

    def mouseMoveEvent(self, event):
        d = self.hit(event)
        if d:
            QToolTip.showText(event.globalPosition().toPoint(),
                              f"{d.day}   {d.effort/self.capacity:.0%}   {d.count} 次日程", self)

    def mousePressEvent(self, event):
        d = self.hit(event)
        if d and event.button() == Qt.MouseButton.LeftButton:
            self.picked.emit(d.day)


PALETTE = ("#72b5ff", "#ad96f8", "#ffb36b", "#5ad5b2", "#eb88af")


class CountRing(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(142, 142)
        self.parts = []
        self.unit = "场"

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(10, 10, 122, 122)
        p.setPen(QPen(QColor("#414147"), 15))
        p.drawEllipse(rect)
        total = sum(n for n, _ in self.parts)
        angle = 90 * 16
        for count, tint in self.parts:
            if not count:
                continue
            span = round(5760 * count / total)
            gap = min(48, span // 4) if count < total else 0
            p.setPen(QPen(QColor(tint), 15, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
            p.drawArc(rect, angle - gap // 2, gap - span)
            angle -= span
        font = p.font()
        for text, size, y, tint in ((str(total), 29, 42, "#fafafa"),
                                    (f"累计{self.unit}数", 12, 76, "#bdbdc6")):
            font.setPixelSize(size)
            font.setBold(size > 12)
            p.setFont(font)
            p.setPen(QColor(tint))
            p.drawText(QRectF(11, y, 120, 36 if size > 12 else 22), Qt.AlignmentFlag.AlignCenter, text)


class CountCard(QFrame):
    def __init__(self, store):
        super().__init__()
        self.setObjectName("settingsCard")
        self.schedule = ScheduleStore(store.file_path.with_name("schedule.json"))
        self.revision = None
        self.days = []
        self.today = date.today()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 12, 15, 12)
        head = QHBoxLayout()
        layout.addLayout(head)
        head.addWidget(label("累计统计", 15, bold=True))
        head.addStretch()
        self.modes = QButtonGroup(self)
        for index, text in enumerate(("Exams", "全部日程")):
            button = QPushButton(text)
            button.setObjectName("period")
            button.setCheckable(True)
            button.setChecked(index == 0)
            self.modes.addButton(button, index)
            head.addWidget(button)
        self.modes.idClicked.connect(self.render_counts)
        self.scope = QComboBox()
        self.manual_scope = None
        self.scope.currentIndexChanged.connect(self.remember_scope)
        self.scope.setFixedWidth(145)
        self.scope.setAccessibleName("累计统计范围")
        head.addWidget(self.scope)
        self.caption = label("", 12, "#bcbcc2")
        layout.addWidget(self.caption)
        body = QHBoxLayout()
        layout.addLayout(body)
        body.addStretch(1)
        self.ring = CountRing()
        body.addWidget(self.ring)
        body.addSpacing(26)
        self.legend = QVBoxLayout()
        self.legend.setSpacing(1)
        body.addLayout(self.legend, 8)
        body.addStretch(1)
        self.note = label("", 12, "#c6c6ce")
        self.note.setWordWrap(True)
        layout.addWidget(self.note)

    def remember_scope(self):
        self.manual_scope = self.scope.currentData()

    def sync_terms(self, today):
        try:
            revision = self.schedule.file_path.stat().st_mtime_ns
        except OSError:
            revision = 0
        key = (revision, today)
        if key == self.revision:
            return
        self.revision = key
        try:
            self.schedule.load()
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            self.schedule.terms.clear()
        self.scope.blockSignals(True)
        self.scope.clear()
        for term in sorted(self.schedule.terms.values(), key=lambda t: t.start_date, reverse=True):
            self.scope.addItem(term.name, term.id)
        self.scope.addItem(f"{today.year} 全年", "year")
        self.scope.addItem("跟随下方时段", "period")
        default = self.schedule.choose_default_term(today)
        idx = self.scope.findData(self.manual_scope) if self.manual_scope else -1
        if idx < 0:
            self.manual_scope = None
        self.scope.setCurrentIndex(idx if idx >= 0 else self.scope.findData(default.id if default else "year"))
        self.scope.blockSignals(False)

    def refresh(self, store, days, today):
        self.today = today
        key = self.scope.currentData()
        term = self.schedule.terms.get(key)
        if term:
            start, end = term.start_date, term.end_date
        elif key == "year":
            start, end = date(today.year, 1, 1), date(today.year, 12, 31)
        else:
            self.days = days
            self.render_counts()
            return
        self.days = estimate(store, start, end)
        self.render_counts()

    def render_counts(self):
        if not self.days:
            return
        exams = self.modes.checkedId() == 0
        data = breakdown(self.days, self.today, exams)
        start, end = self.days[0].day, self.days[-1].day
        until = f"累计至 {min(self.today, end):%m/%d}" if start <= self.today else "尚未开始"
        method = "按标题识别，含 Quiz" if exams else "按日历类别分组"
        self.caption.setText(f"{start:%Y/%m/%d} – {end:%Y/%m/%d}   ·   {until}   ·   {method}")
        groups = [[name] for name in EXAM_TYPES] if exams else [[k] for k in data.records]
        groups.sort(key=lambda g: -data.counts[g[0]])
        if len(groups) > 5:
            groups = groups[:4] + [[g[0] for g in groups[4:]]]
        clear(self.legend)
        self.ring.parts = []
        unit = "场" if exams else "次"
        self.ring.unit = unit
        self.legend.addStretch()
        if not groups:
            self.legend.addWidget(label("暂无累计日程", 13, "#bcbcc2"))
        for i, group in enumerate(groups):
            name = group[0] if len(group) == 1 else "其余类别"
            tint = PALETTE[EXAM_TYPES.index(name) if exams else i]
            records = sorted(r for k in group for r in data.records.get(k, []))
            count = sum(data.counts[k] for k in group)
            self.ring.parts.append((count, tint))
            button = QPushButton()
            button.setObjectName("countRow")
            button.setAccessibleName(f"{name}，累计 {count} {unit}，查看全部 {len(records)} {unit}")
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setFixedHeight(27)
            button.setStyleSheet("""
                QPushButton#countRow { background:transparent; border:1px solid transparent;
                    border-radius:6px; padding:0; min-height:0; }
                QPushButton#countRow:hover { background:#39393e; }
                QPushButton#countRow:focus { border-color:#538bc9; }
                QPushButton#countRow:pressed { background:#28466a; }
            """)
            row = QHBoxLayout(button)
            row.setContentsMargins(6, 0, 6, 0)
            title = label(name, 13, "#dedee5")
            title.setMinimumWidth(0)
            for field in (label("●", 12, tint), title, label(f"{count} {unit}", 13, bold=True),
                          label("›", 17, "#a3a3ad")):
                field.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
                row.addWidget(field, int(field is title))
            button.clicked.connect(lambda _, n=name, r=records, c=count: self.show_records(n, r, c, unit))
            self.legend.addWidget(button)
        self.legend.addStretch()
        self.ring.update()
        total = sum(data.counts.values())
        remaining = len(data.upcoming)
        note = f"共安排 {total + remaining} {unit}    ·    明起还有 {remaining} {unit}"
        if remaining:
            day, title = data.upcoming[0]
            note += f"    ·    {day:%m/%d}  {title[:30]}"
        elif total:
            note += "    ·    点击分类查看全部日程"
        elif exams:
            note = "未识别到考试。标题可使用 Quiz、Mid1、Final 或「期末考试」。"
        self.note.setText(note)
        self.ring.setAccessibleName(f"累计 {total} {unit}")


    def show_records(self, name, records, count, unit):
        dialog = QDialog(self)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.setWindowTitle(name)
        dialog.resize(465, 510)
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(20, 18, 20, 16)
        layout.setSpacing(10)
        layout.addWidget(label(f"{name}  ·  {len(records)} {unit}", 19, bold=True))
        start, end = self.days[0].day, self.days[-1].day
        layout.addWidget(label(f"{start:%Y/%m/%d} – {end:%Y/%m/%d}    ·    累计 {count} {unit}"
                               f"    ·    明起 {len(records)-count} {unit}", 12, "#bcbcc2"))
        if records:
            listing = QListWidget()
            listing.setAccessibleName(name)
            listing.setUniformItemSizes(True)
            listing.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
            listing.setTextElideMode(Qt.TextElideMode.ElideNone)
            for day, title in records:
                status = "未来" if day > self.today else "今天" if day == self.today else ""
                listing.addItem(f"{day:%Y/%m/%d}   周{WEEK[day.weekday()]}     {title}   {status}")
                if day >= self.today:
                    listing.item(listing.count()-1).setForeground(QColor("#72b5ff"))
            layout.addWidget(listing, 1)
        else:
            layout.addWidget(label("所选时段内暂无记录", 13, "#bcbcc2"), 1)
        close = QPushButton("完成")
        close.clicked.connect(dialog.accept)
        layout.addWidget(close, 0, Qt.AlignmentFlag.AlignRight)
        dialog.open()


class StatisticsTab(QWidget):
    scrollToPeriod = pyqtSignal(int)

    def __init__(self, store):
        super().__init__()
        self.store = store
        self.mode = 1
        self.offset = 0
        self.snapshot = None
        self.days = []
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        self.counts = CountCard(store)
        layout.addWidget(self.counts)
        self.counts.scope.currentIndexChanged.connect(self.refresh)
        controls = QHBoxLayout()
        layout.addLayout(controls)
        self.period = QLabel()
        self.period.setObjectName("settingsSectionTitle")
        controls.addWidget(self.period, 1)
        self.group = QButtonGroup(self)
        for i, name in enumerate(("周", "月", "未来 14 天")):
            button = QPushButton(name)
            button.setCheckable(True)
            button.setChecked(i == self.mode)
            button.setObjectName("period")
            self.group.addButton(button, i)
            controls.addWidget(button)
        self.group.idClicked.connect(self.switch)
        for text, hint, step in (("‹", "上一时段", -1), ("今天", "返回当前时段", 0), ("›", "下一时段", 1)):
            button = QPushButton(text)
            button.setToolTip(hint)
            button.setAccessibleName(hint)
            button.setObjectName("period")
            button.clicked.connect(lambda _, delta=step: self.advance(delta))
            controls.addWidget(button)
        metrics = QHBoxLayout()
        metrics.setSpacing(9)
        layout.addLayout(metrics)
        self.metrics = []
        for name, tint in zip(("日程次数", "日均负载", "单日峰值", "预计投入"), ("#67b4ff", "#53dca3", "#ff9a75", "#c6a6ff")):
            block = card(metrics, 1)
            block.addWidget(label(name, 12, "#bcbcc2"))
            value = label("—", 23, tint, True)
            block.addWidget(value)
            note = label("", 11, "#b5b5bc")
            block.addWidget(note)
            self.metrics.append((value, note))
        chart = card(layout)
        heading = QHBoxLayout()
        chart.addLayout(heading)
        heading.addWidget(label("每日负载", 15, bold=True))
        heading.addStretch()
        heading.addWidget(label("每日容量", 12, "#bcbcc2"))
        self.capacity = QDoubleSpinBox()
        self.capacity.setAccessibleName("每日标准容量（小时）")
        self.capacity.setRange(1, 24)
        self.capacity.setDecimals(1)
        self.capacity.setSingleStep(.5)
        self.capacity.setValue(8)
        self.capacity.setSuffix(" h")
        self.capacity.valueChanged.connect(self.recalculate)
        heading.addWidget(self.capacity)
        self.chart = Bars()
        self.chart.selected.connect(self.select)
        chart.addWidget(self.chart)
        self.insight = label("", 12, "#c5c5cc")
        self.insight.setWordWrap(True)
        chart.addWidget(self.insight)
        bottom = QHBoxLayout()
        bottom.setAlignment(Qt.AlignmentFlag.AlignTop)
        layout.addLayout(bottom)
        left = card(bottom, 2)
        left.addWidget(label("负载构成", 14, bold=True))
        self.categories = QVBoxLayout()
        left.addLayout(self.categories)
        left.addStretch()
        right = card(bottom, 3)
        self.heading = label("", 14, bold=True)
        right.addWidget(self.heading)
        self.details = QVBoxLayout()
        right.addLayout(self.details)
        right.addStretch()
        workload = card(layout)
        workload.addWidget(label("工作量档位", 14, bold=True))
        levels = QHBoxLayout()
        self.level_counts = []
        for index, tint in enumerate(TINTS):
            field = label("", 12, tint, True)
            field.setAlignment(Qt.AlignmentFlag.AlignCenter)
            levels.addWidget(field, 1)
            self.level_counts.append(field)
        workload.addLayout(levels)
        self.backlog = label("", 12, "#bcbcc2")
        self.backlog.setWordWrap(True)
        workload.addWidget(self.backlog)
        annual = card(layout)
        annual.addWidget(label("52 周负载", 14, bold=True))
        self.history = History()
        self.history.picked.connect(self.pick_week)
        annual.addWidget(self.history)
        annual.addWidget(label("截至所选时段的最后一周 · 蓝色越浅，负载越高。红色表示超容量。", 12, "#bcbcc2"))
        footer = label("仅统计有日期的日程。准备时间按规则分摊，预计投入不代表实际用时。", 12, "#a5a5ac")
        footer.setWordWrap(True)
        layout.addWidget(footer)
        layout.addStretch()
        self.timer = QTimer(self, interval=3000)
        self.timer.timeout.connect(self.refresh)

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh()
        self.timer.start()

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)

    def switch(self, mode):
        self.mode, self.offset = mode, 0
        self.group.button(mode).setChecked(True)
        self.refresh()

    def advance(self, delta):
        self.offset = self.offset + delta if delta else 0
        self.refresh()

    def pick_week(self, day):
        today = date.today()
        self.offset = (day - (today - today.weekday()*ONE)).days // 7
        self.mode = 0
        self.group.button(0).setChecked(True)
        self.refresh()
        self.select(day.weekday())
        self.scrollToPeriod.emit(self.group.button(0).y())

    def bounds(self, today):
        if self.mode == 1:
            year, month = divmod(today.year * 12 + today.month - 1 + self.offset, 12)
            start = date(year, month+1, 1)
            return start, monthrange(year, month+1)[1]
        length = 7 if self.mode == 0 else 14
        start = today - today.weekday()*ONE if self.mode == 0 else today
        return start + length*self.offset*ONE, length

    def refresh(self):
        today = date.today()
        start, length = self.bounds(today)
        end = start + (length-1)*ONE
        pending = [t for t in self.store.iter_active_floating_tasks() if not t.completed]
        self.counts.sync_terms(today)
        snapshot = (today, self.mode, start, self.store.calendar.to_dict(),
                    self.counts.revision, self.counts.scope.currentData(),
                    tuple((t.id, t.updated_at) for t in pending),
                    tuple((t.id, t.updated_at) for t in self.store.iter_active_dated_tasks()))
        if snapshot == self.snapshot:
            return
        same_period = self.snapshot is not None and self.snapshot[:3] == snapshot[:3]
        self.snapshot = snapshot
        profiles = [plan(t.name, None, t.workload_level)[0] for t in pending]
        hours = sum(p.hours + p.prep_hours for p in profiles)
        effort = sum((p.hours + p.prep_hours)*p.intensity for p in profiles)
        self.backlog.setText(f"另有 {len(pending)} 项未完成的无日期待办，预计 {hours:.1f} h"
                             f"（{effort:.1f} 标准小时），未计入日历负载。")
        self.backlog.setVisible(bool(pending))
        self.group.button(2).setText("14 天" if self.mode == 2 and self.offset else "未来 14 天")
        self.period.setText(f"{start.year} 年 {start.month} 月" if self.mode == 1
                            else f"{start:%Y/%m/%d} – {end:%m/%d}")
        history_end = end + (6-end.weekday())*ONE
        history_start = history_end - 363*ONE
        self.history.days = estimate(self.store, history_start, history_end)
        idx = (start - history_start).days
        self.previous = self.history.days[idx-length:idx]
        self.days = self.history.days[idx:idx+length]
        self.counts.refresh(self.store, self.days, today)
        self.chart.days = self.days
        levels = Counter(e.level or 0 for d in self.days for e in d.entries if e.source != "准备")
        for index, field in enumerate(self.level_counts):
            name = LEVELS[index].label if index else "自动"
            field.setText(f"{name}  {levels[index]}")
        if not same_period:
            self.chart.index = max(range(length), key=lambda i: self.days[i].effort)
            if not self.days[self.chart.index].effort and start <= today <= end:
                self.chart.index = (today-start).days
        self.recalculate()

    def recalculate(self):
        if not self.days:
            return
        capacity = self.chart.capacity = self.capacity.value()
        self.history.capacity = capacity
        self.history.update()
        peak = max(self.days, key=lambda d: d.effort)
        total = sum(d.effort for d in self.days)
        hours = sum(d.hours for d in self.days)
        count = sum(d.count for d in self.days)
        prior = sum(d.count for d in self.previous)
        prep = sum(e.hours for d in self.days for e in d.entries if e.source == "准备")
        over = sum(d.effort > capacity for d in self.days)
        values = [
            (str(count), f"较前 {len(self.days)} 天 {count-prior:+d}"),
            (f"{total/len(self.days)/capacity:.0%}", f"{over} 天超容量"),
            (f"{peak.effort/capacity:.0%}", peak.day.strftime("%m/%d") if total else "暂无负载"),
            (f"{hours:.1f} h", f"含准备 {prep:.1f} h"),
        ]
        for (value, note), (number, caption) in zip(self.metrics, values):
            value.setText(number)
            note.setText(caption)
        clear(self.categories)
        totals = Counter()
        for day in self.days:
            totals.update(day.by_category())
        counts = Counter(e.category for d in self.days for e in d.entries if e.source != "准备")
        for category, amount in totals.most_common():
            row = QHBoxLayout()
            title = ElidingLabel(category.name)
            title.setTextFormat(Qt.TextFormat.PlainText)
            title.setToolTip(f"{category.name} · {amount:.2f} 标准小时")
            row.addWidget(title, 1)
            row.addWidget(label(f"{counts[category]} 次  ·  {amount/total:.0%}", 12, "#c1c1ca"))
            self.categories.addLayout(row)
            bar = QProgressBar()
            bar.setFixedHeight(6)
            bar.setTextVisible(False)
            bar.setValue(round(100*amount/total))
            bar.setStyleSheet("QProgressBar{background:#414145;border:0;border-radius:3px;}"
                              "QProgressBar::chunk{background:"+color(category)+";border-radius:3px;}")
            self.categories.addWidget(bar)
        if not total:
            self.categories.addWidget(label("暂无数据", 12, "#aaaab2"))
            self.insight.setText("这段时间没有日程或准备负载。试试切换到其他日期。")
        else:
            top = max(peak.entries, key=lambda e: e.effort)
            short = top.title if len(top.title) <= 40 else top.title[:39] + "…"
            excess = peak.effort - capacity
            warning = f"，超出 {excess:.1f} 标准小时" if excess > 0 else ""
            self.insight.setText(f"{peak.day:%m/%d} 负载最高{warning}，主要来自「{short}」"
                                 f"{'的准备' if top.source == '准备' else ''}。点击柱形查看明细。")
        self.select(self.chart.index)

    def select(self, index):
        if not 0 <= index < len(self.days):
            return
        self.chart.index = index
        self.chart.update()
        day = self.days[index]
        self.heading.setText(f"{day.day:%m/%d} 周{WEEK[day.day.weekday()]}   ·   {day.effort/self.capacity.value():.0%}")
        clear(self.details)
        for entry in sorted(day.entries, key=lambda e: -e.effort):
            row = QHBoxLayout()
            row.addWidget(label("●", 12, color(entry.category)))
            name = ElidingLabel(entry.title)
            name.setTextFormat(Qt.TextFormat.PlainText)
            name.setMinimumWidth(0)
            level = LEVELS[entry.level].label if entry.level else "自动"
            name.setToolTip(f"{entry.title} · {entry.kind} · {level} · {entry.hours:.2f} h × {entry.intensity:g}"
                            f" = {entry.effort:.2f} 标准小时")
            row.addWidget(name, 1)
            if entry.level:
                row.addWidget(label(level, 12, TINTS[entry.level], True))
            amount = f"{entry.hours:.2f}".rstrip("0").rstrip(".")
            row.addWidget(label(f"{entry.source} {amount} h × {entry.intensity:g}", 12, "#bdbdc6"))
            self.details.addLayout(row)
        if not day.entries:
            self.details.addWidget(label("当天没有安排", 12, "#aaaab2"))
