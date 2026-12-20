"""Receptor UDP simulado (substitui o ESP32-S3 no Linux).

Uso: python -m dualsense2switch simulate --port 4210 --timeout-ms 250
"""
from __future__ import annotations

import socket
import threading
import time
from typing import Callable

from .receiver import PacketReceiver
from .state import ControllerState


class Simulator(threading.Thread):
    def __init__(self, port: int = 4210, timeout_ms: int = 250, host: str = "0.0.0.0") -> None:
        super().__init__(name="simulator", daemon=True)
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._sock.settimeout(0.02)
        self._sock.bind((host, port))
        self.port = self._sock.getsockname()[1]
        self._lock = threading.Lock()
        self._rx = PacketReceiver(timeout_ms / 1000.0)
        self._stop_evt = threading.Event()

    def stop(self) -> None:
        self._stop_evt.set()

    def run(self) -> None:
        try:
            while not self._stop_evt.is_set():
                try:
                    data, _addr = self._sock.recvfrom(2048)
                except socket.timeout:
                    with self._lock:
                        self._rx.check_timeout(time.monotonic())
                    continue
                except OSError:
                    break
                with self._lock:
                    self._rx.feed(data, time.monotonic())
        finally:
            self._sock.close()

    def snapshot(self) -> tuple[ControllerState, bool, dict]:
        with self._lock:
            now = time.monotonic()
            st = self._rx.state(now)
            s = self._rx.stats
            info = {
                "received": s.received, "invalid": dict(s.invalid), "out_of_order": s.out_of_order,
                "lost": s.lost, "timeouts": s.timeouts, "reconnects": s.reconnects,
                "last_seq": self._rx.last_seq,
            }
            return st, self._rx.connected, info


def format_state(state: ControllerState, connected: bool, info: dict) -> str:
    names = ",".join(state.pressed_names()) or "-"
    return (
        f"{'CONECTADO' if connected else 'SEM SINAL '} seq={info['last_seq']} "
        f"rx={info['received']} perdidos={info['lost']} invalidos={sum(info['invalid'].values())} "
        f"| L=({state.lx},{state.ly}) R=({state.rx},{state.ry}) L2={state.l2} R2={state.r2} | {names}"
    )


def run_cli(port: int, timeout_ms: int, interval: float = 0.1, out: Callable[[str], None] = print) -> None:
    sim = Simulator(port, timeout_ms)
    sim.start()
    out(f"Simulador ouvindo UDP :{sim.port} (timeout {timeout_ms} ms). Ctrl+C para sair.")
    try:
        while True:
            out(format_state(*sim.snapshot()))
            time.sleep(interval)
    except KeyboardInterrupt:
        pass
    finally:
        sim.stop()
        sim.join(1)
