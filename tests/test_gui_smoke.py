"""Teste básico da GUI (PySide6). Ignorado se PySide6 não estiver instalado; no CI roda sob Xvfb."""
import json
import os
import time

import pytest

pytest.importorskip("PySide6")
if not os.environ.get("DISPLAY"):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QInputDialog, QMessageBox  # noqa: E402

from dualsense2switch import evdev_codes as ec  # noqa: E402
from dualsense2switch.capture import DeviceNotFound  # noqa: E402
from dualsense2switch.gui.main_window import MainWindow  # noqa: E402
from dualsense2switch.gui.theme import STYLESHEET  # noqa: E402
from dualsense2switch.sources import Source  # noqa: E402
from dualsense2switch.state import Button  # noqa: E402


@pytest.fixture(scope="module")
def app():
    inst = QApplication.instance() or QApplication([])
    inst.setStyleSheet(STYLESHEET)
    return inst


class Handle:
    name = "Fake DualSense"

    def __init__(self):
        self.pending = []

    def initial_events(self):
        return []

    def push(self, events):
        self.pending.extend(events)

    def read(self, timeout):
        if self.pending:
            ev, self.pending = self.pending, []
            return ev
        time.sleep(min(timeout, 0.01))
        return []

    def close(self):
        pass


class OneShot:
    def __init__(self, handle):
        self.handle, self.used = handle, False

    def open(self):
        if self.used:
            raise DeviceNotFound("já aberto")
        self.used = True
        return self.handle


@pytest.fixture
def win(app, tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    handle = Handle()
    w = MainWindow(source=OneShot(handle))
    w.handle = handle
    w.cfg_dir = tmp_path / "dualsense2switch"
    w.show()
    yield w
    w.close()


def pump(app, cond, timeout=3.0):
    end = time.time() + timeout
    while time.time() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.01)
    return False


def test_window_builds_and_shows_connection(app, win):
    assert pump(app, lambda: win.bridge.snapshot().device_connected)
    win.refresh()
    assert "Fake DualSense" in win.status.usb.text()
    assert "parada" in win.status.link.text()
    assert win.mapping.profile_combo.count() == 1 and win.mapping.profile_combo.currentText() == "Padrão"


def test_builtin_profile_is_readonly_in_ui(app, win, monkeypatch):
    assert not win.mapping.dest_combos[Source.CROSS].isEnabled()
    assert not win.mapping.delete_btn.isEnabled() and not win.mapping.rename_btn.isEnabled()
    shown = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: shown.append(a[2]))
    win.mapping._on_dest_chosen(Source.CROSS, "A")
    assert shown and "somente leitura" in shown[0]


def test_create_profile_remap_and_see_it_applied(app, win, monkeypatch):
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("Meu perfil", True))
    win.mapping.new_btn.click()
    assert win.profiles.active_name == "Meu perfil"
    assert win.mapping.dest_combos[Source.CROSS].isEnabled()
    assert win.bridge.snapshot().profile_name == "Meu perfil"

    combo = win.mapping.dest_combos[Source.CROSS]
    idx = combo.findData("A")
    assert idx >= 0
    combo.setCurrentIndex(idx)
    combo.activated.emit(idx)  # mesmo caminho de um clique do usuário
    assert win.profiles.active.mapping[Source.CROSS] is Button.A

    assert pump(app, lambda: win.bridge.snapshot().device_connected)
    win.handle.push([(ec.EV_KEY, ec.BTN_SOUTH, 1)])
    assert pump(app, lambda: win.bridge.snapshot().state.pressed(Button.A))
    win.refresh()
    assert win.mapping.source_labels[Source.CROSS].objectName() == "sourceActive"
    win.handle.push([(ec.EV_KEY, ec.BTN_SOUTH, 0)])
    assert pump(app, lambda: win.bridge.snapshot().state.buttons == 0)

    saved = json.loads((win.cfg_dir / "profiles.json").read_text(encoding="utf-8"))
    assert saved["active"] == "Meu perfil" and saved["profiles"][0]["mapping"]["CROSS"] == "A"


def test_sticks_controls_and_restore(app, win, monkeypatch):
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("Analógicos", True))
    win.mapping.new_btn.click()
    win.mapping.swap.click()
    dz, inv_x, inv_y = win.mapping.stick_widgets["left"]
    inv_x.click()
    dz.setValue(0.25)
    p = win.profiles.active
    assert p.swap_sticks and p.left.invert_x and p.left.deadzone == 0.25
    win.mapping.reset_stick_btn.click()
    p = win.profiles.active
    assert not p.swap_sticks and not p.left.invert_x and p.left.deadzone == 0.08
    assert not win.mapping.swap.isChecked()


def test_rename_delete_and_restore_default(app, win, monkeypatch):
    names = iter([("Um", True), ("Dois", True)])
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: next(names))
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    win.mapping.new_btn.click()
    win.mapping.rename_btn.click()
    assert win.profiles.names() == ["Padrão", "Dois"]
    win.profiles.set_mapping(Source.CROSS, Button.X)
    win.mapping.refresh()
    win.mapping.reset_map_btn.click()
    assert win.profiles.active.mapping[Source.CROSS] is Button.B
    win.mapping.delete_btn.click()
    assert win.profiles.names() == ["Padrão"] and win.profiles.active_name == "Padrão"
    assert not win.mapping.dest_combos[Source.CROSS].isEnabled()


def test_invalid_name_shows_message_and_keeps_state(app, win, monkeypatch):
    shown = []
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("   ", True))
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: shown.append(a[2]))
    win.mapping.new_btn.click()
    assert shown and win.profiles.names() == ["Padrão"]


def test_start_stream_without_host_warns_and_with_host_runs(app, win, monkeypatch):
    shown = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: shown.append(a[2]))
    win.connection.toggle.click()
    assert shown and "host" in shown[0].lower()
    win.connection.host.setText("127.0.0.1")
    win.connection.toggle.click()
    assert pump(app, lambda: win.bridge.snapshot().streaming)
    win.refresh()
    assert win.connection.toggle.text() == "Parar transmissão"
    assert pump(app, lambda: win.bridge.snapshot().sent > 5)
    win.connection.toggle.click()
    assert pump(app, lambda: not win.bridge.snapshot().streaming)
