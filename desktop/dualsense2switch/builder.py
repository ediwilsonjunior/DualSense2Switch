"""Combina RawInput + normalização + mapeamento em um ControllerState."""
from __future__ import annotations

from . import evdev_codes as ec
from .mapping import ButtonMapper
from .normalize import NormalizeConfig, stick_axis, trigger_value
from .rawinput import RawInput
from .state import STICK_CENTER, Button, ControllerState

_RAW_STICK_CENTER = 128


class StateBuilder:
    def __init__(self, mapper: ButtonMapper | None = None, norm: NormalizeConfig | None = None) -> None:
        self.mapper = mapper or ButtonMapper()
        self.norm = norm or NormalizeConfig()

    def build(self, raw: RawInput) -> ControllerState:
        pressed = {code for code, v in raw.keys.items() if v}
        buttons = self.mapper.map_keys(pressed)
        buttons |= self.mapper.dpad_bits(raw.axis(ec.ABS_HAT0X, 0), raw.axis(ec.ABS_HAT0Y, 0))

        l2 = trigger_value(raw.axis(ec.ABS_Z, 0))
        r2 = trigger_value(raw.axis(ec.ABS_RZ, 0))
        if l2 >= self.norm.trigger_threshold:
            buttons |= int(Button.ZL)
        if r2 >= self.norm.trigger_threshold:
            buttons |= int(Button.ZR)

        dz, inv = self.norm.stick_deadzone, self.norm.invert_y
        return ControllerState(
            buttons=buttons,
            lx=stick_axis(raw.axis(ec.ABS_X, _RAW_STICK_CENTER), dz),
            ly=stick_axis(raw.axis(ec.ABS_Y, _RAW_STICK_CENTER), dz, inv),
            rx=stick_axis(raw.axis(ec.ABS_RX, _RAW_STICK_CENTER), dz),
            ry=stick_axis(raw.axis(ec.ABS_RY, _RAW_STICK_CENTER), dz, inv),
            l2=l2,
            r2=r2,
        )


__all__ = ["StateBuilder", "STICK_CENTER"]
