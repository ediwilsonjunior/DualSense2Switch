"""Estado padronizado do controle (independente de DualSense, evdev e rede).

Os botões usam nomes Nintendo. Os bits aqui são o contrato do protocolo UDP
(ver shared/PROTOCOL.md) e NÃO o layout do relatório USB do Switch Pro.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import IntFlag

STICK_MIN = 0
STICK_MAX = 4095
STICK_CENTER = 2048
TRIGGER_MAX = 255


class Button(IntFlag):
    B = 1 << 0
    A = 1 << 1
    Y = 1 << 2
    X = 1 << 3
    L = 1 << 4
    R = 1 << 5
    ZL = 1 << 6
    ZR = 1 << 7
    MINUS = 1 << 8
    PLUS = 1 << 9
    LSTICK = 1 << 10
    RSTICK = 1 << 11
    HOME = 1 << 12
    CAPTURE = 1 << 13
    DPAD_UP = 1 << 14
    DPAD_DOWN = 1 << 15
    DPAD_LEFT = 1 << 16
    DPAD_RIGHT = 1 << 17


ALL_BUTTONS_MASK = (1 << 18) - 1


@dataclass(frozen=True)
class ControllerState:
    """Estado completo. Analógicos em 12 bits (centro 2048); gatilhos 0..255."""

    buttons: int = 0
    lx: int = STICK_CENTER
    ly: int = STICK_CENTER
    rx: int = STICK_CENTER
    ry: int = STICK_CENTER
    l2: int = 0
    r2: int = 0

    def is_valid(self) -> bool:
        sticks_ok = all(STICK_MIN <= v <= STICK_MAX for v in (self.lx, self.ly, self.rx, self.ry))
        triggers_ok = all(0 <= v <= TRIGGER_MAX for v in (self.l2, self.r2))
        return sticks_ok and triggers_ok and (self.buttons & ~ALL_BUTTONS_MASK) == 0

    def pressed(self, button: Button) -> bool:
        return (self.buttons & int(button)) == int(button)

    def pressed_names(self) -> list[str]:
        return [b.name or "" for b in Button if self.buttons & int(b)]


NEUTRAL = ControllerState()
