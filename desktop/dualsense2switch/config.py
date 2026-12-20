"""Configurações persistentes (JSON em ~/.config/dualsense2switch/config.json)."""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

from .mapping import ButtonMapper, MappingError
from .normalize import NormalizeConfig

DEFAULT_PORT = 4210
DEFAULT_RATE_HZ = 250
DEFAULT_TIMEOUT_MS = 250


class ConfigError(ValueError):
    pass


def default_config_path() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "dualsense2switch" / "config.json"


@dataclass
class Config:
    esp_host: str = ""
    udp_port: int = DEFAULT_PORT
    rate_hz: int = DEFAULT_RATE_HZ
    timeout_ms: int = DEFAULT_TIMEOUT_MS  # sem pacotes por este tempo => receptor solta tudo
    stick_deadzone: float = 0.08
    trigger_threshold: int = 128
    invert_y: bool = True
    key_overrides: dict[str, str] = field(default_factory=dict)

    def validate(self, require_host: bool = False) -> None:
        if require_host and not self.esp_host.strip():
            raise ConfigError("IP/host do ESP32-S3 não configurado")
        if not 1 <= self.udp_port <= 65535:
            raise ConfigError("porta UDP deve estar em 1..65535")
        if not 1 <= self.rate_hz <= 1000:
            raise ConfigError("rate_hz deve estar em 1..1000")
        if not 10 <= self.timeout_ms <= 60000:
            raise ConfigError("timeout_ms deve estar em 10..60000")
        try:
            self.normalize_config()
            ButtonMapper.from_overrides(self.key_overrides)
        except (ValueError, MappingError) as exc:
            raise ConfigError(str(exc)) from exc

    def normalize_config(self) -> NormalizeConfig:
        return NormalizeConfig(self.stick_deadzone, self.invert_y, self.trigger_threshold)

    def mapper(self) -> ButtonMapper:
        return ButtonMapper.from_overrides(self.key_overrides)

    @classmethod
    def load(cls, path: Path | None = None) -> "Config":
        path = path or default_config_path()
        if not path.exists():
            return cls()
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ConfigError(f"não foi possível ler {path}: {exc}") from exc
        if not isinstance(data, dict):
            raise ConfigError(f"{path}: conteúdo inválido")
        known = {f.name for f in fields(cls)}
        cfg = cls(**{k: v for k, v in data.items() if k in known})
        cfg.validate()
        return cfg

    def save(self, path: Path | None = None) -> None:
        self.validate()
        path = path or default_config_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
