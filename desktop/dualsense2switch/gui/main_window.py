"""Janela principal: estado do DualSense, configuração do ESP32-S3 e controle da transmissão."""
from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ..app import Bridge
from ..config import Config, ConfigError
from ..net import NetError
from . import theme
from .widgets import ControllerView


def _card(title: str) -> tuple[QFrame, QVBoxLayout]:
    frame = QFrame()
    frame.setObjectName("card")
    layout = QVBoxLayout(frame)
    label = QLabel(title)
    label.setObjectName("title")
    layout.addWidget(label)
    return frame, layout


class MainWindow(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("DualSense2Switch")
        self.resize(980, 560)

        try:
            self._config = Config.load()
        except ConfigError as exc:
            QMessageBox.warning(self, "Configuração", f"{exc}\nUsando valores padrão.")
            self._config = Config()
        self._bridge = Bridge(self._config)
        self._bridge.start_capture()

        self._view = ControllerView()
        self._dev_label = QLabel()
        self._net_label = QLabel()
        self._stats_label = QLabel()
        self._stats_label.setObjectName("muted")

        self._host = QLineEdit(self._config.esp_host)
        self._host.setPlaceholderText("ex.: 192.168.1.50")
        self._port = self._spin(1, 65535, self._config.udp_port)
        self._rate = self._spin(1, 1000, self._config.rate_hz)
        self._timeout = self._spin(10, 60000, self._config.timeout_ms)
        self._deadzone = QDoubleSpinBox()
        self._deadzone.setRange(0.0, 0.49)
        self._deadzone.setSingleStep(0.01)
        self._deadzone.setValue(self._config.stick_deadzone)

        self._toggle = QPushButton("Iniciar transmissão")
        self._toggle.setObjectName("primary")
        self._toggle.clicked.connect(self._on_toggle)
        save = QPushButton("Salvar configuração")
        save.clicked.connect(self._on_save)

        status_card, status = _card("Estado")
        status.addWidget(self._dev_label)
        status.addWidget(self._net_label)
        status.addWidget(self._stats_label)

        cfg_card, cfg = _card("ESP32-S3")
        form = QFormLayout()
        form.addRow("IP / host", self._host)
        form.addRow("Porta UDP", self._port)
        form.addRow("Taxa (Hz)", self._rate)
        form.addRow("Timeout (ms)", self._timeout)
        form.addRow("Zona morta", self._deadzone)
        cfg.addLayout(form)
        note = QLabel("O timeout é usado pelo simulador; no ESP32-S3 vale o valor gravado no firmware.")
        note.setObjectName("muted")
        note.setWordWrap(True)
        cfg.addWidget(note)
        cfg.addWidget(save)

        side = QVBoxLayout()
        side.addWidget(status_card)
        side.addWidget(cfg_card)
        side.addWidget(self._toggle)
        side.addStretch(1)
        side_w = QWidget()
        side_w.setLayout(side)
        side_w.setFixedWidth(330)

        root = QHBoxLayout(self)
        root.addWidget(self._view, 1)
        root.addWidget(side_w)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._refresh)
        self._timer.start(16)
        self._refresh()

    @staticmethod
    def _spin(lo: int, hi: int, value: int) -> QSpinBox:
        box = QSpinBox()
        box.setRange(lo, hi)
        box.setValue(value)
        return box

    def _read_form(self) -> Config:
        cfg = Config(**{**self._config.__dict__})
        cfg.esp_host = self._host.text().strip()
        cfg.udp_port = self._port.value()
        cfg.rate_hz = self._rate.value()
        cfg.timeout_ms = self._timeout.value()
        cfg.stick_deadzone = round(self._deadzone.value(), 3)
        return cfg

    def _on_save(self) -> None:
        try:
            cfg = self._read_form()
            cfg.save()
            self._config = cfg
            self._bridge.apply_config(cfg)
        except (ConfigError, OSError) as exc:
            QMessageBox.warning(self, "Configuração", str(exc))

    def _on_toggle(self) -> None:
        if self._bridge.snapshot().streaming:
            self._bridge.stop_stream()
            return
        try:
            cfg = self._read_form()
            cfg.validate(require_host=True)
            self._config = cfg
            self._bridge.apply_config(cfg)
            self._bridge.start_stream()
        except (ConfigError, NetError) as exc:
            QMessageBox.warning(self, "Transmissão", str(exc))

    def _refresh(self) -> None:
        s = self._bridge.snapshot()
        self._view.set_state(s.state)

        dev_color = theme.OK if s.device_connected else theme.BAD
        dev_text = s.device_name if s.device_connected else "DualSense não encontrado"
        self._dev_label.setText(f'<span style="color:{dev_color}">●</span> {dev_text}')

        net_color = theme.OK if s.streaming else theme.MUTED
        net_text = f"Transmitindo para {self._config.esp_host}:{self._config.udp_port}" if s.streaming else "Transmissão parada"
        self._net_label.setText(f'<span style="color:{net_color}">●</span> {net_text}')

        if s.streaming:
            text = f"{s.measured_hz:.0f} Hz · enviados {s.sent} · erros {s.errors}"
            if s.last_error:
                text += f"\nÚltimo erro: {s.last_error}"
            self._stats_label.setText(text)
        else:
            self._stats_label.setText("")

        self._toggle.setText("Parar transmissão" if s.streaming else "Iniciar transmissão")
        self._toggle.setObjectName("danger" if s.streaming else "primary")
        self._toggle.style().unpolish(self._toggle)
        self._toggle.style().polish(self._toggle)

    def closeEvent(self, event) -> None:  # noqa: N802 (nome do Qt)
        self._timer.stop()
        self._bridge.stop()
        event.accept()
