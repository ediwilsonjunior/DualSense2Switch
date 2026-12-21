"""Controles físicos do DualSense (origens do remapeamento) e rótulos de exibição."""
from __future__ import annotations

from enum import Enum

from . import evdev_codes as ec
from .state import Button


class Source(Enum):
    """Origem: botão do DualSense. O valor é o nome estável gravado no JSON dos perfis."""

    CROSS = "CROSS"
    CIRCLE = "CIRCLE"
    SQUARE = "SQUARE"
    TRIANGLE = "TRIANGLE"
    L1 = "L1"
    R1 = "R1"
    L2 = "L2"  # gatilho analógico: ativo acima do limiar do perfil
    R2 = "R2"
    L3 = "L3"
    R3 = "R3"
    OPTIONS = "OPTIONS"
    CREATE = "CREATE"
    PS = "PS"
    DPAD_UP = "DPAD_UP"
    DPAD_DOWN = "DPAD_DOWN"
    DPAD_LEFT = "DPAD_LEFT"
    DPAD_RIGHT = "DPAD_RIGHT"


# Tabela fixa de hardware (driver hid-playstation do kernel): tecla evdev -> origem.
EVDEV_KEY_TO_SOURCE: dict[int, Source] = {
    ec.BTN_SOUTH: Source.CROSS,
    ec.BTN_EAST: Source.CIRCLE,
    ec.BTN_NORTH: Source.TRIANGLE,
    ec.BTN_WEST: Source.SQUARE,
    ec.BTN_TL: Source.L1,
    ec.BTN_TR: Source.R1,
    ec.BTN_TL2: Source.L2,
    ec.BTN_TR2: Source.R2,
    ec.BTN_THUMBL: Source.L3,
    ec.BTN_THUMBR: Source.R3,
    ec.BTN_START: Source.OPTIONS,
    ec.BTN_SELECT: Source.CREATE,
    ec.BTN_MODE: Source.PS,
}

# Destinos selecionáveis (botões do Switch). A ordem é a exibida na interface.
DESTINATIONS: tuple[Button, ...] = (
    Button.A, Button.B, Button.X, Button.Y,
    Button.L, Button.R, Button.ZL, Button.ZR,
    Button.LSTICK, Button.RSTICK,
    Button.PLUS, Button.MINUS, Button.HOME, Button.CAPTURE,
    Button.DPAD_UP, Button.DPAD_DOWN, Button.DPAD_LEFT, Button.DPAD_RIGHT,
)

SOURCE_LABELS: dict[Source, str] = {
    Source.CROSS: "Cross", Source.CIRCLE: "Circle", Source.SQUARE: "Square", Source.TRIANGLE: "Triangle",
    Source.L1: "L1", Source.R1: "R1", Source.L2: "L2", Source.R2: "R2", Source.L3: "L3", Source.R3: "R3",
    Source.OPTIONS: "Options", Source.CREATE: "Create", Source.PS: "PS",
    Source.DPAD_UP: "Direcional ↑", Source.DPAD_DOWN: "Direcional ↓",
    Source.DPAD_LEFT: "Direcional ←", Source.DPAD_RIGHT: "Direcional →",
}

DEST_LABELS: dict[Button, str] = {
    Button.A: "A", Button.B: "B", Button.X: "X", Button.Y: "Y", Button.L: "L", Button.R: "R",
    Button.ZL: "ZL", Button.ZR: "ZR", Button.LSTICK: "L3", Button.RSTICK: "R3",
    Button.PLUS: "Plus", Button.MINUS: "Minus", Button.HOME: "Home", Button.CAPTURE: "Capture",
    Button.DPAD_UP: "D-pad ↑", Button.DPAD_DOWN: "D-pad ↓",
    Button.DPAD_LEFT: "D-pad ←", Button.DPAD_RIGHT: "D-pad →",
}
