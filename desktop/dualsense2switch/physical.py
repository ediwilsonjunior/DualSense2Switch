"""Estado físico normalizado do DualSense (antes do remapeamento)."""
from __future__ import annotations

from dataclasses import dataclass

from . import evdev_codes as ec
from .normalize import normalized, trigger_value
from .rawinput import RawInput
from .sources import EVDEV_KEY_TO_SOURCE, Source

_RAW_STICK_CENTER = 128


@dataclass(frozen=True)
class PhysicalState:
    """`pressed`: origens digitais ativas (L2/R2 só pela tecla; o limiar é aplicado pelo perfil).
    Analógicos em -1..1 com **Y positivo para cima**; sem zona morta nem inversão."""

    pressed: frozenset[Source] = frozenset()
    l2: int = 0
    r2: int = 0
    lx: float = 0.0
    ly: float = 0.0
    rx: float = 0.0
    ry: float = 0.0


def read_physical(raw: RawInput) -> PhysicalState:
    pressed = {src for code, src in EVDEV_KEY_TO_SOURCE.items() if raw.key(code)}
    hx, hy = raw.axis(ec.ABS_HAT0X, 0), raw.axis(ec.ABS_HAT0Y, 0)
    if hx < 0:
        pressed.add(Source.DPAD_LEFT)
    elif hx > 0:
        pressed.add(Source.DPAD_RIGHT)
    if hy < 0:
        pressed.add(Source.DPAD_UP)
    elif hy > 0:
        pressed.add(Source.DPAD_DOWN)
    return PhysicalState(
        pressed=frozenset(pressed),
        l2=trigger_value(raw.axis(ec.ABS_Z, 0)),
        r2=trigger_value(raw.axis(ec.ABS_RZ, 0)),
        lx=normalized(raw.axis(ec.ABS_X, _RAW_STICK_CENTER)),
        ly=-normalized(raw.axis(ec.ABS_Y, _RAW_STICK_CENTER)),
        rx=normalized(raw.axis(ec.ABS_RX, _RAW_STICK_CENTER)),
        ry=-normalized(raw.axis(ec.ABS_RY, _RAW_STICK_CENTER)),
    )
