from deskcal.utils.monitor import compute_screen_signature, describe_screen


class _Geometry:
    def width(self):
        return 2560

    def height(self):
        return 1440


class _Screen:
    def name(self):
        return "DISPLAY2"

    def geometry(self):
        return _Geometry()

    def devicePixelRatio(self):
        return 1.25


def test_screen_signature_uses_display_name_size_and_scale():
    screen = _Screen()

    assert compute_screen_signature(screen) == "DISPLAY2:2560x1440:1.25"
    assert describe_screen(screen) == "DISPLAY2 · 2560×1440 · 1.25× 缩放"


def test_layout_signature_keeps_old_windows_profile_keys(monkeypatch):
    from deskcal.utils import monitor

    class Geometry(_Geometry):
        def x(self):
            return -2560

        def y(self):
            return 0

    class External(_Screen):
        def geometry(self):
            return Geometry()

    monkeypatch.setattr(monitor.QGuiApplication, "screens", staticmethod(lambda: [External()]))
    assert monitor.compute_monitor_signature() == "2560x1440@-2560,0:1.25"
