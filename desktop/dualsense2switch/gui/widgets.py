"""Widget que desenha o estado do controle (botões, analógicos e gatilhos)."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from ..state import STICK_CENTER, Button, ControllerState
from . import theme

_W, _H = 640.0, 360.0  # canvas lógico; o widget escala mantendo a proporção


class ControllerView(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = ControllerState()
        self.setMinimumSize(420, 236)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def set_state(self, state: ControllerState) -> None:
        if state != self._state:
            self._state = state
            self.update()

    # --- desenho ---
    def paintEvent(self, _event) -> None:  # noqa: N802 (nome do Qt)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        scale = min(self.width() / _W, self.height() / _H)
        p.translate((self.width() - _W * scale) / 2, (self.height() - _H * scale) / 2)
        p.scale(scale, scale)
        st = self._state

        p.setPen(QPen(QColor(theme.BORDER), 2))
        p.setBrush(QBrush(QColor(theme.PANEL)))
        p.drawRoundedRect(QRectF(10, 40, _W - 20, _H - 60), 40, 40)

        # gatilhos analógicos (barras) e ombros
        self._trigger(p, 40, 4, st.l2, st.pressed(Button.ZL), "ZL")
        self._trigger(p, _W - 40 - 110, 4, st.r2, st.pressed(Button.ZR), "ZR")
        self._pill(p, QRectF(150, 18, 80, 18), st.pressed(Button.L), "L")
        self._pill(p, QRectF(_W - 230, 18, 80, 18), st.pressed(Button.R), "R")

        # analógicos
        self._stick(p, 170, 220, st.lx, st.ly, st.pressed(Button.LSTICK))
        self._stick(p, 400, 250, st.rx, st.ry, st.pressed(Button.RSTICK))

        # direcional
        cx, cy = 230, 140
        self._pill(p, QRectF(cx - 12, cy - 42, 24, 30), st.pressed(Button.DPAD_UP), "")
        self._pill(p, QRectF(cx - 12, cy + 12, 24, 30), st.pressed(Button.DPAD_DOWN), "")
        self._pill(p, QRectF(cx - 42, cy - 12, 30, 24), st.pressed(Button.DPAD_LEFT), "")
        self._pill(p, QRectF(cx + 12, cy - 12, 30, 24), st.pressed(Button.DPAD_RIGHT), "")

        # botões de face (layout Nintendo: X cima, B baixo, Y esquerda, A direita)
        fx, fy = 470, 130
        self._dot(p, fx, fy - 38, 17, st.pressed(Button.X), "X")
        self._dot(p, fx, fy + 38, 17, st.pressed(Button.B), "B")
        self._dot(p, fx - 38, fy, 17, st.pressed(Button.Y), "Y")
        self._dot(p, fx + 38, fy, 17, st.pressed(Button.A), "A")

        # centrais
        self._dot(p, 280, 100, 10, st.pressed(Button.MINUS), "-")
        self._dot(p, 360, 100, 10, st.pressed(Button.PLUS), "+")
        self._dot(p, 320, 150, 12, st.pressed(Button.HOME), "H")
        self._dot(p, 320, 190, 9, st.pressed(Button.CAPTURE), "C")
        p.end()

    @staticmethod
    def _color(active: bool) -> QColor:
        return QColor(theme.ACCENT) if active else QColor(theme.BG)

    def _pill(self, p: QPainter, rect: QRectF, active: bool, label: str) -> None:
        p.setPen(QPen(QColor(theme.BORDER), 2))
        p.setBrush(QBrush(self._color(active)))
        p.drawRoundedRect(rect, 6, 6)
        if label:
            self._text(p, rect, label)

    def _dot(self, p: QPainter, x: float, y: float, r: float, active: bool, label: str) -> None:
        p.setPen(QPen(QColor(theme.BORDER), 2))
        p.setBrush(QBrush(self._color(active)))
        p.drawEllipse(QPointF(x, y), r, r)
        self._text(p, QRectF(x - r, y - r, 2 * r, 2 * r), label)

    def _stick(self, p: QPainter, x: float, y: float, ax: int, ay: int, pressed: bool) -> None:
        r = 46.0
        p.setPen(QPen(QColor(theme.BORDER), 2))
        p.setBrush(QBrush(QColor(theme.BG)))
        p.drawEllipse(QPointF(x, y), r, r)
        dx = (ax - STICK_CENTER) / 2047.0 * (r - 14)
        dy = -(ay - STICK_CENTER) / 2047.0 * (r - 14)  # Y do estado cresce para cima
        p.setBrush(QBrush(QColor(theme.OK) if pressed else QColor(theme.ACCENT)))
        p.drawEllipse(QPointF(x + dx, y + dy), 14, 14)

    def _trigger(self, p: QPainter, x: float, y: float, value: int, digital: bool, label: str) -> None:
        rect = QRectF(x, y, 110, 14)
        p.setPen(QPen(QColor(theme.BORDER), 2))
        p.setBrush(QBrush(QColor(theme.BG)))
        p.drawRoundedRect(rect, 5, 5)
        fill = QRectF(x, y, 110 * value / 255.0, 14)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(theme.OK) if digital else QColor(theme.ACCENT)))
        p.drawRoundedRect(fill, 5, 5)
        self._text(p, rect, f"{label} {value}")

    @staticmethod
    def _text(p: QPainter, rect: QRectF, text: str) -> None:
        p.setPen(QPen(QColor(theme.TEXT)))
        font = QFont()
        font.setPixelSize(11)
        p.setFont(font)
        p.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)
