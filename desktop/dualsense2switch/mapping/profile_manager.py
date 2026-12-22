"""Gerenciador de perfis: criar, renomear, excluir, alternar, editar e persistir em JSON.

Arquivo: `$XDG_CONFIG_HOME/dualsense2switch/profiles.json` (padrão `~/.config/dualsense2switch/`).
O perfil padrão ("Padrão") é embutido: sempre existe, não é gravado no arquivo e é somente leitura.
Sem Qt: a interface apenas chama estes métodos.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Callable, Optional

from ..fsutil import atomic_write_text, config_dir
from ..sources import Source
from ..state import Button
from .profiles import DEFAULT_PROFILE_NAME, SCHEMA_VERSION, Profile, ProfileError, StickConfig, default_profile
from .validation import require_valid, validate_name, validate_profile, Issue


def default_profiles_path() -> Path:
    return config_dir() / "profiles.json"


class ProfileManager:
    def __init__(self, path: Path | None = None, autosave: bool = True) -> None:
        self.path = path or default_profiles_path()
        self.autosave = autosave
        self._builtin = default_profile()
        self._custom: dict[str, Profile] = {}
        self._active = DEFAULT_PROFILE_NAME
        self._listeners: list[Callable[[Profile], None]] = []
        self.load_warnings: list[str] = []
        self.save_error: str = ""
        self.load()

    # ---------- consulta ----------
    @property
    def builtin_name(self) -> str:
        return DEFAULT_PROFILE_NAME

    def names(self) -> list[str]:
        return [DEFAULT_PROFILE_NAME, *self._custom]

    @property
    def active_name(self) -> str:
        return self._active

    @property
    def active(self) -> Profile:
        """Cópia do perfil ativo (editar a cópia não altera o gerenciador; use os métodos set_*)."""
        return self._get(self._active).copy()

    def get(self, name: str) -> Profile:
        return self._get(name).copy()

    def is_builtin(self, name: str | None = None) -> bool:
        return (self._active if name is None else name) == DEFAULT_PROFILE_NAME

    def issues(self) -> list[Issue]:
        return validate_profile(self._get(self._active))

    def on_change(self, callback: Callable[[Profile], None]) -> None:
        """Chamado (com cópia do perfil ativo) a cada troca ou edição do perfil ativo."""
        self._listeners.append(callback)

    # ---------- perfis ----------
    def set_active(self, name: str) -> None:
        self._get(name)
        self._active = name
        self._changed()

    def create(self, name: str, copy_from: str | None = None, activate: bool = True) -> Profile:
        clean = self._free_name(name)
        base = self._get(copy_from) if copy_from is not None else self._builtin
        profile = base.copy(clean)
        require_valid(profile)
        self._custom[clean] = profile
        if activate:
            self._active = clean
        self._changed(notify=activate)
        return profile.copy()

    def rename(self, old: str, new: str) -> None:
        self._require_custom(old)
        clean = validate_name(new)
        if clean == old:
            return
        clean = self._free_name(clean)
        renamed: dict[str, Profile] = {}
        for key, prof in self._custom.items():  # preserva a ordem
            if key == old:
                prof.name = clean
                renamed[clean] = prof
            else:
                renamed[key] = prof
        self._custom = renamed
        was_active = self._active == old
        if was_active:
            self._active = clean
        self._changed(notify=was_active)  # só o nome mudou; o Bridge não trava botões por isso

    def delete(self, name: str) -> None:
        self._require_custom(name)
        del self._custom[name]
        was_active = self._active == name
        if was_active:
            self._active = DEFAULT_PROFILE_NAME
        self._changed(notify=was_active)

    # ---------- edição do perfil ativo ----------
    def set_mapping(self, source: Source, dest: Optional[Button]) -> None:
        self._edit(lambda p: p.mapping.__setitem__(source, dest))

    def set_swap(self, swap: bool) -> None:
        self._edit(lambda p: setattr(p, "swap_sticks", swap))

    def set_stick(self, which: str, *, deadzone: float | None = None, invert_x: bool | None = None,
                  invert_y: bool | None = None) -> None:
        if which not in ("left", "right"):
            raise ProfileError("Analógico deve ser 'left' ou 'right'.")

        def apply(p: Profile) -> None:
            stick: StickConfig = getattr(p, which)
            if deadzone is not None:
                stick.deadzone = deadzone
            if invert_x is not None:
                stick.invert_x = invert_x
            if invert_y is not None:
                stick.invert_y = invert_y

        self._edit(apply)

    def set_trigger_threshold(self, value: int) -> None:
        self._edit(lambda p: setattr(p, "trigger_threshold", value))

    def reset_mapping(self) -> None:
        """Restaura botões e limiar do perfil ativo ao mapeamento padrão (analógicos ficam como estão)."""
        self._edit(lambda p: p.reset_mapping())

    def reset_sticks(self) -> None:
        """Restaura zona morta, inversões e troca dos analógicos ao padrão."""
        self._edit(lambda p: p.reset_sticks())

    def reset_all(self) -> None:
        def both(p: Profile) -> None:
            p.reset_mapping()
            p.reset_sticks()

        self._edit(both)

    # ---------- persistência ----------
    def save(self) -> None:
        data = {
            "version": SCHEMA_VERSION,
            "active": self._active,
            "profiles": [p.to_dict() for p in self._custom.values()],
        }
        atomic_write_text(self.path, json.dumps(data, indent=2, ensure_ascii=False))

    def load(self) -> None:
        """Carrega o arquivo. Nunca levanta: problemas viram avisos em `load_warnings`; perfis ruins são ignorados."""
        self._custom = {}
        self._active = DEFAULT_PROFILE_NAME
        self.load_warnings = []
        if not self.path.exists():
            return
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or not isinstance(data.get("profiles", []), list):
                raise ValueError("estrutura inesperada")
        except (OSError, ValueError) as exc:
            self._quarantine(exc)
            return
        if data.get("version", SCHEMA_VERSION) != SCHEMA_VERSION:
            self.load_warnings.append(f"Versão de perfis desconhecida ({data.get('version')!r}); tentando ler mesmo assim.")
        for i, raw in enumerate(data.get("profiles", [])):
            try:
                prof = Profile.from_dict(raw)
                prof.name = validate_name(prof.name)
                require_valid(prof)
                if prof.name == DEFAULT_PROFILE_NAME:
                    raise ProfileError(f"o nome {DEFAULT_PROFILE_NAME!r} é reservado")
                if prof.name in self._custom:
                    raise ProfileError(f"nome duplicado {prof.name!r}")
            except ProfileError as exc:
                self.load_warnings.append(f"Perfil #{i + 1} ignorado: {exc}")
                continue
            self._custom[prof.name] = prof
        active = data.get("active", DEFAULT_PROFILE_NAME)
        if isinstance(active, str) and (active == DEFAULT_PROFILE_NAME or active in self._custom):
            self._active = active
        elif active != DEFAULT_PROFILE_NAME:
            self.load_warnings.append(f"Perfil ativo {active!r} não existe; usando {DEFAULT_PROFILE_NAME!r}.")

    # ---------- internos ----------
    def _get(self, name: str) -> Profile:
        if name == DEFAULT_PROFILE_NAME:
            return self._builtin
        try:
            return self._custom[name]
        except KeyError:
            raise ProfileError(f"Perfil {name!r} não existe.") from None

    def _require_custom(self, name: str) -> None:
        if name == DEFAULT_PROFILE_NAME:
            raise ProfileError(f"O perfil {DEFAULT_PROFILE_NAME!r} é embutido e não pode ser renomeado ou excluído.")
        self._get(name)

    def _free_name(self, name: str) -> str:
        clean = validate_name(name)
        if clean == DEFAULT_PROFILE_NAME or clean in self._custom:
            raise ProfileError(f"Já existe um perfil chamado {clean!r}.")
        return clean

    def _edit(self, change: Callable[[Profile], None]) -> None:
        if self.is_builtin():
            raise ProfileError(f"O perfil {DEFAULT_PROFILE_NAME!r} é somente leitura. Crie um perfil para editar.")
        candidate = self._custom[self._active].copy()
        change(candidate)
        require_valid(candidate)  # inválido => levanta e o perfil atual permanece intacto
        self._custom[self._active] = candidate
        self._changed()

    def _changed(self, notify: bool = True) -> None:
        if self.autosave:
            try:
                self.save()
                self.save_error = ""
            except OSError as exc:
                self.save_error = f"Não foi possível salvar {self.path}: {exc}"
        if not notify:
            return
        snapshot = self._get(self._active).copy()
        for cb in list(self._listeners):
            cb(snapshot)

    def _quarantine(self, exc: Exception) -> None:
        """Arquivo ilegível: guarda uma cópia (.corrupt-<hora>) para não perder dados e segue com os padrões."""
        backup = self.path.with_name(f"{self.path.name}.corrupt-{int(time.time())}")
        try:
            self.path.replace(backup)
            where = f"; cópia em {backup}"
        except OSError:
            where = ""
        self.load_warnings.append(f"Arquivo de perfis ilegível ({exc}){where}. Usando o perfil {DEFAULT_PROFILE_NAME!r}.")
