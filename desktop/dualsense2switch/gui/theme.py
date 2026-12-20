"""Tema escuro (QSS) e cores usadas pelos widgets customizados."""

BG = "#12141a"
PANEL = "#1b1e27"
BORDER = "#2b3040"
TEXT = "#e6e9f2"
MUTED = "#8a91a5"
ACCENT = "#4f8cff"
OK = "#3ddc97"
BAD = "#ff5c6c"

STYLESHEET = f"""
QWidget {{ background: {BG}; color: {TEXT}; font-size: 13px; }}
QFrame#card {{ background: {PANEL}; border: 1px solid {BORDER}; border-radius: 10px; }}
QLabel#title {{ font-size: 15px; font-weight: 600; }}
QLabel#muted {{ color: {MUTED}; }}
QLineEdit, QSpinBox, QDoubleSpinBox {{
    background: {BG}; border: 1px solid {BORDER}; border-radius: 6px; padding: 5px 8px;
}}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus {{ border-color: {ACCENT}; }}
QPushButton {{
    background: {PANEL}; border: 1px solid {BORDER}; border-radius: 8px; padding: 8px 14px;
}}
QPushButton:hover {{ border-color: {ACCENT}; }}
QPushButton#primary {{ background: {ACCENT}; border-color: {ACCENT}; color: white; font-weight: 600; }}
QPushButton#danger {{ background: {BAD}; border-color: {BAD}; color: white; font-weight: 600; }}
"""
