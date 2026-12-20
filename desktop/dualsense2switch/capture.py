"""Captura do DualSense via evdev.

A lógica de descoberta e reconexão é separada do acesso ao evdev (`EvdevSource`)
para poder ser testada com uma fonte falsa. O pacote `evdev` só é importado
quando `EvdevSource` é usado.
"""
from __future__ import annotations

import select
import threading
from dataclasses import dataclass
from typing import Callable, Iterable, Protocol

from . import evdev_codes as ec
from .rawinput import Event

SONY_VENDOR = 0x054C
DUALSENSE_PRODUCTS = {0x0CE6: "DualSense", 0x0DF2: "DualSense Edge"}


class DeviceNotFound(Exception):
    pass


class DeviceLost(Exception):
    pass


class InputHandle(Protocol):
    name: str

    def initial_events(self) -> list[Event]: ...

    def read(self, timeout: float) -> list[Event]: ...

    def close(self) -> None: ...


class DeviceSource(Protocol):
    def open(self) -> InputHandle: ...


def is_dualsense_candidate(
    vendor: int, product: int, name: str, key_codes: Iterable[int], abs_codes: Iterable[int]
) -> bool:
    """True para o nó principal do gamepad (exclui touchpad e sensores de movimento)."""
    if vendor != SONY_VENDOR or product not in DUALSENSE_PRODUCTS:
        return False
    lowered = name.lower()
    if "touchpad" in lowered or "motion" in lowered:
        return False
    keys, axes = set(key_codes), set(abs_codes)
    return ec.BTN_SOUTH in keys and ec.ABS_X in axes and ec.ABS_RZ in axes


class _EvdevHandle:
    def __init__(self, dev) -> None:  # dev: evdev.InputDevice
        self._dev = dev
        self.name = dev.name

    def initial_events(self) -> list[Event]:
        events: list[Event] = []
        try:
            for code in self._dev.active_keys():
                events.append((ec.EV_KEY, code, 1))
            for code, _info in self._dev.capabilities().get(ec.EV_ABS, []):
                events.append((ec.EV_ABS, code, self._dev.absinfo(code).value))
        except OSError as exc:
            raise DeviceLost(str(exc)) from exc
        return events

    def read(self, timeout: float) -> list[Event]:
        try:
            ready, _, _ = select.select([self._dev.fd], [], [], timeout)
            if not ready:
                return []
            return [(e.type, e.code, e.value) for e in self._dev.read()]
        except BlockingIOError:
            return []
        except (OSError, ValueError) as exc:  # ENODEV ao desconectar, fd fechado
            raise DeviceLost(str(exc)) from exc

    def close(self) -> None:
        try:
            self._dev.close()
        except OSError:
            pass


class EvdevSource:
    """Procura o DualSense em /dev/input. Requer o pacote `evdev` e acesso ao grupo `input`."""

    def open(self) -> InputHandle:
        try:
            import evdev  # importação tardia
        except ImportError as exc:
            raise DeviceNotFound("pacote 'evdev' não instalado (pip install evdev)") from exc

        found = None
        for path in evdev.list_devices():
            try:
                dev = evdev.InputDevice(path)
            except OSError:
                continue  # sem permissão ou nó removido
            caps = dev.capabilities()
            keys = caps.get(ec.EV_KEY, [])
            axes = [c for c, _ in caps.get(ec.EV_ABS, [])]
            if is_dualsense_candidate(dev.info.vendor, dev.info.product, dev.name, keys, axes):
                found = dev
                break
            dev.close()
        if found is None:
            raise DeviceNotFound("DualSense não encontrado (verifique USB e permissões em /dev/input)")
        return _EvdevHandle(found)


@dataclass
class ReaderCallbacks:
    on_connected: Callable[[str], None]
    on_lost: Callable[[], None]
    on_events: Callable[[list[Event]], None]


class DualSenseReader(threading.Thread):
    """Thread que mantém a conexão com o DualSense e entrega eventos brutos."""

    def __init__(
        self,
        source: DeviceSource,
        callbacks: ReaderCallbacks,
        retry_seconds: float = 1.0,
        poll_seconds: float = 0.1,
    ) -> None:
        super().__init__(name="dualsense-reader", daemon=True)
        self._source = source
        self._cb = callbacks
        self._retry = retry_seconds
        self._poll = poll_seconds
        self._stop_evt = threading.Event()

    def stop(self) -> None:
        self._stop_evt.set()

    def run(self) -> None:
        while not self._stop_evt.is_set():
            try:
                handle = self._source.open()
            except DeviceNotFound:
                self._stop_evt.wait(self._retry)
                continue
            try:
                self._cb.on_connected(handle.name)
                self._cb.on_events(handle.initial_events())
                while not self._stop_evt.is_set():
                    events = handle.read(self._poll)
                    if events:
                        self._cb.on_events(events)
            except DeviceLost:
                pass
            finally:
                handle.close()
                self._cb.on_lost()
            self._stop_evt.wait(self._retry)
