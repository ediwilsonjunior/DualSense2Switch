"""Emissor UDP em taxa fixa (padrão 250 Hz): envia sempre o estado completo."""
from __future__ import annotations

import socket
import threading
import time
from typing import Callable

from .protocol import encode
from .state import ControllerState


class NetError(Exception):
    pass


class UdpSender(threading.Thread):
    def __init__(
        self,
        host: str,
        port: int,
        get_state: Callable[[], ControllerState],
        rate_hz: int = 250,
    ) -> None:
        super().__init__(name="udp-sender", daemon=True)
        if rate_hz < 1:
            raise NetError("rate_hz inválido")
        try:
            infos = socket.getaddrinfo(host, port, socket.AF_INET, socket.SOCK_DGRAM)
        except socket.gaierror as exc:
            raise NetError(f"host inválido {host!r}: {exc}") from exc
        self._addr = infos[0][4]
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        # Socket "conectado": o kernel passa a reportar ICMP (porta fechada / host inalcançável) como erro de envio.
        # UDP não tem confirmação: ausência de erro NÃO prova que o ESP32-S3 está recebendo.
        try:
            self._sock.connect(self._addr)
        except OSError as exc:
            self._sock.close()
            raise NetError(f"não foi possível usar {host}:{port}: {exc}") from exc
        self._get_state = get_state
        self._period = 1.0 / rate_hz
        self._stop_evt = threading.Event()
        # seq inicial baseado no relógio: após reinício do app, tende a ser maior que o anterior.
        self._seq = int(time.time() * 1000) & 0xFFFFFFFF
        self.sent = 0
        self.errors = 0
        self.last_error = ""
        self.measured_hz = 0.0

    def stop(self) -> None:
        self._stop_evt.set()

    def close(self) -> None:
        """Libera o socket de um emissor que nunca foi iniciado."""
        self._stop_evt.set()
        self._sock.close()

    def run(self) -> None:
        next_t = time.perf_counter()
        win_start, win_count = next_t, 0
        try:
            while not self._stop_evt.is_set():
                packet = encode(self._seq, self._get_state())
                try:
                    self._sock.send(packet)
                    self.sent += 1
                    win_count += 1
                except OSError as exc:  # rede indisponível: continua tentando
                    self.errors += 1
                    self.last_error = str(exc)
                self._seq = (self._seq + 1) & 0xFFFFFFFF

                next_t += self._period
                now = time.perf_counter()
                if now - win_start >= 1.0:
                    self.measured_hz = win_count / (now - win_start)
                    win_start, win_count = now, 0
                delay = next_t - now
                if delay > 0:
                    self._stop_evt.wait(delay)
                elif delay < -5 * self._period:
                    next_t = now  # atrasado demais: ressincroniza
        finally:
            self._sock.close()
