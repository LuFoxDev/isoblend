"""Light and dark colour tokens and the Qt stylesheet built from them (from blender-tsb-viz)."""
# ruff: noqa: E501

from __future__ import annotations

import re

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QGuiApplication, QPalette
from PySide6.QtWidgets import QTableWidget, QWidget

DARK = {
    "bg": "#15171c", "surface": "#1d2027", "surface2": "#252932", "hover": "#2d323c",
    "border": "#2f343e", "text": "#e7e9ec", "muted": "#9199a5", "accent": "#5b8cff",
    "accent_hover": "#77a0ff", "accent_text": "#ffffff", "danger": "#ff6b6b",
    "success": "#3ecf8e", "warning": "#f5b94a", "viewport": "#101216", "log_bg": "#111318",
}
LIGHT = {
    "bg": "#f3f4f7", "surface": "#ffffff", "surface2": "#f1f3f6", "hover": "#e7eaef",
    "border": "#dde1e7", "text": "#1b1e23", "muted": "#5d6572", "accent": "#2f6fec",
    "accent_hover": "#4a82f0", "accent_text": "#ffffff", "danger": "#d64545",
    "success": "#1f9d68", "warning": "#b7791f", "viewport": "#e9ecf1", "log_bg": "#fafbfc",
}


def system_is_dark() -> bool:
    hints = QGuiApplication.styleHints()
    return hints.colorScheme() == Qt.ColorScheme.Dark


# ---------------------------------------------------------------------------
# Text size
# ---------------------------------------------------------------------------

MIN_SCALE, MAX_SCALE, SCALE_STEP = 0.7, 2.0, 0.1
_scale = 1.0


def set_scale(s: float) -> float:
    global _scale
    _scale = round(min(max(float(s), MIN_SCALE), MAX_SCALE), 2)
    return _scale


def scale() -> float:
    return _scale


def scaled(px: float) -> int:
    return round(px * _scale)


def sized(widget: QWidget, setter: str, px: int) -> None:
    """widget.<setter>(px) for a size that has to grow with the text (see rescale)."""
    widget.setProperty("sizes", {**(widget.property("sizes") or {}), setter: px})
    getattr(widget, setter)(scaled(px))


def size_columns(table: QTableWidget, widths: dict[int, int]) -> None:
    table.setProperty("columns", {str(c): w for c, w in widths.items()})
    for c, w in widths.items():
        table.setColumnWidth(c, scaled(w))
    table.verticalHeader().setDefaultSectionSize(max(36, scaled(36)))   # padding does not shrink


def rescale(root: QWidget) -> None:
    """Apply the current text scale to all sizes set with sized() / size_columns()."""
    for w in root.findChildren(QWidget):
        for setter, px in (w.property("sizes") or {}).items():
            getattr(w, setter)(scaled(px))
    for table in root.findChildren(QTableWidget):
        cols = table.property("columns")
        if cols:
            size_columns(table, {int(c): w for c, w in cols.items()})


def stylesheet(t: dict) -> str:
    """The Qt stylesheet; all font sizes (pt) follow the text scale."""
    return re.sub(r"(\d+(?:\.\d+)?)pt", lambda m: f"{float(m[1]) * _scale:.2f}pt", _stylesheet(t))


