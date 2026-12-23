"""The rendered images, shown in place of the 3D preview."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSlider, QToolButton, QVBoxLayout, QWidget

from isoblend.gui.widgets import Picture


class RenderView(QWidget):
    """Frames of the last render. While it runs, the newest frame is shown unless an older one was chosen."""

    def __init__(self, open_result, open_folder):
        super().__init__()
        self.frames: list[str] = []
        self._new_run = True
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.picture = Picture("No render yet.\nQuick render and Render show their images here.")
        lay.addWidget(self.picture, 1)
        ctl = QHBoxLayout()
        self.play = QToolButton()
        self.play.setText("▶")
        self.play.setCheckable(True)
        self.play.toggled.connect(self._play)
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(0, 0)
        self.slider.valueChanged.connect(lambda _: self._show())
        self.label = QLabel("")
        self.label.setProperty("role", "muted")
        ctl.addWidget(self.play)
        ctl.addWidget(self.slider, 1)
        ctl.addWidget(self.label)
        lay.addLayout(ctl)
        ctl = QHBoxLayout()
        self.open_result = QPushButton("Open result")
        self.open_result.clicked.connect(open_result)
        self.open_folder = QPushButton("Open folder")
        self.open_folder.clicked.connect(open_folder)
        ctl.addStretch(1)
        ctl.addWidget(self.open_result)
        ctl.addWidget(self.open_folder)
        lay.addLayout(ctl)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._step)
        self.open_result.setEnabled(False)
        self._controls()

    def begin(self, fps: float) -> None:
        """A render starts: the previous images stay until its first frame is there."""
        self._new_run = True
        self.open_result.setEnabled(False)
        self.timer.setInterval(max(15, round(1000 / max(fps, 1))))

    def add_frame(self, path: str) -> bool:
        """Show a frame that was just written; True if it is the first one of this render."""
        first = self._new_run
        latest = first or self.slider.value() == len(self.frames) - 1
        self._new_run = False
        frames = [path] if first else self.frames + [path]
        self._set(frames, len(frames) - 1 if latest and not self.play.isChecked() else self.slider.value())
        return first

    def finish(self, frames: list[str]) -> None:
        """The final files (a single image is moved when the render ends)."""
        self._new_run = False
        self.open_result.setEnabled(True)
        if frames:
            self._set(frames, min(self.slider.value(), len(frames) - 1))

    def _set(self, frames: list[str], i: int) -> None:
        changed = i >= len(self.frames) or self.frames[i] != frames[i] or i != self.slider.value()
        self.frames = frames
        self.slider.blockSignals(True)
        self.slider.setRange(0, len(frames) - 1)
        self.slider.setValue(i)
        self.slider.blockSignals(False)
        self._controls()
        self._show(load=changed)

    def _controls(self) -> None:
        several = len(self.frames) > 1
        for w in (self.play, self.slider):
            w.setVisible(several)
        if not several:
            self.play.setChecked(False)

    def _show(self, load: bool = True) -> None:
        if not self.frames:
            return
        i = self.slider.value()
        path = Path(self.frames[i])
        if load:
            pix = QPixmap(str(path))
            if not pix.isNull():
                self.picture.set_image(pix)
        if len(self.frames) > 1:
            self.label.setText(f"frame {i + 1}/{len(self.frames)}")
        else:
            self.label.setText("single image")
        self.label.setToolTip(str(path))

    def _play(self, on: bool) -> None:
        self.play.setText("❚❚" if on else "▶")
        if on:
            self.timer.start()
        else:
            self.timer.stop()

    def _step(self) -> None:
        if self.isVisible() and self.frames:
            self.slider.setValue((self.slider.value() + 1) % len(self.frames))
