import threading
import time

import pytest

from dualsense2switch import evdev_codes as ec
from dualsense2switch.builder import StateBuilder
from dualsense2switch.capture import (
    DeviceLost,
    DeviceNotFound,
    DualSenseReader,
    ReaderCallbacks,
    is_dualsense_candidate,
)
from dualsense2switch.config import Config, ConfigError
from dualsense2switch.mapping import ButtonMapper, MappingError
from dualsense2switch.normalize import NormalizeConfig, stick_axis
from dualsense2switch.rawinput import RawInput
from dualsense2switch.state import STICK_CENTER, Button, ControllerState


# ---------- normalização ----------
def test_stick_center_and_deadzone():
    assert stick_axis(128, 0.08) == STICK_CENTER
    assert stick_axis(127, 0.08) == STICK_CENTER
    assert stick_axis(135, 0.08) == STICK_CENTER  # dentro da zona morta


def test_stick_extremes():
    assert stick_axis(255, 0.08) == 4095
    assert stick_axis(0, 0.08) == 1
    assert stick_axis(255, 0.0) == 4095


def test_stick_invert():
    assert stick_axis(0, 0.08, invert=True) == 4095
    assert stick_axis(255, 0.08, invert=True) == 1


def test_stick_monotonic():
    values = [stick_axis(r, 0.1) for r in range(256)]
    assert values == sorted(values)


def test_stick_clamps_out_of_range_raw():
    assert stick_axis(999, 0.0) == 4095
    assert stick_axis(-5, 0.0) == 1


def test_normalize_config_validation():
    with pytest.raises(ValueError):
        NormalizeConfig(stick_deadzone=0.6)
    with pytest.raises(ValueError):
        NormalizeConfig(trigger_threshold=300)


# ---------- mapeamento / builder ----------
def build(events, **kw):
    raw = RawInput()
    raw.apply_all(events)
    return StateBuilder(**kw).build(raw)


def test_neutral_state():
    st = build([])
    assert st == ControllerState()
    assert st.is_valid()


def test_face_buttons_positional_mapping():
    st = build([(ec.EV_KEY, ec.BTN_SOUTH, 1), (ec.EV_KEY, ec.BTN_NORTH, 1)])
    assert st.pressed(Button.B) and st.pressed(Button.X)
    assert not st.pressed(Button.A) and not st.pressed(Button.Y)


def test_button_release_and_repeat():
    raw = RawInput()
    raw.apply(ec.EV_KEY, ec.BTN_EAST, 1)
    raw.apply(ec.EV_KEY, ec.BTN_EAST, 2)  # autorepeat
    assert StateBuilder().build(raw).pressed(Button.A)
    raw.apply(ec.EV_KEY, ec.BTN_EAST, 0)
    assert not StateBuilder().build(raw).pressed(Button.A)


def test_dpad_from_hat():
    st = build([(ec.EV_ABS, ec.ABS_HAT0X, -1), (ec.EV_ABS, ec.ABS_HAT0Y, -1)])
    assert st.pressed(Button.DPAD_LEFT) and st.pressed(Button.DPAD_UP)
    st = build([(ec.EV_ABS, ec.ABS_HAT0X, 1), (ec.EV_ABS, ec.ABS_HAT0Y, 1)])
    assert st.pressed(Button.DPAD_RIGHT) and st.pressed(Button.DPAD_DOWN)


def test_triggers_analog_and_digital_threshold():
    st = build([(ec.EV_ABS, ec.ABS_Z, 200), (ec.EV_ABS, ec.ABS_RZ, 50)])
    assert st.l2 == 200 and st.r2 == 50
    assert st.pressed(Button.ZL) and not st.pressed(Button.ZR)


def test_stick_y_inverted_by_default():
    st = build([(ec.EV_ABS, ec.ABS_Y, 0), (ec.EV_ABS, ec.ABS_RY, 255)])
    assert st.ly == 4095 and st.ry == 1


