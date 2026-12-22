"""Tema escuro (QSS) e cores usadas pelos widgets customizados."""

BG = "#12141a"
PANEL = "#1b1e27"
BORDER = "#2b3040"
TEXT = "#e6e9f2"
MUTED = "#8a91a5"
ACCENT = "#4f8cff"
OK = "#3ddc97"
BAD = "#ff5c6c"
WARN = "#ffb454"

STYLESHEET = f"""
QWidget {{ background: {BG}; color: {TEXT}; font-size: 13px; }}
QFrame#card {{ background: {PANEL}; border: 1px solid {BORDER}; border-radius: 10px; }}
QLabel {{ background: transparent; }}
QLabel#title {{ font-size: 15px; font-weight: 600; }}
QLabel#muted {{ color: {MUTED}; }}
QLabel#warn {{ color: {WARN}; }}
QLabel#error {{ color: {BAD}; }}
QLabel#source {{ padding: 2px 6px; border-radius: 6px; }}
QLabel#sourceActive {{ padding: 2px 6px; border-radius: 6px; background: {ACCENT}; color: white; font-weight: 600; }}
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
    background: {BG}; border: 1px solid {BORDER}; border-radius: 6px; padding: 5px 8px;
}}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{ border-color: {ACCENT}; }}
QComboBox:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled, QCheckBox:disabled {{ color: {MUTED}; }}
QComboBox QAbstractItemView {{ background: {PANEL}; selection-background-color: {ACCENT}; }}
QPushButton {{
    background: {PANEL}; border: 1px solid {BORDER}; border-radius: 8px; padding: 8px 14px;
}}
QPushButton:hover {{ border-color: {ACCENT}; }}
QPushButton:disabled {{ color: {MUTED}; }}
QPushButton#primary {{ background: {ACCENT}; border-color: {ACCENT}; color: white; font-weight: 600; }}
QPushButton#danger {{ background: {BAD}; border-color: {BAD}; color: white; font-weight: 600; }}
QTabWidget::pane {{ border: 1px solid {BORDER}; border-radius: 8px; top: -1px; }}
QTabBar::tab {{ background: {BG}; border: 1px solid {BORDER}; padding: 7px 12px; border-top-left-radius: 8px;
                border-top-right-radius: 8px; margin-right: 2px; }}
QTabBar::tab:selected {{ background: {PANEL}; color: {TEXT}; border-bottom-color: {PANEL}; }}
QScrollArea {{ border: none; }}
"""
