"""Lógica de recepção (validação, ordem, timeout, reconexão), sem sockets e com tempo injetado.

Espelha a regra implementada em firmware/lib/ds2s_core (state + protocol).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .protocol import ProtocolError, decode, seq_diff
from .state import NEUTRAL, ControllerState


@dataclass
class ReceiverStats:
    received: int = 0
    invalid: dict[str, int] = field(default_factory=dict)
    out_of_order: int = 0
    lost: int = 0
    timeouts: int = 0
    reconnects: int = 0


class PacketReceiver:
    def __init__(self, timeout_s: float = 0.25) -> None:
        self.timeout_s = timeout_s
        self.stats = ReceiverStats()
        self.connected = False
        self._ever_connected = False
        self._last_seq = 0
        self._last_rx = 0.0
        self._state: ControllerState = NEUTRAL

    def feed(self, data: bytes, now: float) -> bool:
        """Processa um datagrama. Retorna True se o estado foi atualizado."""
        self.check_timeout(now)
        try:
            pkt = decode(data)
        except ProtocolError as exc:
            self.stats.invalid[exc.reason] = self.stats.invalid.get(exc.reason, 0) + 1
            return False
        if self.connected:
            diff = seq_diff(pkt.seq, self._last_seq)
            if diff <= 0:
                self.stats.out_of_order += 1
                return False
            self.stats.lost += diff - 1
        else:
            # Primeiro pacote ou volta após timeout: aceita qualquer seq (remetente pode ter reiniciado).
            if self._ever_connected:
                self.stats.reconnects += 1
            self.connected = True
            self._ever_connected = True
        self._last_seq = pkt.seq
        self._last_rx = now
        self._state = pkt.state
        self.stats.received += 1
        return True

    def check_timeout(self, now: float) -> bool:
        """Se estourou o timeout, solta tudo (estado neutro). Retorna True se acabou de expirar."""
        if self.connected and (now - self._last_rx) > self.timeout_s:
            self.connected = False
            self._state = NEUTRAL
            self.stats.timeouts += 1
            return True
        return False

    def state(self, now: float) -> ControllerState:
        self.check_timeout(now)
        return self._state if self.connected else NEUTRAL

    @property
    def last_seq(self) -> int:
        return self._last_seq
