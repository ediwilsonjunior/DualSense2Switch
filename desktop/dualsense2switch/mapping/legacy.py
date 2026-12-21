"""Mapeamento legado: código evdev -> botão lógico (camada única).

Mantido por compatibilidade (testes anteriores, `builder.StateBuilder`) e como oráculo de regressão do perfil
padrão. O remapeamento configurável pelo usuário está em `mapper.py`/`profiles.py`.

Padrão posicional: Cruz (sul) = B, Círculo (leste) = A, Triângulo (norte) = X, Quadrado (oeste) = Y.
"""
from __future__ import annotations

from typing import Mapping

from .. import evdev_codes as ec
from ..state import Button

DEFAULT_KEY_MAP: dict[int, Button] = {
    ec.BTN_SOUTH: Button.B,
    ec.BTN_EAST: Button.A,
    ec.BTN_NORTH: Button.X,
    ec.BTN_WEST: Button.Y,
    ec.BTN_TL: Button.L,
    ec.BTN_TR: Button.R,
    ec.BTN_TL2: Button.ZL,
    ec.BTN_TR2: Button.ZR,
    ec.BTN_SELECT: Button.MINUS,  # Create
    ec.BTN_START: Button.PLUS,  # Options
    ec.BTN_MODE: Button.HOME,  # PS
    ec.BTN_THUMBL: Button.LSTICK,
    ec.BTN_THUMBR: Button.RSTICK,
}


class MappingError(ValueError):
    pass


class ButtonMapper:
    def __init__(self, key_map: Mapping[int, Button] | None = None) -> None:
        self.key_map: dict[int, Button] = dict(DEFAULT_KEY_MAP if key_map is None else key_map)

    @classmethod
    def from_overrides(cls, overrides: Mapping[str, str]) -> "ButtonMapper":
        """overrides: {"304": "A"} troca o botão do código evdev; "" ou "NONE" remove."""
        key_map = dict(DEFAULT_KEY_MAP)
        for code_text, name in overrides.items():
            try:
                code = int(code_text, 0)
            except ValueError as exc:
                raise MappingError(f"código evdev inválido: {code_text!r}") from exc
            if name in ("", "NONE"):
                key_map.pop(code, None)
                continue
            try:
                key_map[code] = Button[name.upper()]
            except KeyError as exc:
                raise MappingError(f"botão desconhecido: {name!r}") from exc
        return cls(key_map)

    def map_keys(self, pressed_codes: set[int]) -> int:
        bits = 0
        for code, button in self.key_map.items():
            if code in pressed_codes:
                bits |= int(button)
        return bits

    @staticmethod
    def dpad_bits(hat_x: int, hat_y: int) -> int:
        bits = 0
        if hat_x < 0:
            bits |= int(Button.DPAD_LEFT)
        elif hat_x > 0:
            bits |= int(Button.DPAD_RIGHT)
        if hat_y < 0:
            bits |= int(Button.DPAD_UP)
        elif hat_y > 0:
            bits |= int(Button.DPAD_DOWN)
        return bits
