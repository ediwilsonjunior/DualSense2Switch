"""Normalização de analógicos e gatilhos do DualSense (bruto 0..255) para o estado padrão."""
from __future__ import annotations

from dataclasses import dataclass

from .state import STICK_CENTER, STICK_MAX, STICK_MIN, TRIGGER_MAX

RAW_CENTER = 127.5
_STICK_SPAN = 2047  # 2048 +/- 2047 -> 1..4095


@dataclass(frozen=True)
class NormalizeConfig:
    stick_deadzone: float = 0.08  # fração 0..0.5 (zona morta axial)
    invert_y: bool = True  # evdev: Y cresce para baixo; Switch: Y cresce para cima
    trigger_threshold: int = 128  # L2/R2 analógico >= valor => ZL/ZR digital

    def __post_init__(self) -> None:
        if not 0.0 <= self.stick_deadzone < 0.5:
            raise ValueError("stick_deadzone deve estar em [0, 0.5)")
        if not 0 <= self.trigger_threshold <= TRIGGER_MAX:
            raise ValueError("trigger_threshold deve estar em 0..255")


def normalized(raw: int) -> float:
    """Eixo bruto 0..255 -> -1.0..1.0 (valores fora da faixa são limitados)."""
    return (min(max(raw, 0), 255) - RAW_CENTER) / RAW_CENTER


def axis_to_12bit(value: float, deadzone: float) -> int:
    """Eixo normalizado (-1..1) -> 12 bits (centro 2048) com zona morta axial reescalada."""
    mag = abs(value)
    if mag <= deadzone:
        return STICK_CENTER
    scaled = (mag - deadzone) / (1.0 - deadzone)
    n = scaled if value > 0 else -scaled
    return min(max(round(STICK_CENTER + n * _STICK_SPAN), STICK_MIN), STICK_MAX)


def stick_axis(raw: int, deadzone: float, invert: bool = False) -> int:
    """Converte um eixo bruto 0..255 para 12 bits (centro 2048) com zona morta."""
    n = normalized(raw)
    return axis_to_12bit(-n if invert else n, deadzone)


def trigger_value(raw: int) -> int:
    return min(max(raw, 0), TRIGGER_MAX)
