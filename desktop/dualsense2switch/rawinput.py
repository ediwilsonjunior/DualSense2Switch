"""Armazena o último valor bruto de cada tecla/eixo evdev. Sem I/O."""
from __future__ import annotations

from typing import Iterable, Tuple

from .evdev_codes import EV_ABS, EV_KEY, EV_SYN, SYN_DROPPED

Event = Tuple[int, int, int]  # (type, code, value)

# Evento sintético: descarta o estado acumulado (usado após SYN_DROPPED, antes de reenviar o estado atual).
RESET_EVENT: Event = (EV_SYN, SYN_DROPPED, 0)


class RawInput:
    def __init__(self) -> None:
        self.keys: dict[int, int] = {}
        self.axes: dict[int, int] = {}

    def apply(self, etype: int, code: int, value: int) -> None:
        if etype == EV_KEY:
            # value 2 = auto-repeat: continua pressionado
            self.keys[code] = 0 if value == 0 else 1
        elif etype == EV_ABS:
            self.axes[code] = value
        elif etype == EV_SYN and code == SYN_DROPPED:
            self.reset()

    def apply_all(self, events: Iterable[Event]) -> None:
        for etype, code, value in events:
            self.apply(etype, code, value)

    def reset(self) -> None:
        self.keys.clear()
        self.axes.clear()

    def key(self, code: int) -> bool:
        return self.keys.get(code, 0) != 0

    def axis(self, code: int, default: int) -> int:
        return self.axes.get(code, default)
