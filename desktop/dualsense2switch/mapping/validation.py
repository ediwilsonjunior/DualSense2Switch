"""Validação de perfis.

Erros impedem o uso do perfil. Avisos não impedem; informam consequências de regras documentadas:

REGRA DE DESTINO DUPLICADO: quando duas ou mais origens apontam para o mesmo destino, o destino fica pressionado
enquanto **qualquer** uma delas estiver pressionada (combinação por OR) e só é solto quando todas forem soltas.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from ..sources import DEST_LABELS, DESTINATIONS, SOURCE_LABELS, Source
from ..state import Button
from .profiles import Profile, ProfileError

MAX_NAME_LEN = 40
MAX_DEADZONE = 0.5  # exclusivo


@dataclass(frozen=True)
class Issue:
    level: str  # "error" | "warning"
    code: str
    message: str


def validate_name(name: object) -> str:
    """Retorna o nome normalizado (sem espaços nas pontas) ou levanta ProfileError."""
    if not isinstance(name, str):
        raise ProfileError("O nome do perfil deve ser texto.")
    clean = name.strip()
    if not clean:
        raise ProfileError("O nome do perfil não pode ser vazio.")
    if len(clean) > MAX_NAME_LEN:
        raise ProfileError(f"O nome do perfil deve ter no máximo {MAX_NAME_LEN} caracteres.")
    if any(ord(c) < 32 or ord(c) == 127 for c in clean):
        raise ProfileError("O nome do perfil contém caracteres inválidos.")
    return clean


def validate_profile(profile: Profile) -> list[Issue]:
    issues: list[Issue] = []

    def err(code: str, msg: str) -> None:
        issues.append(Issue("error", code, msg))

    def warn(code: str, msg: str) -> None:
        issues.append(Issue("warning", code, msg))

    try:
        validate_name(profile.name)
    except ProfileError as exc:
        err("name", str(exc))

    valid_dests = set(DESTINATIONS)
    for src, dest in profile.mapping.items():
        if not isinstance(src, Source):
            err("source", f"Origem inválida: {src!r}")
        elif dest is not None and (not isinstance(dest, Button) or dest not in valid_dests):
            err("dest", f"Destino inválido para {SOURCE_LABELS[src]}: {dest!r}")

    for label, stick in (("esquerdo", profile.left), ("direito", profile.right)):
        dz = stick.deadzone
        if isinstance(dz, bool) or not isinstance(dz, (int, float)) or math.isnan(dz) or not 0.0 <= dz < MAX_DEADZONE:
            err("deadzone", f"Zona morta do analógico {label} deve estar entre 0 e {MAX_DEADZONE} (exclusivo).")
        if not isinstance(stick.invert_x, bool) or not isinstance(stick.invert_y, bool):
            err("invert", f"Inversão do analógico {label} deve ser verdadeiro/falso.")
    if not isinstance(profile.swap_sticks, bool):
        err("swap", "A troca de analógicos deve ser verdadeiro/falso.")
    thr = profile.trigger_threshold
    if isinstance(thr, bool) or not isinstance(thr, int) or not 1 <= thr <= 255:
        err("threshold", "O limiar dos gatilhos deve ser um inteiro de 1 a 255.")

    if any(i.level == "error" for i in issues):
        return issues  # avisos só fazem sentido em perfil estruturalmente válido

    by_dest: dict[Button, list[Source]] = {}
    for src in Source:
        dest = profile.mapping.get(src)
        if dest is None:
            warn("unmapped", f"{SOURCE_LABELS[src]} não envia nenhum botão.")
        else:
            by_dest.setdefault(dest, []).append(src)
    for dest, srcs in by_dest.items():
        if len(srcs) > 1:
            names = ", ".join(SOURCE_LABELS[s] for s in srcs)
            warn("duplicate", f"{DEST_LABELS[dest]} recebe vários botões ({names}): combinados por OR.")
    for dest in DESTINATIONS:
        if dest not in by_dest:
            warn("no_source", f"Nenhum botão envia {DEST_LABELS[dest]}.")
    return issues


def errors_of(issues: list[Issue]) -> list[Issue]:
    return [i for i in issues if i.level == "error"]


def require_valid(profile: Profile) -> None:
    errs = errors_of(validate_profile(profile))
    if errs:
        raise ProfileError("Perfil inválido: " + " ".join(i.message for i in errs))
