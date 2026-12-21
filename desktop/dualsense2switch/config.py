"""Configurações de conexão (JSON em `$XDG_CONFIG_HOME/dualsense2switch/config.json`).

Os campos `stick_deadzone`, `trigger_threshold`, `invert_y` e `key_overrides` são **legados**: o remapeamento
agora vive nos perfis (`mapping/`, `profiles.json`). Continuam aceitos aqui só para ler arquivos antigos e para
o caminho legado `builder.StateBuilder`; o `Bridge` não os usa.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

from .fsutil import atomic_write_text, config_dir
from .mapping.legacy import ButtonMapper, MappingError
from .normalize import NormalizeConfig

DEFAULT_PORT = 4210
DEFAULT_RATE_HZ = 250
DEFAULT_TIMEOUT_MS = 250


class ConfigError(ValueError):
    pass


def default_config_path() -> Path:
    return config_dir() / "config.json"


def _is_int(v: object) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _is_num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


@dataclass
class Config:
    esp_host: str = ""
    udp_port: int = DEFAULT_PORT
    rate_hz: int = DEFAULT_RATE_HZ
    timeout_ms: int = DEFAULT_TIMEOUT_MS  # sem pacotes por este tempo => simulador solta tudo
    # --- legados (ver docstring do módulo) ---
    stick_deadzone: float = 0.08
    trigger_threshold: int = 128
    invert_y: bool = True
    key_overrides: dict[str, str] = field(default_factory=dict)

    def validate(self, require_host: bool = False) -> None:
        if not isinstance(self.esp_host, str):
            raise ConfigError("esp_host deve ser texto")
        for name in ("udp_port", "rate_hz", "timeout_ms", "trigger_threshold"):
            if not _is_int(getattr(self, name)):
                raise ConfigError(f"{name} deve ser um número inteiro")
        if not _is_num(self.stick_deadzone):
            raise ConfigError("stick_deadzone deve ser numérico")
        if not isinstance(self.invert_y, bool):
            raise ConfigError("invert_y deve ser verdadeiro/falso")
        if not isinstance(self.key_overrides, dict):
            raise ConfigError("key_overrides deve ser um objeto")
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
        except (OSError, ValueError) as exc:  # ValueError cobre JSONDecodeError e UnicodeDecodeError
            raise ConfigError(f"não foi possível ler {path}: {exc}") from exc
        if not isinstance(data, dict):
            raise ConfigError(f"{path}: conteúdo inválido")
        known = {f.name for f in fields(cls)}
        cfg = cls(**{k: v for k, v in data.items() if k in known})
        cfg.validate()
        return cfg

    def save(self, path: Path | None = None) -> None:
        self.validate()
        atomic_write_text(path or default_config_path(), json.dumps(asdict(self), indent=2))
