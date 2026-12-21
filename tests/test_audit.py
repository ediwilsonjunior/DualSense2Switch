"""Correções da auditoria do app desktop."""
import json
import os
import socket
import threading
import time
from types import SimpleNamespace

import pytest

from dualsense2switch import evdev_codes as ec
from dualsense2switch.app import STREAM_ERROR, STREAM_RESOLVING, STREAM_SENDING, STREAM_STOPPED, Bridge
from dualsense2switch.capture import (
    DeviceNotFound, DevicePermissionDenied, DualSenseReader, ReaderCallbacks, _EvdevHandle, sysfs_dualsense_nodes,
)
from dualsense2switch.config import Config, ConfigError
from dualsense2switch.fsutil import atomic_write_text, config_dir
from dualsense2switch.net import UdpSender
from dualsense2switch.rawinput import RESET_EVENT, RawInput
from dualsense2switch.state import ControllerState


# ---------- A2: permissão x não encontrado ----------
def make_sysfs(root, entries):
    for event, vendor, product, name in entries:
        d = root / event / "device"
        (d / "id").mkdir(parents=True)
        (d / "id" / "vendor").write_text(vendor + "\n")
        (d / "id" / "product").write_text(product + "\n")
        (d / "name").write_text(name + "\n")


def test_sysfs_finds_only_the_gamepad_node(tmp_path):
    make_sysfs(tmp_path, [
        ("event5", "054c", "0ce6", "DualSense Wireless Controller"),
        ("event6", "054c", "0ce6", "DualSense Wireless Controller Touchpad"),
        ("event7", "054c", "0ce6", "DualSense Wireless Controller Motion Sensors"),
        ("event8", "045e", "028e", "Xbox 360 Controller"),
        ("event9", "054c", "0df2", "DualSense Edge Wireless Controller"),
    ])
    assert sysfs_dualsense_nodes(tmp_path) == ["/dev/input/event5", "/dev/input/event9"]
    assert sysfs_dualsense_nodes(tmp_path / "nao-existe") == []


def test_reader_reports_status_message_and_clears_on_connect():
    msgs, done = [], threading.Event()

    class Src:
        n = 0

        def open(self):
            Src.n += 1
            if Src.n == 1:
                raise DevicePermissionDenied("sem permissão")
            h = SimpleNamespace(name="DS", initial_events=lambda: [], read=lambda t: time.sleep(t) or [],
                                close=lambda: None)
            return h

    cbs = ReaderCallbacks(lambda n: done.set(), lambda: None, lambda e: None, msgs.append)
    r = DualSenseReader(Src(), cbs, retry_seconds=0.01, poll_seconds=0.01)
    r.start()
    assert done.wait(3)
    r.stop()
    r.join(2)
    assert msgs[:2] == ["sem permissão", ""]
    assert issubclass(DevicePermissionDenied, DeviceNotFound)


# ---------- A3: SYN_DROPPED ----------
class FakeDev:
    name = "fake"

    def __init__(self, fd, batches):
        self.fd, self.batches = fd, list(batches)

    def read(self):
        return iter(self.batches.pop(0))

    def active_keys(self):
        return [ec.BTN_EAST]

    def capabilities(self):
        return {ec.EV_ABS: [(ec.ABS_X, None)]}

    def absinfo(self, code):
        return SimpleNamespace(value=200)

    def close(self):
        pass


def ev(t, c, v):
    return SimpleNamespace(type=t, code=c, value=v)


def test_syn_dropped_resyncs_from_device_state():
    rfd, wfd = os.pipe()
    os.write(wfd, b"x")  # select() enxerga o fd como legível
    try:
        dev = FakeDev(rfd, [[ev(ec.EV_KEY, ec.BTN_SOUTH, 1), ev(ec.EV_SYN, ec.SYN_DROPPED, 0)]])
        events = _EvdevHandle(dev).read(0.1)
    finally:
        os.close(rfd)
        os.close(wfd)
    assert events[0] == RESET_EVENT
    raw = RawInput()
    raw.apply(ec.EV_KEY, ec.BTN_SOUTH, 1)  # estado antigo (possivelmente defasado)
    raw.apply_all(events)
    assert not raw.key(ec.BTN_SOUTH), "botão antigo descartado"
    assert raw.key(ec.BTN_EAST) and raw.axis(ec.ABS_X, 0) == 200, "estado atual do dispositivo reaplicado"


