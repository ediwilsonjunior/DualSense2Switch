"""Bridge: liga captura -> estado -> emissor UDP. Sem dependência de GUI (usável headless)."""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass

from .builder import StateBuilder
from .capture import DeviceSource, DualSenseReader, EvdevSource, ReaderCallbacks
from .config import Config
from .net import UdpSender
from .rawinput import Event, RawInput
from .state import NEUTRAL, ControllerState


@dataclass(frozen=True)
class BridgeSnapshot:
    state: ControllerState
    device_connected: bool
    device_name: str
    streaming: bool
    sent: int
    errors: int
    measured_hz: float
    last_error: str


class Bridge:
    def __init__(self, config: Config, source: DeviceSource | None = None) -> None:
        config.validate()
        self._lock = threading.Lock()
        self._raw = RawInput()
        self._builder = StateBuilder(config.mapper(), config.normalize_config())
        self._config = config
        self._state = NEUTRAL
        self._device_connected = False
        self._device_name = ""
        self._reader = DualSenseReader(
            source or EvdevSource(),
            ReaderCallbacks(self._on_connected, self._on_lost, self._on_events),
        )
        self._sender: UdpSender | None = None
        self._force_neutral = False

    # --- ciclo de vida ---
    def start_capture(self) -> None:
        if not self._reader.is_alive():
            self._reader.start()

    def stop(self) -> None:
        self.stop_stream()
        self._reader.stop()
        if self._reader.is_alive():
            self._reader.join(2)

    def apply_config(self, config: Config) -> None:
        config.validate()
        with self._lock:
            self._config = config
            self._builder = StateBuilder(config.mapper(), config.normalize_config())
            self._state = self._builder.build(self._raw)

    def start_stream(self) -> None:
        if self._sender is not None and self._sender.is_alive():
            return
        cfg = self._config
        cfg.validate(require_host=True)
        self._force_neutral = False
        self._sender = UdpSender(cfg.esp_host, cfg.udp_port, self._current_state, cfg.rate_hz)
        self._sender.start()

    def stop_stream(self) -> None:
        sender, self._sender = self._sender, None
        if sender is None:
            return
        # Alguns pacotes neutros antes de parar: o ESP solta os botões sem esperar o timeout.
        self._force_neutral = True
        time.sleep(3.0 / max(self._config.rate_hz, 1))
        sender.stop()
        sender.join(2)
        self._force_neutral = False

    # --- callbacks do leitor ---
    def _on_connected(self, name: str) -> None:
        with self._lock:
            self._raw.reset()
            self._device_connected, self._device_name = True, name
            self._state = NEUTRAL

    def _on_lost(self) -> None:
        with self._lock:
            self._raw.reset()
            self._device_connected, self._device_name = False, ""
            self._state = NEUTRAL

    def _on_events(self, events: list[Event]) -> None:
        with self._lock:
            self._raw.apply_all(events)
            self._state = self._builder.build(self._raw)

    # --- leitura ---
    def _current_state(self) -> ControllerState:
        if self._force_neutral:
            return NEUTRAL
        with self._lock:
            return self._state

    def snapshot(self) -> BridgeSnapshot:
        sender = self._sender
        with self._lock:
            return BridgeSnapshot(
                state=self._state,
                device_connected=self._device_connected,
                device_name=self._device_name,
                streaming=sender is not None and sender.is_alive(),
                sent=sender.sent if sender else 0,
                errors=sender.errors if sender else 0,
                measured_hz=sender.measured_hz if sender else 0.0,
                last_error=sender.last_error if sender else "",
            )
