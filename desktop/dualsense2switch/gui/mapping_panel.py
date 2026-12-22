"""Seção "Mapeamento de Controles": edita perfis. Toda a lógica está em ProfileManager; aqui só há widgets.

Cada alteração é aplicada ao Bridge na hora (via ProfileManager.on_change) e gravada em JSON automaticamente.
"""
from __future__ import annotations

from typing import Optional

from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDoubleSpinBox, QFrame, QGridLayout, QHBoxLayout, QInputDialog, QLabel, QMessageBox,
    QPushButton, QScrollArea, QSpinBox, QVBoxLayout, QWidget,
)

from ..mapping import Profile, ProfileError, ProfileManager
from ..physical import PhysicalState
from ..sources import DEST_LABELS, DESTINATIONS, SOURCE_LABELS, Source
from ..state import Button

_NONE = ""  # dado do item "desligado" no combo
_DEST_BY_NAME = {b.name: b for b in DESTINATIONS}
_MAX_WARNINGS_SHOWN = 4


class MappingPanel(QWidget):
    def __init__(self, manager: ProfileManager) -> None:
        super().__init__()
        self._manager = manager
        self._profile: Profile = manager.active
        self._highlighted: frozenset[Source] = frozenset()

        # ---- perfis ----
        self.profile_combo = QComboBox()
        self.profile_combo.activated.connect(self._on_profile_chosen)
        self.new_btn = QPushButton("Novo")
        self.new_btn.clicked.connect(self._on_new)
        self.rename_btn = QPushButton("Renomear")
        self.rename_btn.clicked.connect(self._on_rename)
        self.delete_btn = QPushButton("Excluir")
        self.delete_btn.clicked.connect(self._on_delete)
        profile_row = QHBoxLayout()
        for w in (self.profile_combo, self.new_btn, self.rename_btn, self.delete_btn):
            profile_row.addWidget(w)
        profile_row.setStretch(0, 1)

        self.hint = QLabel()
        self.hint.setObjectName("muted")
        self.hint.setWordWrap(True)
        self.status = QLabel()
        self.status.setWordWrap(True)

        # ---- tabela origem -> destino ----
        self.source_labels: dict[Source, QLabel] = {}
        self.dest_combos: dict[Source, QComboBox] = {}
        grid = QGridLayout()
        grid.addWidget(self._heading("Origem (DualSense)"), 0, 0)
        grid.addWidget(self._heading("Destino (Switch)"), 0, 2)
        for row, src in enumerate(Source, start=1):
            label = QLabel(SOURCE_LABELS[src])
            label.setObjectName("source")
            combo = QComboBox()
            combo.addItem("— nenhum —", _NONE)
            for dest in DESTINATIONS:
                combo.addItem(DEST_LABELS[dest], dest.name)
            combo.activated.connect(lambda _i, s=src, c=combo: self._on_dest_chosen(s, c.currentData()))
            grid.addWidget(label, row, 0)
            grid.addWidget(QLabel("→"), row, 1)
            grid.addWidget(combo, row, 2)
            self.source_labels[src], self.dest_combos[src] = label, combo
        grid.setColumnStretch(2, 1)

        self.threshold = QSpinBox()
        self.threshold.setRange(1, 255)
        self.threshold.setKeyboardTracking(False)
        self.threshold.valueChanged.connect(self._on_threshold)
        thr_row = QHBoxLayout()
        thr_row.addWidget(QLabel("Limiar de L2/R2 como botão (1–255)"))
        thr_row.addWidget(self.threshold)
        self.reset_map_btn = QPushButton("Restaurar mapeamento padrão")
        self.reset_map_btn.clicked.connect(self._on_reset_mapping)

        # ---- analógicos ----
        self.swap = QCheckBox("Trocar analógico esquerdo pelo direito")
        self.swap.clicked.connect(self._on_swap)
        self.stick_widgets: dict[str, tuple[QDoubleSpinBox, QCheckBox, QCheckBox]] = {}
        stick_grid = QGridLayout()
        for row, (key, title) in enumerate((("left", "Esquerdo"), ("right", "Direito"))):
            dz = QDoubleSpinBox()
            dz.setRange(0.0, 0.49)
            dz.setSingleStep(0.01)
            dz.setDecimals(2)
            dz.setKeyboardTracking(False)
            dz.valueChanged.connect(lambda v, k=key: self._on_deadzone(k, v))
            inv_x, inv_y = QCheckBox("Inverter X"), QCheckBox("Inverter Y")
            inv_x.clicked.connect(lambda checked, k=key: self._on_invert(k, "invert_x", checked))
            inv_y.clicked.connect(lambda checked, k=key: self._on_invert(k, "invert_y", checked))
            stick_grid.addWidget(QLabel(title), row, 0)
            stick_grid.addWidget(QLabel("Zona morta"), row, 1)
            stick_grid.addWidget(dz, row, 2)
            stick_grid.addWidget(inv_x, row, 3)
            stick_grid.addWidget(inv_y, row, 4)
            self.stick_widgets[key] = (dz, inv_x, inv_y)
        self.reset_stick_btn = QPushButton("Restaurar analógicos ao padrão")
        self.reset_stick_btn.clicked.connect(self._on_reset_sticks)

        self.warnings = QLabel()
        self.warnings.setObjectName("warn")
        self.warnings.setWordWrap(True)

        # ---- composição ----
        body = QVBoxLayout()
        body.addLayout(profile_row)
        body.addWidget(self.hint)
        body.addWidget(self.status)
        body.addWidget(self._card("Botões", [grid, thr_row, self.reset_map_btn]))
        body.addWidget(self._card("Analógicos", [self.swap, stick_grid, self.reset_stick_btn]))
        body.addWidget(self.warnings)
        body.addStretch(1)
        content = QWidget()
        content.setLayout(body)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(content)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)

        self.refresh()

    # ---------- construção ----------
    @staticmethod
    def _heading(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("muted")
        return label

    @staticmethod
    def _card(title: str, items: list) -> QFrame:
        frame = QFrame()
        frame.setObjectName("card")
        layout = QVBoxLayout(frame)
        heading = QLabel(title)
        heading.setObjectName("title")
        layout.addWidget(heading)
        for item in items:
            if isinstance(item, QWidget):
                layout.addWidget(item)
            else:
                layout.addLayout(item)
        return frame

    # ---------- atualização a partir do modelo ----------
    def refresh(self) -> None:
        m = self._manager
        self._profile = m.active
        p = self._profile
        builtin = m.is_builtin()

        # Só reconstrói a lista quando os nomes mudam (evita limpar o combo dentro do próprio sinal `activated`).
        shown = [self.profile_combo.itemData(i) for i in range(self.profile_combo.count())]
        self.profile_combo.blockSignals(True)
        if shown != m.names():
            self.profile_combo.clear()
            for name in m.names():
                self.profile_combo.addItem(name, name)
        self.profile_combo.setCurrentIndex(max(self.profile_combo.findData(m.active_name), 0))
        self.profile_combo.blockSignals(False)

        for src, combo in self.dest_combos.items():
            dest = p.mapping.get(src)
            combo.setCurrentIndex(max(combo.findData(dest.name if dest is not None else _NONE), 0))
            combo.setEnabled(not builtin)
        self._silent(self.threshold, p.trigger_threshold)
        self.threshold.setEnabled(not builtin)
        self.swap.setChecked(p.swap_sticks)
        self.swap.setEnabled(not builtin)
        for key, (dz, inv_x, inv_y) in self.stick_widgets.items():
            cfg = p.left if key == "left" else p.right
            self._silent(dz, cfg.deadzone)
            inv_x.setChecked(cfg.invert_x)
            inv_y.setChecked(cfg.invert_y)
            for w in (dz, inv_x, inv_y):
                w.setEnabled(not builtin)
        for btn in (self.rename_btn, self.delete_btn, self.reset_map_btn, self.reset_stick_btn):
            btn.setEnabled(not builtin)

        self.hint.setText(
            f"O perfil {m.builtin_name!r} é somente leitura. Clique em Novo para criar um perfil editável "
            "(cópia do atual)." if builtin else
            "Alterações são aplicadas imediatamente e salvas automaticamente. Botões pressionados durante a "
            "troca de perfil só voltam a valer depois de soltos."
        )
        self._set_status(self._status_text(), error=bool(m.save_error))
        issues = [i.message for i in m.issues() if i.level == "warning" and i.code != "no_source"]
        extra = [i.message for i in m.issues() if i.code == "no_source"]
        shown = (issues + extra)[:_MAX_WARNINGS_SHOWN]
        more = len(issues) + len(extra) - len(shown)
        self.warnings.setText("\n".join(shown) + (f"\n(+{more} aviso(s))" if more > 0 else ""))

    def _status_text(self) -> str:
        m = self._manager
        if m.save_error:
            return m.save_error
        if m.load_warnings:
            return " ".join(m.load_warnings)
        return f"Salvo em {m.path}" if m.path.exists() else ""

    def _set_status(self, text: str, error: bool = False) -> None:
        self.status.setObjectName("error" if error else "muted")
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)
        self.status.setText(text)

    @staticmethod
    def _silent(widget, value) -> None:
        widget.blockSignals(True)
        widget.setValue(value)
        widget.blockSignals(False)

    def highlight(self, physical: PhysicalState) -> None:
        """Destaca as origens pressionadas (ajuda a descobrir qual botão é qual). Só repinta quando muda."""
        active = set(physical.pressed)
        if physical.l2 >= self._profile.trigger_threshold:
            active.add(Source.L2)
        if physical.r2 >= self._profile.trigger_threshold:
            active.add(Source.R2)
        new = frozenset(active)
        if new == self._highlighted:
            return
        for src in self._highlighted ^ new:
            label = self.source_labels[src]
            label.setObjectName("sourceActive" if src in new else "source")
            label.style().unpolish(label)
            label.style().polish(label)
        self._highlighted = new

    # ---------- ações (todas passam pelo gerenciador) ----------
    def _try(self, action) -> bool:
        try:
            action()
            return True
        except ProfileError as exc:
            QMessageBox.warning(self, "Mapeamento de Controles", str(exc))
            return False
        finally:
            self.refresh()

    def _on_profile_chosen(self, _index: int) -> None:
        name = self.profile_combo.currentData()
        self._try(lambda: self._manager.set_active(name))

    def _on_dest_chosen(self, source: Source, name: str) -> None:
        dest: Optional[Button] = _DEST_BY_NAME.get(name) if name else None
        self._try(lambda: self._manager.set_mapping(source, dest))

    def _on_threshold(self, value: int) -> None:
        self._try(lambda: self._manager.set_trigger_threshold(value))

    def _on_swap(self, checked: bool) -> None:
        self._try(lambda: self._manager.set_swap(checked))

    def _on_deadzone(self, key: str, value: float) -> None:
        self._try(lambda: self._manager.set_stick(key, deadzone=round(value, 2)))

    def _on_invert(self, key: str, field: str, checked: bool) -> None:
        self._try(lambda: self._manager.set_stick(key, **{field: checked}))

    def _on_new(self) -> None:
        name, ok = QInputDialog.getText(self, "Novo perfil", "Nome do novo perfil (cópia do atual):")
        if ok:
            self._try(lambda: self._manager.create(name, copy_from=self._manager.active_name))

    def _on_rename(self) -> None:
        old = self._manager.active_name
        name, ok = QInputDialog.getText(self, "Renomear perfil", "Novo nome:", text=old)
        if ok:
            self._try(lambda: self._manager.rename(old, name))

    def _on_delete(self) -> None:
        name = self._manager.active_name
        if self._confirm("Excluir perfil", f"Excluir o perfil {name!r}? Isso não pode ser desfeito."):
            self._try(lambda: self._manager.delete(name))

    def _on_reset_mapping(self) -> None:
        if self._confirm("Restaurar padrão", "Restaurar os botões deste perfil ao mapeamento padrão?"):
            self._try(self._manager.reset_mapping)

    def _on_reset_sticks(self) -> None:
        self._try(self._manager.reset_sticks)

    def _confirm(self, title: str, text: str) -> bool:
        yes, no = QMessageBox.StandardButton.Yes, QMessageBox.StandardButton.No
        return QMessageBox.question(self, title, text, yes | no, no) == yes
