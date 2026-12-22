"""Painel de conexão: parâmetros do ESP32-S3 e início/parada da transmissão."""
from __future__ import annotations

from dataclasses import replace

from PySide6.QtWidgets import (
    QFormLayout, QFrame, QLabel, QLineEdit, QMessageBox, QPushButton, QSpinBox, QVBoxLayout, QWidget,
)

from ..app import Bridge
from ..config import Config, ConfigError


class ConnectionPanel(QWidget):
    def __init__(self, bridge: Bridge, config: Config) -> None:
        super().__init__()
        self._bridge = bridge
        self.config = config
        self._running: bool | None = None  # evita repolir o botão a cada quadro

        self.host = QLineEdit(config.esp_host)
        self.host.setPlaceholderText("ex.: 192.168.1.50")
        self.port = self._spin(1, 65535, config.udp_port)
        self.rate = self._spin(1, 1000, config.rate_hz)
        self.timeout = self._spin(10, 60000, config.timeout_ms)

        self.toggle = QPushButton("Iniciar transmissão")
        self.toggle.setObjectName("primary")
        self.toggle.clicked.connect(self._on_toggle)
        self.save_btn = QPushButton("Salvar configuração")
        self.save_btn.clicked.connect(self._on_save)

        card = QFrame()
        card.setObjectName("card")
        form_layout = QVBoxLayout(card)
        title = QLabel("ESP32-S3")
        title.setObjectName("title")
        form_layout.addWidget(title)
        form = QFormLayout()
        form.addRow("IP / host", self.host)
        form.addRow("Porta UDP", self.port)
        form.addRow("Taxa (Hz)", self.rate)
        form.addRow("Timeout (ms)", self.timeout)
        form_layout.addLayout(form)
        note = QLabel("O timeout vale para o simulador; no ESP32-S3 vale o valor gravado no firmware "
                      "(DS2S_TIMEOUT_MS). A taxa e o endereço valem na próxima transmissão.")
        note.setObjectName("muted")
        note.setWordWrap(True)
        form_layout.addWidget(note)
        form_layout.addWidget(self.save_btn)

        layout = QVBoxLayout(self)
        layout.addWidget(card)
        layout.addWidget(self.toggle)
        layout.addStretch(1)

    @staticmethod
    def _spin(lo: int, hi: int, value: int) -> QSpinBox:
        box = QSpinBox()
        box.setRange(lo, hi)
        box.setValue(value)
        return box

    def read_form(self) -> Config:
        return replace(
            self.config,
            esp_host=self.host.text().strip(),
            udp_port=self.port.value(),
            rate_hz=self.rate.value(),
            timeout_ms=self.timeout.value(),
        )

    def _on_save(self) -> None:
        try:
            cfg = self.read_form()
            cfg.save()
            self.config = cfg
            self._bridge.apply_config(cfg)
        except (ConfigError, OSError) as exc:
            QMessageBox.warning(self, "Configuração", str(exc))

    def _on_toggle(self) -> None:
        if self._bridge.snapshot().stream_status != "parado":  # enviando, resolvendo ou com erro => parar
            self._bridge.stop_stream()
            return
        try:
            cfg = self.read_form()
            cfg.validate(require_host=True)
            self.config = cfg
            self._bridge.apply_config(cfg)
            self._bridge.start_stream()  # não bloqueia; falhas aparecem no painel de estado
        except ConfigError as exc:
            QMessageBox.warning(self, "Transmissão", str(exc))

    def refresh(self, stream_status: str) -> None:
        running = stream_status != "parado"
        if running == self._running:
            return
        self._running = running
        self.toggle.setText("Parar transmissão" if running else "Iniciar transmissão")
        self.toggle.setObjectName("danger" if running else "primary")
        self.toggle.style().unpolish(self.toggle)
        self.toggle.style().polish(self.toggle)
