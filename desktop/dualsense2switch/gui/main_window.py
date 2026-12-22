"""Janela principal: compõe visualização do controle, estado e as abas Conexão / Mapeamento de Controles.

Nada aqui bloqueia: leitura do DualSense e envio UDP rodam em threads do Bridge; a janela só consulta
`Bridge.snapshot()` a cada 16 ms.
"""
from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QHBoxLayout, QMessageBox, QTabWidget, QVBoxLayout, QWidget

from ..app import Bridge
from ..capture import DeviceSource
from ..config import Config, ConfigError
from ..mapping import ProfileManager
from .connection_panel import ConnectionPanel
from .mapping_panel import MappingPanel
from .status_panel import StatusPanel
from .widgets import ControllerView


class MainWindow(QWidget):
    def __init__(self, source: DeviceSource | None = None) -> None:
        super().__init__()
        self.setWindowTitle("DualSense2Switch")
        self.resize(1120, 640)

        try:
            config = Config.load()
        except ConfigError as exc:
            QMessageBox.warning(self, "Configuração", f"{exc}\nUsando valores padrão.")
            config = Config()

        self.profiles = ProfileManager()
        self.bridge = Bridge(config, source=source, profile=self.profiles.active)
        self.profiles.on_change(self.bridge.set_profile)  # edição/troca de perfil vale na hora
        self.bridge.start_capture()

        self.view = ControllerView()
        self.status = StatusPanel()
        self.connection = ConnectionPanel(self.bridge, config)
        self.mapping = MappingPanel(self.profiles)

        tabs = QTabWidget()
        tabs.addTab(self.connection, "Conexão")
        tabs.addTab(self.mapping, "Mapeamento de Controles")
        tabs.setFixedWidth(460)

        left = QVBoxLayout()
        left.addWidget(self.view, 1)
        left.addWidget(self.status)
        root = QHBoxLayout(self)
        root.addLayout(left, 1)
        root.addWidget(tabs)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._timer.start(16)
        self.refresh()

    def refresh(self) -> None:
        snap = self.bridge.snapshot()
        self.view.set_state(snap.state)
        self.status.update_from(snap, self.connection.config)
        self.connection.refresh(snap.stream_status)
        self.mapping.highlight(snap.physical)

    def closeEvent(self, event) -> None:  # noqa: N802 (nome do Qt)
        self._timer.stop()
        self.bridge.stop()
        event.accept()
