import os
from datetime import date

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QPushButton

from deskcal.ui.config_panel.item_editor import CountdownSettingsDialog, ProgressSettingsDialog
from deskcal.ui.desktop_overlay.widgets.countdown_widget import CountdownWidget
from deskcal.ui.desktop_overlay.widgets.progress_widget import ProgressWidget


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.mark.parametrize("editor", [CountdownSettingsDialog, ProgressSettingsDialog])
def test_live_add_edit_delete_restore(app, editor):
    changes = []
    original = {"items": [], "custom": 12}
    dialog = editor(original, on_change=changes.append)
    dialog.show()
    app.processEvents()
    dialog._title.setText("First")
    QTest.keyClick(dialog._title, Qt.Key.Key_Return)
    assert len(changes) == 1
    assert changes[0]["items"][0]["title"] == "First"
    assert changes[0]["custom"] == 12
    assert original["items"] == []
    row = dialog._rows.itemAt(0).widget()
    row.findChildren(QPushButton)[0].click()
    dialog._title.setText("Updated")
    dialog._submit.click()
    assert changes[1]["items"][0]["title"] == "Updated"
    dialog._rows.itemAt(0).widget().findChild(QPushButton, "delete").click()
    assert changes[2]["items"] == []
    dialog._undo.click()
    assert changes[3] == changes[1]
    assert changes[0]["items"][0]["title"] == "First"
    dialog.close()


def test_invalid_progress_range(app):
    changes = []
    dialog = ProgressSettingsDialog({}, on_change=changes.append)
    dialog._title.setText("example")
    dialog._start.setDate(date(2030, 1, 2))
    dialog._end.setDate(date(2030, 1, 1))
    dialog._submit.click()
    assert not changes
    dialog.close()


def test_sorted_countdown_edit_preserves_index_and_extra_fields(app):
    config = {"items": [
        {"title": "later", "deadline": "2030-01-02T14:00:00"},
        {"title": "earlier", "deadline": "2030-01-01T11:25:00", "other": 3},
    ]}
    widget = CountdownWidget(config)
    widget.show()
    app.processEvents()
    requests = []
    widget.editRequested.connect(requests.append)
    QTest.mouseDClick(widget, Qt.MouseButton.LeftButton, pos=QPoint(15, 15))
    assert requests == [1]
    dialog = CountdownSettingsDialog(config, index=requests[0])
    assert dialog._title.text() == "earlier"
    dialog._title.setText("updated")
    dialog._submit.click()
    assert dialog.result_config()["items"] == [config["items"][0], {**config["items"][1], "title": "updated"}]
    dialog.close()
    widget.close()


@pytest.mark.parametrize("kind", [CountdownWidget, ProgressWidget])
def test_empty_widget_opens_add(app, kind):
    widget = kind({})
    widget.show()
    app.processEvents()
    requests = []
    widget.editRequested.connect(requests.append)
    QTest.mouseDClick(widget, Qt.MouseButton.LeftButton)
    assert requests == [-1]
    widget.close()
