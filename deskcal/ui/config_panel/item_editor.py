"""Shared live editor for the desktop countdown and progress lists."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from functools import partial

from PyQt6.QtCore import Qt, QTime
from PyQt6.QtWidgets import (
    QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QScrollArea, QSizePolicy, QStyle, QVBoxLayout, QWidget,
)

from deskcal.ui.desktop_overlay.widgets.countdown_widget import format_remaining
from deskcal.ui.desktop_overlay.widgets.progress_widget import compute_percent
from deskcal.ui.dialogs.date_field import DateField
from deskcal.ui.dialogs.time_edit import SectionTimeEdit
from deskcal.ui.style_utils import ElidingLabel, make_scroll_area_transparent


_STYLE = """
QDialog#itemEditor { background: #191a1c; }
QWidget { color: #f1f2f3; font-size: 13px; }
QLabel { background: transparent; }
QLabel#heading { font-size: 19px; font-weight: 700; }
QLabel#caption { color: #adb3be; font-size: 12px; }
QLabel#value { color: #95c8ff; font-weight: 600; }
QFrame#form, QFrame#entry {
    background: #232529; border: 1px solid #35383e; border-radius: 10px;
}
QFrame#entry[editing="true"] { background: #203349; border-color: #42709d; }
QLineEdit, QTimeEdit {
    background: #191b1e; border: 1px solid #41444a; border-radius: 6px;
    min-height: 30px; padding: 0 8px;
}
QPushButton {
    background: #303338; border: 1px solid #42454b; border-radius: 6px;
    min-height: 28px; padding: 0 10px;
}
QPushButton:hover { background: #3d4148; }
QPushButton#submit { background: #2265aa; border-color: #4486c8; }
QPushButton#submit:hover { background: #2b76bc; }
QPushButton#delete { background: transparent; border-color: transparent; padding: 0 6px; }
QPushButton#delete:hover { background: #713b40; }
QPushButton:focus, QLineEdit:focus, QTimeEdit:focus { border-color: #72aff4; }
"""


def _button(text, callback, name=""):
    button = QPushButton(text)
    button.setObjectName(name)
    button.setAutoDefault(False)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    button.clicked.connect(callback)
    return button


def _label(text, name):
    label = QLabel(text)
    label.setObjectName(name)
    return label


class _ItemEditor(QDialog):
    def __init__(self, config: dict, parent=None, *, on_change=None, index=-1):
        super().__init__(parent)
        self._config = config
        self._items = list(config.get("items", []))
        self._on_change = on_change
        self._deleted = []
        self.setObjectName("itemEditor")
        self.setWindowTitle(self.kind + "设置")
        self.setStyleSheet(_STYLE)
        self.resize(580, 452)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)
        self._heading = _label("", "heading")
        layout.addWidget(self._heading)
        card = QFrame()
        card.setObjectName("form")
        form = QVBoxLayout(card)
        form.setContentsMargins(12, 12, 12, 12)
        form.setSpacing(10)
        self._title = QLineEdit()
        self._title.setPlaceholderText(self.placeholder)
        self._title.setAccessibleName("名称")
        form.addWidget(self._title)
        fields = QHBoxLayout()
        fields.setSpacing(8)
        self._make_fields(fields)
        fields.addStretch()
        self._cancel = _button("取消编辑", self._reset)
        self._submit = _button("", self._save, "submit")
        self._submit.setDefault(True)
        fields.addWidget(self._cancel)
        fields.addWidget(self._submit)
        form.addLayout(fields)
        layout.addWidget(card)
        status = QHBoxLayout()
        self._count = _label("", "caption")
        self._message = _label("", "caption")
        self._undo = _button("撤销删除", self._restore)
        status.addWidget(self._count)
        status.addStretch()
        status.addWidget(self._message)
        status.addWidget(self._undo)
        layout.addLayout(status)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        make_scroll_area_transparent(scroll)
        content = QWidget()
        self._rows = QVBoxLayout(content)
        self._rows.setContentsMargins(0, 0, 0, 0)
        self._rows.setSpacing(6)
        self._rows.setAlignment(Qt.AlignmentFlag.AlignTop)
        scroll.setWidget(content)
        layout.addWidget(scroll, 1)
        self._edit(index if 0 <= index < len(self._items) else -1)

    def result_config(self):
        return {**self._config, "items": list(self._items)}

    def _edit(self, index):
        self._index = index
        item = self._items[index] if index >= 0 else {}
        self._title.setText(item.get("title", ""))
        self._title.setFocus()
        self._title.selectAll()
        self._load_fields(item)
        self._message.clear()
        self._refresh()

    def _reset(self):
        self._edit(-1)

    def _save(self):
        title = self._title.text().strip()
        if not title:
            self._title.setFocus()
            self._message.setText("请输入名称")
            return
        fields = self._field_values()
        if fields is None:
            return
        if self._index < 0:
            self._items.append({"title": title, **fields})
            message = "已添加"
        else:
            self._items[self._index] = {**self._items[self._index], "title": title, **fields}
            message = "已保存"
        self._reset()
        self._publish(message)

    def _delete(self, index):
        self._deleted.append((index, self._items.pop(index)))
        if index == self._index:
            self._reset()
        else:
            if index < self._index:
                self._index -= 1
            self._refresh()
        self._publish("已删除")

    def _restore(self):
        index, item = self._deleted.pop()
        self._items.insert(index, item)
        if self._index >= index:
            self._index += 1
        self._refresh()
        self._publish("已恢复")

    def _publish(self, message):
        self._message.setText(message)
        if self._on_change is not None:
            self._on_change(self.result_config())

    def _refresh(self):
        editing = self._index >= 0
        self._heading.setText(("编辑" if editing else "添加") + self.kind)
        self._cancel.setVisible(editing)
        self._submit.setText("保存修改" if editing else "＋ 添加")
        self._undo.setVisible(bool(self._deleted))
        self._count.setText(f"{self.kind}  ·  {len(self._items)}")
        while self._rows.count():
            widget = self._rows.takeAt(0).widget()
            widget.hide()
            widget.deleteLater()
        if not self._items:
            self._rows.addWidget(_label("填写上方信息，按回车添加第一条" + self.kind, "caption"))
        for index in self._indices():
            item = self._items[index]
            row = QFrame()
            row.setObjectName("entry")
            row.setProperty("editing", index == self._index)
            line = QHBoxLayout(row)
            line.setContentsMargins(12, 8, 8, 8)
            info = QVBoxLayout()
            info.setSpacing(3)
            name = ElidingLabel(item["title"])
            name.setTextFormat(Qt.TextFormat.PlainText)
            name.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            details, value = self._summary(item)
            info.addWidget(name)
            info.addWidget(_label(details, "caption"))
            line.addLayout(info, 1)
            line.addWidget(_label(value, "value"))
            line.addWidget(_button("编辑", partial(self._edit, index)))
            remove = _button("", partial(self._delete, index), "delete")
            remove.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_TrashIcon))
            remove.setToolTip("删除 " + item["title"])
            remove.setAccessibleName(remove.toolTip())
            line.addWidget(remove)
            self._rows.addWidget(row)

    def _indices(self):
        return range(len(self._items))


class CountdownSettingsDialog(_ItemEditor):
    kind = "倒计时"
    placeholder = "事件名称，例如「项目截止」"

    def _make_fields(self, fields):
        self._date = DateField()
        self._time = SectionTimeEdit()
        self._time.setDisplayFormat("HH:mm")
        fields.addWidget(QLabel("截止"))
        fields.addWidget(self._date)
        fields.addWidget(self._time)

    def _load_fields(self, item):
        deadline = datetime.fromisoformat(item["deadline"]) if item else None
        self._date.setDate(deadline.date() if deadline else date.today())
        self._time.setTime(deadline.time() if deadline else QTime(23, 59))

    def _field_values(self):
        deadline = datetime.combine(self._date.date(), self._time.time().toPyTime())
        return {"deadline": deadline.isoformat()}

    def _indices(self):
        return sorted(super()._indices(), key=lambda index: self._items[index]["deadline"])

    def _summary(self, item):
        deadline = datetime.fromisoformat(item["deadline"])
        return deadline.strftime("%Y/%m/%d  %H:%M"), format_remaining((deadline - datetime.now()).total_seconds())


class ProgressSettingsDialog(_ItemEditor):
    kind = "进度条"
    placeholder = "目标名称，例如「本学期」"

    def _make_fields(self, fields):
        self._start = DateField()
        self._end = DateField()
        fields.addWidget(QLabel("从"))
        fields.addWidget(self._start)
        fields.addWidget(QLabel("到"))
        fields.addWidget(self._end)

    def _load_fields(self, item):
        self._start.setDate(date.fromisoformat(item["start"]) if item else date.today())
        self._end.setDate(date.fromisoformat(item["end"]) if item else date.today() + timedelta(days=30))

    def _field_values(self):
        if self._start.date() > self._end.date():
            self._message.setText("结束日期不能早于开始日期")
            return None
        return {"start": self._start.date().isoformat(), "end": self._end.date().isoformat()}

    def _summary(self, item):
        start, end = date.fromisoformat(item["start"]), date.fromisoformat(item["end"])
        return f"{start:%Y/%m/%d}  –  {end:%Y/%m/%d}", f"{compute_percent(start, end, date.today())}%"