def test_overrides_and_errors():
    mapper = ButtonMapper.from_overrides({str(ec.BTN_SOUTH): "A", hex(ec.BTN_EAST): "NONE"})
    st = build([(ec.EV_KEY, ec.BTN_SOUTH, 1), (ec.EV_KEY, ec.BTN_EAST, 1)], mapper=mapper)
    assert st.pressed(Button.A) and not st.pressed(Button.B)
    with pytest.raises(MappingError):
        ButtonMapper.from_overrides({"304": "TURBO"})
    with pytest.raises(MappingError):
        ButtonMapper.from_overrides({"xyz": "A"})


def test_state_validation():
    assert not ControllerState(lx=5000).is_valid()
    assert not ControllerState(l2=300).is_valid()
    assert not ControllerState(buttons=1 << 20).is_valid()


# ---------- config ----------
def test_config_roundtrip(tmp_path):
    p = tmp_path / "c.json"
    Config(esp_host="192.168.1.9", rate_hz=125).save(p)
    assert Config.load(p).esp_host == "192.168.1.9"
    assert Config.load(p).rate_hz == 125


def test_config_missing_file_gives_defaults(tmp_path):
    assert Config.load(tmp_path / "nope.json") == Config()


def test_config_invalid(tmp_path):
    with pytest.raises(ConfigError):
        Config(udp_port=0).validate()
    with pytest.raises(ConfigError):
        Config().validate(require_host=True)
    with pytest.raises(ConfigError):
        Config(key_overrides={"304": "TURBO"}).validate()
    bad = tmp_path / "bad.json"
    bad.write_text("{nope", encoding="utf-8")
    with pytest.raises(ConfigError):
        Config.load(bad)


# ---------- detecção ----------
def test_candidate_detection():
    keys, axes = [ec.BTN_SOUTH], [ec.ABS_X, ec.ABS_RZ]
    assert is_dualsense_candidate(0x054C, 0x0CE6, "DualSense Wireless Controller", keys, axes)
    assert not is_dualsense_candidate(0x054C, 0x0CE6, "DualSense Wireless Controller Touchpad", keys, axes)
    assert not is_dualsense_candidate(0x054C, 0x0CE6, "DualSense Motion Sensors", keys, axes)
    assert not is_dualsense_candidate(0x045E, 0x028E, "Xbox", keys, axes)
    assert not is_dualsense_candidate(0x054C, 0x0CE6, "DualSense", [], axes)


# ---------- reconexão do leitor ----------
class FakeHandle:
    name = "Fake DualSense"

    def __init__(self, batches, lose_after=True):
        self.batches = list(batches)
        self.lose_after = lose_after
        self.closed = False

    def initial_events(self):
        return [(ec.EV_ABS, ec.ABS_X, 128)]

    def read(self, timeout):
        if self.batches:
            return self.batches.pop(0)
        if self.lose_after:
            raise DeviceLost("unplugged")
        time.sleep(timeout)
        return []

    def close(self):
        self.closed = True


class FakeSource:
    def __init__(self, handles):
        self.handles = list(handles)
        self.attempts = 0

    def open(self):
        self.attempts += 1
        if self.attempts == 1 or not self.handles:
            raise DeviceNotFound("nenhum")
        return self.handles.pop(0)


def test_reader_connects_loses_and_reconnects():
    log, evs = [], []
    done = threading.Event()
    h1 = FakeHandle([[(ec.EV_KEY, ec.BTN_SOUTH, 1)]])
    h2 = FakeHandle([[(ec.EV_KEY, ec.BTN_EAST, 1)]], lose_after=False)

    def on_events(e):
        evs.extend(e)
        if (ec.EV_KEY, ec.BTN_EAST, 1) in e:
            done.set()

    cbs = ReaderCallbacks(lambda n: log.append(("up", n)), lambda: log.append("down"), on_events)
    reader = DualSenseReader(FakeSource([h1, h2]), cbs, retry_seconds=0.01, poll_seconds=0.01)
    reader.start()
    assert done.wait(3), "não reconectou"
    reader.stop()
    reader.join(2)
    assert log[:3] == [("up", "Fake DualSense"), "down", ("up", "Fake DualSense")]
    assert h1.closed and h2.closed
    assert (ec.EV_KEY, ec.BTN_SOUTH, 1) in evs