def _stylesheet(t: dict) -> str:
    return f"""
    QWidget {{ background: {t['bg']}; color: {t['text']}; font-family: "Segoe UI Variable Text", "Segoe UI";
               font-size: 10pt; }}
    QToolTip {{ background: {t['surface2']}; color: {t['text']}; border: 1px solid {t['border']};
                padding: 6px; border-radius: 6px; }}
    QLabel {{ background: transparent; }}
    QLabel[role="title"] {{ font-size: 22pt; font-weight: 600; }}
    QLabel[role="subtitle"] {{ color: {t['muted']}; font-size: 11pt; }}
    QLabel[role="muted"] {{ color: {t['muted']}; }}
    QLabel[role="alert"] {{ color: {t['danger']}; font-weight: 600; }}
    QLabel[role="section"] {{ color: {t['muted']}; font-size: 8.5pt; font-weight: 600;
                              letter-spacing: 1px; }}
    QLabel[role="filename"] {{ font-size: 11pt; font-weight: 600; }}
    QLabel[role="chip"] {{ border-radius: 10px; padding: 2px 10px; font-size: 9pt;
                           background: {t['surface2']}; color: {t['muted']}; }}
    QLabel[role="chip"][state="ok"] {{ color: {t['success']}; }}
    QLabel[role="chip"][state="busy"] {{ color: {t['accent']}; }}
    QLabel[role="chip"][state="warn"] {{ color: {t['warning']}; }}
    QLabel[role="chip"][state="error"] {{ color: {t['danger']}; }}

    QFrame[role="card"] {{ background: {t['surface']}; border: 1px solid {t['border']};
                           border-radius: 10px; }}
    /* ".QWidget" = plain containers only. A plain "QWidget" selector would also make the
       popups of combo boxes and menus inside cards/bars transparent, which renders black. */
    QFrame[role="card"] .QWidget, QFrame[role="card"] QToolButton {{ background: transparent; }}
    QFrame[role="bar"] {{ background: {t['surface']}; border-bottom: 1px solid {t['border']}; }}
    QFrame[role="bar"] .QWidget, QFrame[role="bar"] QToolButton {{ background: transparent; }}
    QFrame[role="sidebar"] {{ background: {t['bg']}; }}

    QToolButton[role="sectionHeader"] {{ border: none; font-weight: 600; font-size: 10pt;
                                         padding: 8px 4px; text-align: left; }}
    QToolButton[role="help"] {{ border: 1px solid {t['border']}; border-radius: 6px; padding: 0px;
                                color: {t['muted']}; font-size: 9.5pt; font-weight: 600; }}
    QToolButton[role="help"]:hover {{ color: {t['accent']}; border: 1px solid {t['accent']}; }}
    QLabel[role="helpTitle"] {{ font-size: 14pt; font-weight: 600; }}
    QTextBrowser[role="help"] {{ background: transparent; border: none; }}
    QPushButton[role="clear"] {{ padding: 0px; font-size: 13pt; }}
    QToolButton[role="sectionHeader"]:hover {{ color: {t['accent']}; }}

    QPushButton {{ background: {t['surface2']}; border: 1px solid {t['border']}; border-radius: 8px;
                   padding: 7px 14px; }}
    QPushButton:hover {{ background: {t['hover']}; }}
    QPushButton:disabled {{ color: {t['muted']}; background: {t['surface']}; }}
    QPushButton[role="primary"] {{ background: {t['accent']}; color: {t['accent_text']};
                                   border: 1px solid {t['accent']}; font-weight: 600; }}
    QPushButton[role="primary"]:hover {{ background: {t['accent_hover']}; }}
    QPushButton[role="primary"]:disabled {{ background: {t['hover']}; border-color: {t['border']};
                                            color: {t['muted']}; }}
    QPushButton[role="danger"] {{ color: {t['danger']}; }}
    QPushButton[role="hero"] {{ background: {t['accent']}; color: {t['accent_text']}; border: none;
                                font-size: 12pt; font-weight: 600; padding: 14px 28px; border-radius: 10px; }}
    QPushButton[role="hero"]:hover {{ background: {t['accent_hover']}; }}
    QPushButton[role="heroSecondary"] {{ font-size: 12pt; font-weight: 600; padding: 13px 26px;
                                         border-radius: 10px; }}
    QPushButton[role="link"] {{ background: transparent; border: none; text-align: left;
                                padding: 8px 10px; border-radius: 6px; }}
    QPushButton[role="link"]:hover {{ background: {t['hover']}; }}
    QPushButton[role="swatch"] {{ padding: 0; border-radius: 6px; min-height: 26px; }}

    QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{ background: {t['surface2']}; border: 1px solid {t['border']};
                                      border-radius: 6px; padding: 4px 8px; min-height: 22px;
                                      selection-background-color: {t['accent']}; }}
    QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{ border: 1px solid {t['accent']}; }}
    QLineEdit[invalid="true"] {{ border: 1px solid {t['danger']}; }}
    QLineEdit:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled, QComboBox:disabled {{ color: {t['muted']}; }}
    QComboBox::drop-down {{ border: none; width: 22px; }}
    QComboBox QAbstractItemView {{ background: {t['surface']}; border: 1px solid {t['border']};
                                   selection-background-color: {t['hover']}; selection-color: {t['text']};
                                   outline: none; padding: 4px; }}
    QSpinBox::up-button, QSpinBox::down-button, QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{ width: 0; border: none; }}
    QListWidget {{ background: {t['surface2']}; border: 1px solid {t['border']}; border-radius: 6px; padding: 4px; }}
    QListWidget::item {{ padding: 6px; border-radius: 4px; }}
    QListWidget::item:selected {{ background: {t['hover']}; color: {t['text']}; }}
    QListWidget[role="recent"] {{ background: transparent; border: none; padding: 0; }}
    QListWidget[role="recent"]::item {{ padding: 7px 10px; }}
    QListWidget[role="recent"]::item:hover {{ background: {t['hover']}; }}
    QListWidget[role="nav"] {{ background: transparent; border: none; font-size: 10.5pt; }}
    QListWidget[role="nav"]::item {{ padding: 9px 12px; }}
    QListWidget[role="nav"]::item:selected {{ background: {t['surface']}; color: {t['accent']}; font-weight: 600; }}
    QProgressBar {{ background: {t['hover']}; border: none; border-radius: 3px; max-height: 6px; }}
    QProgressBar::chunk {{ background: {t['accent']}; border-radius: 3px; }}

    QCheckBox {{ spacing: 8px; background: transparent; }}
    QCheckBox::indicator {{ width: 34px; height: 18px; border-radius: 9px; background: {t['hover']};
                            border: 1px solid {t['border']}; }}
    QCheckBox::indicator:checked {{ background: {t['accent']}; border: 1px solid {t['accent']}; }}

    QSlider {{ background: transparent; }}
    QSlider::groove:horizontal {{ height: 4px; background: {t['hover']}; border-radius: 2px; }}
    QSlider::sub-page:horizontal {{ background: {t['accent']}; border-radius: 2px; }}
    QSlider::handle:horizontal {{ background: {t['text']}; width: 14px; height: 14px; margin: -6px 0;
                                  border-radius: 7px; }}

    QTabWidget::pane {{ border: none; }}
    QTabBar::tab {{ background: transparent; color: {t['muted']}; padding: 8px 16px;
                    border-bottom: 2px solid transparent; }}
    QTabBar::tab:selected {{ color: {t['text']}; border-bottom: 2px solid {t['accent']}; }}
    QTabBar::tab:hover {{ color: {t['text']}; }}

    QPlainTextEdit {{ background: {t['log_bg']}; border: 1px solid {t['border']}; border-radius: 8px;
                      font-family: "Cascadia Mono", Consolas, monospace; font-size: 9pt; padding: 6px; }}
    QTableWidget {{ background: {t['surface2']}; border: 1px solid {t['border']}; border-radius: 6px;
                    gridline-color: {t['border']}; }}
    QHeaderView::section {{ background: {t['surface']}; color: {t['muted']}; border: none; padding: 4px; }}

    QScrollArea {{ border: none; }}
    QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
    QScrollBar::handle:vertical {{ background: {t['hover']}; border-radius: 4px; min-height: 30px; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
    QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
    QScrollBar::handle:horizontal {{ background: {t['hover']}; border-radius: 4px; min-width: 30px; }}
    QSplitter::handle {{ background: {t['bg']}; }}
    QMenu {{ background: {t['surface']}; color: {t['text']}; border: 1px solid {t['border']}; padding: 4px; }}
    QMenu::item {{ background: transparent; color: {t['text']}; padding: 6px 18px; }}
    QMenu::item:selected {{ background: {t['hover']}; }}
    QMenu::separator {{ height: 1px; background: {t['border']}; margin: 4px 8px; }}
    """


def palette(t: dict) -> QPalette:
    p = QPalette()
    p.setColor(QPalette.Window, QColor(t["bg"]))
    p.setColor(QPalette.WindowText, QColor(t["text"]))
    p.setColor(QPalette.Base, QColor(t["surface2"]))
    p.setColor(QPalette.Text, QColor(t["text"]))
    p.setColor(QPalette.Button, QColor(t["surface2"]))
    p.setColor(QPalette.ButtonText, QColor(t["text"]))
    p.setColor(QPalette.Highlight, QColor(t["accent"]))
    p.setColor(QPalette.HighlightedText, QColor(t["accent_text"]))
    p.setColor(QPalette.PlaceholderText, QColor(t["muted"]))
    return p
