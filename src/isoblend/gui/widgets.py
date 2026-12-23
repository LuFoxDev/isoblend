"""Form widgets bound to keys of the raw config dict."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QLocale, QPointF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from isoblend.gui import state, theme

PathLike = str | Callable[[], str]


def _p(path: PathLike) -> str:
    return path() if callable(path) else path


class ColorButton(QPushButton):
    changed = Signal(list)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setProperty("role", "swatch")
        theme.sized(self, "setFixedWidth", 46)
        self._rgba = [1.0, 1.0, 1.0, 1.0]
        self.clicked.connect(self._pick)

    def set_rgba(self, rgba) -> None:
        rgba = list(rgba) + [1.0] * (4 - len(rgba))
        self._rgba = [float(c) for c in rgba[:4]]
        c = QColor.fromRgbF(*[min(max(v, 0.0), 1.0) for v in self._rgba[:3]])
        self.setStyleSheet(f"QPushButton {{ background: {c.name()}; border: 1px solid #8888; }}")

    def rgba(self) -> list[float]:
        return list(self._rgba)

    def _pick(self) -> None:
        c = QColorDialog.getColor(QColor.fromRgbF(*self._rgba[:3]), self, "Colour")
        if c.isValid():
            self.set_rgba([round(c.redF(), 4), round(c.greenF(), 4), round(c.blueF(), 4), self._rgba[3]])
            self.changed.emit(self.rgba())


def float_box(lo=-1e9, hi=1e9, decimals=4, step=0.1) -> QDoubleSpinBox:
    w = QDoubleSpinBox()
    w.setLocale(QLocale.c())               # decimal point, as in the JSON config
    w.setRange(lo, hi)
    w.setDecimals(decimals)
    w.setSingleStep(step)
    w.setKeyboardTracking(False)
    w.setButtonSymbols(QDoubleSpinBox.NoButtons)
    return w


def fit_columns(table, fixed: dict[int, int]) -> None:
    """Column 0 stretches, the others get fixed widths (cell widgets need the room)."""
    from PySide6.QtWidgets import QHeaderView

    h = table.horizontalHeader()
    h.setSectionResizeMode(0, QHeaderView.Stretch)
    for col in fixed:
        h.setSectionResizeMode(col, QHeaderView.Fixed)
    theme.size_columns(table, fixed)


def int_box(lo=0, hi=100000) -> QSpinBox:
    w = QSpinBox()
    w.setRange(lo, hi)
    w.setKeyboardTracking(False)
    w.setButtonSymbols(QSpinBox.NoButtons)
    return w


class OptionalFloat(QLineEdit):
    """A float or empty (None)."""

    def __init__(self, placeholder="auto"):
        super().__init__()
        self.setPlaceholderText(placeholder)
        self._shown: tuple[str, float | None] = ("", None)

    def value(self):
        t = self.text().strip()
        if t == self._shown[0]:
            return self._shown[1]          # not edited: keep the digits the display rounds off
        if not t:
            return None
        try:
            return float(t)
        except ValueError:
            return None

    def set_value(self, v) -> None:
        self._shown = ("" if v is None else f"{v:g}", v)
        self.setText(self._shown[0])


class FloatList(QLineEdit):
    """Comma-separated floats."""

    def value(self) -> list[float] | None:
        try:
            vals = [float(p) for p in self.text().replace(";", ",").split(",") if p.strip()]
        except ValueError:
            return None
        return vals or None

    def set_value(self, v) -> None:
        self.setText(", ".join(f"{x:g}" for x in (v or [])))


class PathEdit(QWidget):
    changed = Signal(str)

    def __init__(self, filter_: str = "All files (*)", directory: bool = False, placeholder: str = ""):
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.edit = QLineEdit()
        self.edit.setPlaceholderText(placeholder)
        btn = QPushButton("Browse")
        btn.setToolTip("Choose a file")
        clear = QPushButton("×")
        clear.setToolTip("Clear")
        clear.setProperty("role", "clear")
        theme.sized(clear, "setFixedWidth", 32)
        lay.addWidget(self.edit, 1)
        lay.addWidget(btn)
        lay.addWidget(clear)
        self._filter, self._dir = filter_, directory
        btn.clicked.connect(self._browse)
        clear.clicked.connect(lambda: (self.edit.setText(""), self.changed.emit("")))
        self.edit.editingFinished.connect(lambda: self.changed.emit(self.edit.text().strip()))

    def _browse(self) -> None:
        start = self.edit.text() or ""
        if self._dir:
            p = QFileDialog.getExistingDirectory(self, "Folder", start)
        else:
            p, _ = QFileDialog.getOpenFileName(self, "File", start, self._filter)
        if p:
            self.edit.setText(p)
            self.changed.emit(p)

    def text(self) -> str:
        return self.edit.text().strip()

    def setText(self, t: str) -> None:  # noqa: N802 (Qt naming)
        self.edit.setText(t or "")


def help_button(key: str) -> QToolButton:
    b = QToolButton()
    b.setText("?")
    b.setToolTip("Explain these settings")
    b.setProperty("role", "help")
    b.setCursor(Qt.PointingHandCursor)
    theme.sized(b, "setFixedWidth", 24)
    theme.sized(b, "setFixedHeight", 24)
    b.clicked.connect(lambda: b.window().show_help(key))
    return b


def card(title: str, help_key: str) -> tuple[QFrame, QFormLayout]:
    """A titled box; its "?" button shows section help_key of isoblend/help/options.md."""
    frame = QFrame()
    frame.setProperty("role", "card")
    outer = QVBoxLayout(frame)
    outer.setContentsMargins(14, 10, 14, 12)
    head = QHBoxLayout()
    lab = QLabel(title.upper())
    lab.setProperty("role", "section")
    head.addWidget(lab)
    head.addStretch(1)
    head.addWidget(help_button(help_key))
    outer.addLayout(head)
    form = QFormLayout()
    form.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
    form.setHorizontalSpacing(14)
    form.setVerticalSpacing(8)
    outer.addLayout(form)
    return frame, form


def hint(text: str) -> QLabel:
    lab = QLabel(text)
    lab.setWordWrap(True)
    lab.setProperty("role", "muted")
    return lab


def row(*widgets, stretch_last=False) -> QWidget:
    w = QWidget()
    lay = QHBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 0)
    for i, x in enumerate(widgets):
        if isinstance(x, str):
            x = QLabel(x)
        lay.addWidget(x, 1 if (stretch_last and i == len(widgets) - 1) else 0)
    if not stretch_last:
        lay.addStretch(1)
    return w


class Picture(QWidget):
    """An image, as large as the widget allows (sharp on scaled displays), or a text while there is none."""

    def __init__(self, text: str = ""):
        super().__init__()
        self._text = text
        self._image = QPixmap()
        self._scaled = QPixmap()
        self._scaled_for = QSize()
        self.setMinimumSize(200, 180)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def set_image(self, image: QPixmap) -> None:
        self._image, self._scaled_for = image, QSize()
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        painter = QPainter(self)
        if self._image.isNull():
            painter.drawText(self.rect(), Qt.AlignCenter | Qt.TextWordWrap, self._text)
            return
        dpr = self.devicePixelRatioF()
        size = self._image.size().scaled(self.size() * dpr, Qt.KeepAspectRatio)
        if self._scaled_for != size:
            self._scaled = self._image.scaled(size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self._scaled_for = size
        self._scaled.setDevicePixelRatio(dpr)
        shown = self._scaled.deviceIndependentSize()
        painter.drawPixmap(QPointF((self.width() - shown.width()) / 2,
                                   (self.height() - shown.height()) / 2), self._scaled)


class Page(QScrollArea):
    """A scrollable settings page; bind() connects widgets to config keys."""

    changed = Signal(str)          # the key that changed

    def __init__(self, window):
        super().__init__()
        self.window = window
        self.setWidgetResizable(True)
        inner = QWidget()
        self.box = QVBoxLayout(inner)
        self.box.setContentsMargins(14, 14, 14, 14)
        self.box.setSpacing(12)
        self.setWidget(inner)
        self._bindings: list[tuple] = []
        self._updating = False

    @property
    def raw(self) -> dict:
        return self.window.raw

    def finish(self) -> None:
        self.box.addStretch(1)

    def bind(self, widget, path: PathLike, kind: str = "auto", on_change=None):
        """kind: float, int, str, bool, combo, color, floats, optfloat, path."""
        if kind == "auto":
            kind = {QDoubleSpinBox: "float", QSpinBox: "int", QCheckBox: "bool", QComboBox: "combo",
                    ColorButton: "color", FloatList: "floats", OptionalFloat: "optfloat",
                    PathEdit: "path", QLineEdit: "str"}[type(widget)]
        self._bindings.append((widget, path, kind))

        def push(*_):
            if self._updating:
                return
            value = self._read(widget, kind)
            if kind == "floats" and value is None:
                widget.setProperty("invalid", True)
                widget.style().polish(widget)
                return
            if kind == "floats":
                widget.setProperty("invalid", False)
                widget.style().polish(widget)
            key = _p(path)
            state.put(self.raw, key, value)
            if on_change:
                on_change(value)
            self.changed.emit(key)

        sig = {"float": "valueChanged", "int": "valueChanged", "bool": "toggled", "combo": "currentIndexChanged",
               "color": "changed", "floats": "editingFinished", "optfloat": "editingFinished",
               "path": "changed", "str": "editingFinished"}[kind]
        getattr(widget, sig).connect(push)
        return widget

    @staticmethod
    def _read(w, kind):
        if kind in ("float", "int"):
            return w.value()
        if kind == "bool":
            return w.isChecked()
        if kind == "combo":
            return w.currentData() if w.currentData() is not None else w.currentText()
        if kind == "color":
            return w.rgba()
        if kind in ("floats", "optfloat"):
            return w.value()
        return w.text().strip() or None

    def refresh(self) -> None:
        """Config → widgets."""
        self._updating = True
        try:
            for w, path, kind in self._bindings:
                v = state.get(self.raw, _p(path))
                w.blockSignals(True)
                try:
                    if kind == "float":
                        w.setValue(float(v) if v is not None else 0.0)
                    elif kind == "int":
                        w.setValue(int(v) if v is not None else 0)
                    elif kind == "bool":
                        w.setChecked(bool(v))
                    elif kind == "combo":
                        idx = w.findData(v)
                        if idx < 0:
                            idx = w.findText(str(v)) if v is not None else -1
                        w.setCurrentIndex(max(idx, 0))
                    elif kind == "color":
                        if v:
                            w.set_rgba(v)
                    elif kind in ("floats", "optfloat"):
                        w.set_value(v)
                    else:
                        w.setText("" if v is None else str(v))
                finally:
                    w.blockSignals(False)
            self.after_refresh()
        finally:
            self._updating = False

    def after_refresh(self) -> None:
        pass


def combo(items) -> QComboBox:
    """items: list of values or (label, value) pairs."""
    w = QComboBox()
    for it in items:
        label, value = it if isinstance(it, tuple) else (str(it), it)
        w.addItem(label, value)
    return w
