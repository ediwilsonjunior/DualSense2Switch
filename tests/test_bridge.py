import time

import pytest

from dualsense2switch import evdev_codes as ec
from dualsense2switch.app import Bridge
from dualsense2switch.capture import DeviceNotFound
from dualsense2switch.config import Config, ConfigError
from dualsense2switch.simulator import Simulator
from dualsense2switch.state import Button, ControllerState


class Handle:
    name = "Fake DualSense"

    def __init__(self):
        self.pending = []

    def initial_events(self):
        return []

    def read(self, timeout):
        if self.pending:
            ev, self.pending = self.pending, []
            return ev
        time.sleep(timeout)
        return []

    def close(self):
        pass


class OneShotSource:
    def __init__(self, handle):
        self.handle, self.used = handle, False

    def open(self):
        if self.used:
            raise DeviceNotFound("já aberto")
        self.used = True
        return self.handle


def wait_for(cond, timeout=3.0):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.01)
    return False


def test_bridge_end_to_end_to_simulator():
    handle = Handle()
    sim = Simulator(port=0, timeout_ms=300, host="127.0.0.1")
    sim.start()
    cfg = Config(esp_host="127.0.0.1", udp_port=sim.port, rate_hz=250, timeout_ms=300)
    bridge = Bridge(cfg, OneShotSource(handle))
    bridge.start_capture()
    try:
        assert wait_for(lambda: bridge.snapshot().device_connected)
        bridge.start_stream()
        handle.pending = [(ec.EV_KEY, ec.BTN_EAST, 1), (ec.EV_ABS, ec.ABS_X, 255)]
        assert wait_for(lambda: sim.snapshot()[0].pressed(Button.A))
        st = sim.snapshot()[0]
        assert st.lx == 4095
        assert bridge.snapshot().streaming and bridge.snapshot().sent > 0
    finally:
        bridge.stop()
    # ao parar, o receptor deve soltar tudo (pacotes neutros finais ou timeout)
    assert wait_for(lambda: sim.snapshot()[0] == ControllerState(), 2.0)
    sim.stop()
    sim.join(2)


def test_bridge_requires_host_to_stream():
    bridge = Bridge(Config(), OneShotSource(Handle()))
    with pytest.raises(ConfigError):
        bridge.start_stream()
