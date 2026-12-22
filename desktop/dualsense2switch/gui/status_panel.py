"""Painel de estado: USB, comunicação com o ESP32-S3, pacotes e frequência. Somente leitura."""
from __future__ import annotations

from html import escape

from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout

from ..app import STREAM_ERROR, STREAM_RESOLVING, STREAM_SENDING, BridgeSnapshot
from ..config import Config
from . import theme


def _dot(color: str, text: str) -> str:
    return f'<span style="color:{color}">●</span> {escape(text)}'


class StatusPanel(QFrame):
    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("card")
        layout = QVBoxLayout(self)
        title = QLabel("Estado")
        title.setObjectName("title")
        self.usb = QLabel()
        self.link = QLabel()
        self.link.setWordWrap(True)
        self.stats = QLabel()
        self.stats.setObjectName("muted")
        self.stats.setWordWrap(True)
        self.profile = QLabel()
        self.profile.setObjectName("muted")
        for w in (title, self.usb, self.link, self.stats, self.profile):
            layout.addWidget(w)

    def update_from(self, snap: BridgeSnapshot, config: Config) -> None:
        if snap.device_connected:
            self.usb.setText(_dot(theme.OK, f"USB: {snap.device_name}"))
        else:
            reason = snap.device_status or "DualSense não encontrado"
            self.usb.setText(_dot(theme.BAD, f"USB: {reason}"))

        target = f"{config.esp_host}:{config.udp_port}"
        if snap.stream_status == STREAM_SENDING:
            text = _dot(theme.OK, f"ESP32-S3: enviando para {target}") + (
                '<br><span style="color:%s">UDP não tem confirmação: o envio não prova que o ESP32-S3 recebe.</span>'
                % theme.MUTED
            )
            if snap.errors and snap.last_error:
                text += f'<br><span style="color:{theme.WARN}">Erro de envio: {escape(snap.last_error)}</span>'
        elif snap.stream_status == STREAM_RESOLVING:
            text = _dot(theme.WARN, f"ESP32-S3: resolvendo {config.esp_host}…")
        elif snap.stream_status == STREAM_ERROR:
            text = _dot(theme.BAD, f"ESP32-S3: {snap.stream_error}")
        else:
            text = _dot(theme.MUTED, "ESP32-S3: transmissão parada")
        self.link.setText(text)

        if snap.streaming:
            self.stats.setText(
                f"Pacotes enviados: {snap.sent} · Frequência: {snap.measured_hz:.0f} Hz "
                f"(alvo {config.rate_hz} Hz) · Erros: {snap.errors}"
            )
        else:
            self.stats.setText("Pacotes enviados: 0 · Frequência: 0 Hz")
        self.profile.setText(f"Perfil ativo: {snap.profile_name}")
