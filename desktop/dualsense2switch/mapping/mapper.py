"""Aplicação do perfil: PhysicalState -> ControllerState (PadState enviado por UDP). Sem I/O, sem Qt.

Regras:
- Origem digital ativa = tecla pressionada; L2/R2 também ficam ativos com analógico >= limiar do perfil.
- Vários destinos iguais combinam por OR (ver validation.py).
- Gatilhos analógicos (`l2`/`r2` do estado): para ZL/ZR, vale o maior valor entre as origens mapeadas ao destino;
  origens L2/R2 contribuem com o analógico, as demais com 255 enquanto pressionadas.
- Analógicos: ajustes (zona morta, inversão) pertencem ao analógico físico; com `swap_sticks`, o físico esquerdo
  vai para a saída direita e vice-versa.
- Troca de perfil: botões já pressionados no momento da troca ficam *travados* (ignorados) até serem soltos.
  Assim nenhum botão fica preso no destino antigo nem dispara um destino novo sem novo pressionamento.
"""
from __future__ import annotations

from ..normalize import axis_to_12bit
from ..physical import PhysicalState
from ..sources import Source
from ..state import Button, ControllerState
from .profiles import Profile, StickConfig
from .validation import require_valid


class Mapper:
    def __init__(self, profile: Profile) -> None:
        self._profile = profile.copy()
        require_valid(self._profile)
        self._latched: set[Source] = set()
        self._last_active: frozenset[Source] = frozenset()

    @property
    def profile(self) -> Profile:
        return self._profile

    def set_profile(self, profile: Profile, latch: bool = True) -> None:
        """Troca o perfil. Com `latch`, origens atualmente pressionadas ficam travadas até serem soltas."""
        new = profile.copy()
        require_valid(new)  # perfil inválido não altera nada
        self._profile = new
        self._latched = set(self._last_active) if latch else set()

    def reset(self) -> None:
        """Esquece pressionamentos (ex.: controle desconectado/reconectado)."""
        self._latched.clear()
        self._last_active = frozenset()

    # ------------------------------------------------------------------
    def apply(self, phys: PhysicalState) -> ControllerState:
        p = self._profile
        active = set(phys.pressed)
        if phys.l2 >= p.trigger_threshold:
            active.add(Source.L2)
        if phys.r2 >= p.trigger_threshold:
            active.add(Source.R2)
        self._last_active = frozenset(active)

        self._latched &= active  # soltou => destrava
        effective = active - self._latched

        buttons = 0
        zl = zr = 0
        for src in Source:
            dest = p.mapping.get(src)
            if dest is None:
                continue
            analog = self._analog_of(src, phys, src in effective, src in self._latched)
            if src in effective:
                buttons |= int(dest)
            if dest is Button.ZL:
                zl = max(zl, analog)
            elif dest is Button.ZR:
                zr = max(zr, analog)

        lx, ly = _stick(phys.lx, phys.ly, p.left)
        rx, ry = _stick(phys.rx, phys.ry, p.right)
        if p.swap_sticks:
            lx, ly, rx, ry = rx, ry, lx, ly

        return ControllerState(buttons=buttons, lx=lx, ly=ly, rx=rx, ry=ry, l2=zl, r2=zr)

    @staticmethod
    def _analog_of(src: Source, phys: PhysicalState, effective: bool, latched: bool) -> int:
        """Contribuição analógica da origem ao gatilho de destino (0..255)."""
        if src is Source.L2:  # analógico contínuo, mesmo abaixo do limiar (como no comportamento original)
            return 0 if latched else phys.l2
        if src is Source.R2:
            return 0 if latched else phys.r2
        return 255 if effective else 0


def _stick(x: float, y: float, cfg: StickConfig) -> tuple[int, int]:
    return (
        axis_to_12bit(-x if cfg.invert_x else x, cfg.deadzone),
        axis_to_12bit(-y if cfg.invert_y else y, cfg.deadzone),
    )
