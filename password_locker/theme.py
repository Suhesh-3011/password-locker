"""Colours and widget styling."""

from pathlib import Path

ASSETS = (Path(__file__).parent / "assets").as_posix()

BG, PANEL, PANEL2, LINE = "#0f1419", "#151c24", "#1f2933", "#2c3a47"
TEXT, MUTED, ACCENT, ACCENT_INK = "#e6edf3", "#8b9bab", "#3ddc97", "#062016"
DANGER, WARN = "#ff6b6b", "#f5c451"

STYLE = f"""
* {{ font-size: 14px; }}
QWidget {{ background: {BG}; color: {TEXT}; }}
QLabel, QCheckBox, QRadioButton {{ background: transparent; }}
QLabel#h1 {{ font-size: 24px; font-weight: 600; }}
QLabel#h2 {{ font-size: 18px; font-weight: 600; }}
QLabel#h3 {{ font-weight: 600; }}
QLabel#muted {{ color: {MUTED}; }}
QLabel#small {{ color: {MUTED}; font-size: 12px; }}
QLabel#warn {{ color: {WARN}; font-size: 13px; }}
QLabel#error {{ color: {DANGER}; }}
QLabel#toast {{ background: {TEXT}; color: {BG}; border-radius: 8px; padding: 9px 16px; }}
QFrame#card {{ background: {PANEL}; border: 1px solid {LINE}; border-radius: 12px; }}
QFrame#sidebar {{ background: {PANEL}; border-right: 1px solid {LINE}; }}
QFrame#sidebar QWidget {{ background: {PANEL}; }}
QFrame#middle {{ border-right: 1px solid {LINE}; }}
QLineEdit, QPlainTextEdit, QComboBox {{
  background: {BG}; border: 1px solid {LINE}; border-radius: 8px; padding: 8px 10px;
  selection-background-color: {ACCENT}; selection-color: {ACCENT_INK}; }}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus {{ border-color: {ACCENT}; }}
QComboBox::drop-down {{ border: 0; width: 28px; }}
QComboBox::down-arrow {{ image: url("{ASSETS}/arrow.png"); width: 16px; height: 16px; }}
QCheckBox, QRadioButton {{ spacing: 8px; }}
QCheckBox::indicator, QRadioButton::indicator {{ width: 16px; height: 16px; background: {BG}; border: 1px solid {MUTED}; }}
QCheckBox::indicator {{ border-radius: 4px; }}
QRadioButton::indicator {{ border-radius: 9px; }}
QCheckBox::indicator:checked, QRadioButton::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT};
  image: url("{ASSETS}/check.png"); }}
QCheckBox::indicator:focus, QRadioButton::indicator:focus {{ border-color: {TEXT}; }}
QComboBox QAbstractItemView {{ background: {PANEL2}; border: 1px solid {LINE};
  selection-background-color: {ACCENT}; selection-color: {ACCENT_INK}; }}
QPushButton {{ background: {PANEL2}; border: 1px solid {LINE}; border-radius: 8px; padding: 8px 14px; }}
QPushButton:hover, QPushButton:focus {{ border-color: {MUTED}; }}
QPushButton:disabled {{ color: {MUTED}; }}
QFrame#sidebar QPushButton {{ background: {PANEL}; border-color: {PANEL}; text-align: left; padding: 8px 10px; }}
QFrame#sidebar QPushButton:hover, QFrame#sidebar QPushButton:focus {{ background: {PANEL2}; }}
QPushButton#primary {{ background: {ACCENT}; color: {ACCENT_INK}; border-color: {ACCENT}; font-weight: 600; }}
QPushButton#primary:hover, QPushButton#primary:focus {{ background: #5be8ac; border-color: {TEXT}; }}
QPushButton#primary:disabled {{ background: {PANEL2}; color: {MUTED}; border-color: {LINE}; }}
QPushButton#danger {{ color: {DANGER}; }}
QListWidget {{ border: 0; outline: 0; }}
QListWidget::item {{ border-radius: 8px; padding: 7px 10px; }}
QListWidget::item:hover {{ background: {PANEL2}; }}
QListWidget::item:selected {{ background: #1d3b33; color: {TEXT}; }}
QListWidget::item:disabled {{ background: transparent; color: {MUTED}; }}
QProgressBar {{ background: {LINE}; border: 0; border-radius: 3px; max-height: 6px; min-height: 6px; }}
QSlider::groove:horizontal {{ background: {LINE}; height: 6px; border-radius: 3px; }}
QSlider::sub-page:horizontal {{ background: {ACCENT}; border-radius: 3px; }}
QSlider::handle:horizontal {{ background: {TEXT}; width: 16px; margin: -5px 0; border-radius: 8px; }}
QScrollArea {{ border: 0; }}
QScrollBar:vertical {{ background: transparent; width: 10px; }}
QScrollBar::handle:vertical {{ background: {LINE}; border-radius: 5px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QTabWidget::pane {{ border: 0; border-top: 1px solid {LINE}; }}
QTabBar::tab {{ background: {BG}; border: 0; border-bottom: 2px solid {BG}; padding: 9px 14px; color: {MUTED}; }}
QTabBar::tab:selected {{ color: {TEXT}; border-bottom: 2px solid {ACCENT}; }}
QToolTip {{ background: {PANEL2}; color: {TEXT}; border: 1px solid {LINE}; }}
"""
