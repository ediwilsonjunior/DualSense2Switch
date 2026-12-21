"""Modelo de perfil de remapeamento e (des)serialização JSON. Sem I/O de arquivo e sem Qt."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping, Optional

from ..sources import DESTINATIONS, Source
from ..state import Button

DEFAULT_PROFILE_NAME = "Padrão"
SCHEMA_VERSION = 1

# Perfil padrão = comportamento original do projeto (layout posicional do Pro Controller).
DEFAULT_MAPPING: dict[Source, Button] = {
    Source.CROSS: Button.B, Source.CIRCLE: Button.A, Source.TRIANGLE: Button.X, Source.SQUARE: Button.Y,
    Source.L1: Button.L, Source.R1: Button.R, Source.L2: Button.ZL, Source.R2: Button.ZR,
    Source.L3: Button.LSTICK, Source.R3: Button.RSTICK,
    Source.OPTIONS: Button.PLUS, Source.CREATE: Button.MINUS, Source.PS: Button.HOME,
    Source.DPAD_UP: Button.DPAD_UP, Source.DPAD_DOWN: Button.DPAD_DOWN,
    Source.DPAD_LEFT: Button.DPAD_LEFT, Source.DPAD_RIGHT: Button.DPAD_RIGHT,
}

DEFAULT_DEADZONE = 0.08
DEFAULT_TRIGGER_THRESHOLD = 128


class ProfileError(ValueError):
    """Perfil inválido ou operação não permitida (mensagem em português, própria para exibir ao usuário)."""


@dataclass
class StickConfig:
    """Ajustes de um analógico **físico** (valem para ele mesmo quando os analógicos são trocados)."""

    deadzone: float = DEFAULT_DEADZONE
    invert_x: bool = False
    invert_y: bool = False  # em relação à orientação correta (cima = cima); padrão: sem inversão

    def copy(self) -> "StickConfig":
        return StickConfig(self.deadzone, self.invert_x, self.invert_y)


@dataclass
class Profile:
    name: str
    mapping: dict[Source, Optional[Button]] = field(default_factory=dict)  # origem -> destino (None = desligada)
    left: StickConfig = field(default_factory=StickConfig)
    right: StickConfig = field(default_factory=StickConfig)
    swap_sticks: bool = False
    trigger_threshold: int = DEFAULT_TRIGGER_THRESHOLD  # L2/R2 analógico >= limiar => origem ativa (1..255)

    def copy(self, name: str | None = None) -> "Profile":
        return Profile(
            name=self.name if name is None else name,
            mapping=dict(self.mapping),
            left=self.left.copy(),
            right=self.right.copy(),
            swap_sticks=self.swap_sticks,
            trigger_threshold=self.trigger_threshold,
        )

    def reset_mapping(self) -> None:
        self.mapping = {s: DEFAULT_MAPPING.get(s) for s in Source}
        self.trigger_threshold = DEFAULT_TRIGGER_THRESHOLD

    def reset_sticks(self) -> None:
        self.left, self.right, self.swap_sticks = StickConfig(), StickConfig(), False

    def destination(self, source: Source) -> Optional[Button]:
        return self.mapping.get(source)

    # ---------- JSON ----------
    def to_dict(self) -> dict[str, Any]:
        def dest_name(s: Source) -> Optional[str]:
            dest = self.mapping.get(s)
            return dest.name if dest is not None else None

        return {
            "name": self.name,
            "mapping": {s.value: dest_name(s) for s in Source},
            "sticks": {
                "swap": self.swap_sticks,
                "left": _stick_to_dict(self.left),
                "right": _stick_to_dict(self.right),
            },
            "trigger_threshold": self.trigger_threshold,
        }

    @classmethod
    def from_dict(cls, data: Any) -> "Profile":
        """Estrito: chaves desconhecidas, tipos errados ou valores inexistentes levantam ProfileError."""
        if not isinstance(data, dict):
            raise ProfileError("perfil inválido: esperado um objeto")
        _only_keys(data, {"name", "mapping", "sticks", "trigger_threshold"}, "perfil")
        name = data.get("name")
        if not isinstance(name, str):
            raise ProfileError("perfil sem nome")

        raw_map = data.get("mapping", {})
        if not isinstance(raw_map, dict):
            raise ProfileError(f"{name}: 'mapping' deve ser um objeto")
        sources = {s.value: s for s in Source}
        dests = {b.name: b for b in DESTINATIONS}
        mapping: dict[Source, Optional[Button]] = {s: None for s in Source}
        for key, val in raw_map.items():
            if key not in sources:
                raise ProfileError(f"{name}: origem desconhecida {key!r}")
            if val is None:
                continue
            if not isinstance(val, str) or val not in dests:
                raise ProfileError(f"{name}: destino desconhecido {val!r} para {key}")
            mapping[sources[key]] = dests[val]

        sticks = data.get("sticks", {})
        if not isinstance(sticks, dict):
            raise ProfileError(f"{name}: 'sticks' deve ser um objeto")
        _only_keys(sticks, {"swap", "left", "right"}, f"{name}/sticks")
        swap = sticks.get("swap", False)
        threshold = data.get("trigger_threshold", DEFAULT_TRIGGER_THRESHOLD)
        if not isinstance(swap, bool):
            raise ProfileError(f"{name}: 'swap' deve ser verdadeiro/falso")
        if not isinstance(threshold, int) or isinstance(threshold, bool):
            raise ProfileError(f"{name}: 'trigger_threshold' deve ser inteiro")
        return cls(
            name=name,
            mapping=mapping,
            left=_stick_from_dict(sticks.get("left", {}), f"{name}/left"),
            right=_stick_from_dict(sticks.get("right", {}), f"{name}/right"),
            swap_sticks=swap,
            trigger_threshold=threshold,
        )


def default_profile(name: str = DEFAULT_PROFILE_NAME) -> Profile:
    p = Profile(name=name)
    p.reset_mapping()
    return p


def _only_keys(data: Mapping[str, Any], allowed: set[str], where: str) -> None:
    extra = set(data) - allowed
    if extra:
        raise ProfileError(f"{where}: chave(s) desconhecida(s): {', '.join(sorted(map(str, extra)))}")


def _stick_to_dict(s: StickConfig) -> dict[str, Any]:
    return {"deadzone": s.deadzone, "invert_x": s.invert_x, "invert_y": s.invert_y}


def _stick_from_dict(data: Any, where: str) -> StickConfig:
    if not isinstance(data, dict):
        raise ProfileError(f"{where}: esperado um objeto")
    _only_keys(data, {"deadzone", "invert_x", "invert_y"}, where)
    dz = data.get("deadzone", DEFAULT_DEADZONE)
    ix, iy = data.get("invert_x", False), data.get("invert_y", False)
    if isinstance(dz, bool) or not isinstance(dz, (int, float)):
        raise ProfileError(f"{where}: 'deadzone' deve ser numérico")
    if not isinstance(ix, bool) or not isinstance(iy, bool):
        raise ProfileError(f"{where}: inversões devem ser verdadeiro/falso")
    return StickConfig(float(dz), ix, iy)