# ---------- A4: ICMP vira erro visível ----------
def test_closed_port_surfaces_as_send_errors():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()  # ninguém escutando: o kernel devolve ICMP port unreachable
    sender = UdpSender("127.0.0.1", port, lambda: ControllerState(), rate_hz=250)
    sender.start()
    time.sleep(0.4)
    sender.stop()
    sender.join(2)
    assert sender.errors >= 1 and sender.last_error


# ---------- A1: início assíncrono ----------
def test_start_stream_does_not_block_and_reports_dns_failure(monkeypatch):
    release = threading.Event()

    def slow_fail(*a, **k):
        release.wait(2)
        raise socket.gaierror("nome desconhecido")

    monkeypatch.setattr(socket, "getaddrinfo", slow_fail)
    bridge = Bridge(Config(esp_host="esp32.invalido", udp_port=4210))
    t0 = time.monotonic()
    bridge.start_stream()
    assert time.monotonic() - t0 < 0.5, "start_stream não pode esperar o DNS"
    assert bridge.snapshot().stream_status == STREAM_RESOLVING
    release.set()
    end = time.time() + 3
    while time.time() < end and bridge.snapshot().stream_status != STREAM_ERROR:
        time.sleep(0.01)
    snap = bridge.snapshot()
    assert snap.stream_status == STREAM_ERROR and "esp32.invalido" in snap.stream_error and not snap.streaming
    bridge.stop()


def test_stop_while_resolving_never_starts_sender(monkeypatch):
    gate = threading.Event()
    real = socket.getaddrinfo

    def gated(*a, **k):
        gate.wait(2)
        return real(*a, **k)

    monkeypatch.setattr(socket, "getaddrinfo", gated)
    bridge = Bridge(Config(esp_host="127.0.0.1", udp_port=4210))
    bridge.start_stream()
    bridge.stop_stream()
    gate.set()
    time.sleep(0.3)
    assert bridge.snapshot().stream_status == STREAM_STOPPED and not bridge.snapshot().streaming
    bridge.stop()


def test_start_stream_sending_status():
    sink = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sink.bind(("127.0.0.1", 0))
    bridge = Bridge(Config(esp_host="127.0.0.1", udp_port=sink.getsockname()[1]))
    bridge.start_stream()
    end = time.time() + 3
    while time.time() < end and bridge.snapshot().stream_status != STREAM_SENDING:
        time.sleep(0.01)
    assert bridge.snapshot().streaming
    bridge.stop()
    sink.close()
    assert bridge.snapshot().stream_status == STREAM_STOPPED


# ---------- A5: config ----------
@pytest.mark.parametrize("field,value", [
    ("udp_port", "4210"), ("rate_hz", 2.5), ("timeout_ms", None), ("esp_host", 5), ("invert_y", "sim"),
    ("key_overrides", []), ("stick_deadzone", "x"), ("udp_port", True),
])
def test_config_type_errors_are_config_errors(field, value):
    cfg = Config()
    setattr(cfg, field, value)
    with pytest.raises(ConfigError):
        cfg.validate()


def test_config_load_with_wrong_types_raises_config_error(tmp_path):
    p = tmp_path / "c.json"
    p.write_text(json.dumps({"udp_port": "abc"}))
    with pytest.raises(ConfigError):
        Config.load(p)
    p.write_bytes(b"\xff\xfe\x00")
    with pytest.raises(ConfigError):
        Config.load(p)


def test_atomic_write_leaves_no_temp_files_and_replaces(tmp_path):
    target = tmp_path / "sub" / "f.json"
    atomic_write_text(target, "um")
    atomic_write_text(target, "dois")
    assert target.read_text() == "dois" and [p.name for p in target.parent.iterdir()] == ["f.json"]


def test_config_dir_follows_xdg_and_ignores_relative(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    assert config_dir() == tmp_path / "dualsense2switch"
    monkeypatch.setenv("XDG_CONFIG_HOME", "relativo")
    assert config_dir().parts[-2:] == (".config", "dualsense2switch")
