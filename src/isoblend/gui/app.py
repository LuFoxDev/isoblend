"""
isoblend GUI: open a data file or a config, adjust the settings with a live 3D
preview (same pipeline as the render), render with Blender.

    isoblend gui [file.json | data.xmf]
"""

from __future__ import annotations

import copy
import json
import os
import sys
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QLocale, QPoint, QSettings, Qt, QTimer, QUrl
from PySide6.QtGui import (
    QDesktopServices,
    QFont,
    QFontMetrics,
    QGuiApplication,
    QIcon,
    QKeySequence,
    QPixmap,
    QShortcut,
)
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSlider,
    QSplitter,
    QStackedWidget,
    QTabBar,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from isoblend.gui import state, theme
from isoblend.gui.dialogs import HelpPanel, ResultDialog
from isoblend.gui.engine import PreviewEngine, run_task, warm_up
from isoblend.gui.pages import (
    DATA_FILTER,
    AnimationPage,
    CoordinatesPage,
    DataPage,
    GeometryPage,
    IsosurfacePage,
    RenderPage,
    ScenePage,
)
from isoblend.gui.render_view import RenderView
from isoblend.gui.runner import RenderRunner
from isoblend.gui.widgets import Picture

CONFIG_FILTER = "isoblend config (*.json);;All files (*)"
CASE_FILTER = "FELiCS settings (*.json);;All files (*)"
MAX_RECENT = 10


def _kind(path: str) -> str:
    """"data", "config" or "FELiCS case" (for the recent list)."""
    if not path.lower().endswith(".json"):
        return "data"
    from isoblend.felics import is_settings

    try:
        return "FELiCS case" if is_settings(json.loads(Path(path).read_text(encoding="utf-8"))) else "config"
    except (OSError, ValueError):
        return "config"


def _settings() -> QSettings:
    return QSettings("isoblend", "isoblend")


def text_size_buttons(window) -> list[QToolButton]:
    out = []
    for text, tip, step in (("A−", "Smaller text (Ctrl −)", -1), ("A+", "Larger text (Ctrl +)", 1)):
        b = QToolButton()
        b.setText(text)
        b.setToolTip(tip + "; Ctrl 0 resets")
        b.clicked.connect(lambda _=False, d=step: window.change_text_size(d))
        out.append(b)
    return out


# ---------------------------------------------------------------------------
# Start page
# ---------------------------------------------------------------------------

class Logo(Picture):
    """The logo, as large as the widget allows."""

    def __init__(self):
        super().__init__()
        self.set_image(QPixmap(str(Path(__file__).with_name("logo.png"))))
        self.setAccessibleName("isoblend")


class StartPage(QWidget):
    """Left: what to open and the recent files; right: the logo."""

    def __init__(self, window):
        super().__init__()
        self.window = window
        outer = QVBoxLayout(self)
        outer.setContentsMargins(56, 24, 40, 32)
        head = QHBoxLayout()
        head.addStretch(1)
        for b in text_size_buttons(window):
            head.addWidget(b)
        outer.addLayout(head)

        column = QWidget()
        col = QVBoxLayout(column)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(10)
        title = QLabel("Ray-traced isosurfaces of flow modes and fields")
        title.setProperty("role", "title")
        title.setWordWrap(True)
        sub = QLabel("Open your data, adjust it in a live 3D preview, render it with Blender.")
        sub.setProperty("role", "subtitle")
        sub.setWordWrap(True)
        col.addStretch(1)
        col.addWidget(title)
        col.addWidget(sub)
        col.addSpacing(18)

        for text, role, tip, action in (
            ("Open Data file (.xmf, .h5, .vtu)", "hero",
             "FELiCS modes (.xmf / .h5: LSA, resolvent response + forcing, input-output) or VTU files "
             "(2D or 3D, real or complex)", lambda: self.window.open_data()),
            ("Open FELiCS config file (.json)", "heroSecondary",
             "The settings .json of a FELiCS run; lists its modes", lambda: self.window.open_case()),
            ("Open previous isoblend run (.json)", "heroSecondary",
             "The config.json in the folder of an earlier render, or a config you saved",
             lambda: self.window.open_config()),
        ):
            button = QPushButton(text)
            button.setProperty("role", role)
            button.setToolTip(tip)
            button.clicked.connect(action)
            col.addWidget(button)
        lab = QLabel("Or drop a file onto this window. For a single FELiCS mode, the settings next to its output "
                     "folder are found automatically (coordinate system, m, mesh, boundaries).")
        lab.setWordWrap(True)
        lab.setProperty("role", "muted")
        col.addWidget(lab)
        col.addSpacing(18)

        self.recent_title = QLabel("RECENT")
        self.recent_title.setProperty("role", "section")
        col.addWidget(self.recent_title)
        self.recent = QListWidget()
        self.recent.setProperty("role", "recent")
        self.recent.setTextElideMode(Qt.ElideMiddle)
        self.recent.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.recent.itemActivated.connect(lambda it: self.window.open_any(it.data(Qt.UserRole)))
        self.recent.itemClicked.connect(lambda it: self.window.open_any(it.data(Qt.UserRole)))
        col.addWidget(self.recent, 6)
        col.addStretch(1)

        body = QHBoxLayout()
        body.setSpacing(48)
        scroll = QScrollArea()                 # large text in a small window: scroll, do not cut off
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setWidget(column)
        theme.sized(scroll, "setMinimumWidth", 400)
        theme.sized(scroll, "setMaximumWidth", 560)
        body.addWidget(scroll, 2)
        body.addWidget(Logo(), 3)
        outer.addLayout(body, 1)

    def set_recent(self, paths: list[str]) -> None:
        self.recent.clear()
        for p in paths:
            item = QListWidgetItem(f"{Path(p).name}\n{_kind(p)}  ·  {Path(p).parent}")
            item.setData(Qt.UserRole, p)
            item.setToolTip(p)
            self.recent.addItem(item)
        self.recent_title.setVisible(bool(paths))
        self.recent.setVisible(bool(paths))


# ---------------------------------------------------------------------------
# Main window
# ---------------------------------------------------------------------------

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        # numbers as in the JSON config (decimal point), whatever the system locale
        QLocale.setDefault(QLocale(QLocale.C))
        self.setWindowTitle("isoblend")
        self.resize(1500, 920)
        self.setAcceptDrops(True)
        self.raw: dict = {}
        self.config_path: Path | None = None
        self.base_dir: Path = Path.cwd()
        self.modified = False
        self.meshes: dict[str, object] = {}         # path → MeshData (probe)
        self._boundaries: tuple[list, str] | None = None
        self.last_result = None
        self.engine = PreviewEngine(self._log_threadsafe)
        self._busy = False
        self._pending = False
        self._dirty = True              # settings changed since the shown preview was requested
        self._filling = False           # the other frames are being computed in the background
        self._data_id = self._request_id = 0
        self.dark = theme.system_is_dark()
        theme.set_scale(_settings().value("text_scale", 1.0, float))
        self.help_panel: HelpPanel | None = None
        self._render_view: dict | None = None      # what the render camera sees (physical coordinates)
        self._framed_first = True                  # … found from the first frame, as in the render
        self.blender_exe = _settings().value("blender_exe", "", str) or None
        self.blender_label = QLabel("looking for Blender …")
        self.blender_label.setProperty("role", "muted")
        self.blender_label.setWordWrap(True)

        self.stack = QStackedWidget()
        self.start = StartPage(self)
        self.stack.addWidget(self.start)
        self.stack.addWidget(self._build_workspace())
        self.setCentralWidget(self.stack)

        self.runner = RenderRunner(self)
        self.runner.line.connect(self.log)
        self.runner.progress.connect(self._progress)
        self.runner.frame_written.connect(self._frame_written)
        self.runner.finished.connect(self._render_finished)

        self.debounce = QTimer(self)
        self.debounce.setSingleShot(True)
        self.debounce.setInterval(500)
        self.debounce.timeout.connect(self.update_preview)
        self.play_timer = QTimer(self)
        self.play_timer.setInterval(60)
        self.play_timer.timeout.connect(self._play_step)

        for keys, step in ((QKeySequence.ZoomIn, 1), (QKeySequence.ZoomOut, -1), ("Ctrl+0", 0)):
            for seq in QKeySequence.keyBindings(keys) if not isinstance(keys, str) else [QKeySequence(keys)]:
                QShortcut(seq, self, activated=lambda d=step: self.change_text_size(d))

        self.apply_theme()
        self._fit_left()
        self._refresh_recent()
        run_task(self._find_blender, done=self._blender_found)
        run_task(warm_up)

    # --- layout -----------------------------------------------------------

    def _build_workspace(self) -> QWidget:
        root = QWidget()
        lay = QVBoxLayout(root)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        bar = QFrame()
        bar.setProperty("role", "bar")
        b = QHBoxLayout(bar)
        b.setContentsMargins(12, 8, 12, 8)
        home = QToolButton()
        home.setText("⌂")
        home.setToolTip("Start page")
        home.clicked.connect(lambda: self.stack.setCurrentIndex(0))
        self.file_label = QLabel("")
        self.file_label.setProperty("role", "filename")
        self.status = QLabel("")
        self.status.setProperty("role", "chip")
        b.addWidget(home)
        b.addWidget(self.file_label)
        b.addWidget(self.status)
        b.addStretch(1)
        open_btn = QPushButton("Open")
        menu = QMenu(open_btn)
        menu.addAction("Data file (.xmf, .h5, .vtu)…", lambda: self.open_data())
        menu.addAction("FELiCS config file (.json)…", lambda: self.open_case())
        menu.addAction("Previous isoblend run (.json)…", lambda: self.open_config())
        open_btn.setMenu(menu)
        save = QPushButton("Save")
        save.clicked.connect(self.save)
        save_as = QPushButton("Save as…")
        save_as.clicked.connect(self.save_as)
        self.quick_btn = QPushButton("Quick render")
        self.quick_btn.setToolTip("16 samples, half resolution, at most 12 frames")
        self.quick_btn.clicked.connect(lambda: self.render(quick=True))
        self.render_btn = QPushButton("Render")
        self.render_btn.setProperty("role", "primary")
        self.render_btn.clicked.connect(lambda: self.render(quick=False))
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setProperty("role", "danger")
        self.cancel_btn.clicked.connect(self.runner_cancel)
        self.cancel_btn.hide()
        theme_btn = QToolButton()
        theme_btn.setText("◐")
        theme_btn.setToolTip("Light / dark")
        theme_btn.clicked.connect(self.toggle_theme)
        for w in (open_btn, save, save_as, self.quick_btn, self.render_btn, self.cancel_btn,
                  *text_size_buttons(self), theme_btn):
            b.addWidget(w)
        lay.addWidget(bar)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.hide()
        lay.addWidget(self.progress)

        split = QSplitter(Qt.Horizontal)
        # navigation + pages
        left = QWidget()
        ll = QHBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.setSpacing(0)
        self.nav = QListWidget()
        self.nav.setProperty("role", "nav")
        self.nav.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.pages_stack = QStackedWidget()
        self.pages = [DataPage(self), CoordinatesPage(self), IsosurfacePage(self), GeometryPage(self),
                      AnimationPage(self), ScenePage(self), RenderPage(self)]
        for p in self.pages:
            self.nav.addItem(p.title)
            self.pages_stack.addWidget(p)
            p.changed.connect(self._changed)
        self.nav.currentRowChanged.connect(self._page)
        ll.addWidget(self.nav)
        ll.addWidget(self.pages_stack, 1)
        self.left, self.split = left, split
        split.addWidget(left)

        # preview or rendered images, log
        right = QSplitter(Qt.Vertical)
        area = QWidget()
        al = QVBoxLayout(area)
        al.setContentsMargins(8, 2, 8, 0)
        self.view_tabs = QTabBar()
        self.view_tabs.setDrawBase(False)
        self.view_tabs.setExpanding(False)
        self.view_tabs.addTab("Preview")
        self.view_tabs.addTab("Render")
        al.addWidget(self.view_tabs)
        self.views = QStackedWidget()
        al.addWidget(self.views, 1)
        self.view_tabs.currentChanged.connect(self.views.setCurrentIndex)
        view = QWidget()
        vl = QVBoxLayout(view)
        vl.setContentsMargins(0, 0, 0, 0)
        from isoblend.gui.preview import Preview

        self.preview = Preview(view)
        vl.addWidget(self.preview.interactor, 1)
        ctl = QHBoxLayout()
        self.play = QToolButton()
        self.play.setText("▶")
        self.play.setCheckable(True)
        self.play.toggled.connect(lambda on: (self.play_timer.start() if on else self.play_timer.stop(),
                                              self.play.setText("❚❚" if on else "▶")))
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(0, 0)
        self.slider.valueChanged.connect(self._frame_moved)
        self.frame_label = QLabel("")
        self.frame_label.setProperty("role", "muted")
        self.res_combo = QComboBox()
        for label, f in (("preview ¼", 0.25), ("preview ½", 0.5), ("preview full", 1.0)):
            self.res_combo.addItem(label, f)
        self.res_combo.setCurrentIndex(1)
        self.res_combo.setToolTip("Sampling resolution of the preview, relative to the render")
        self.res_combo.currentIndexChanged.connect(lambda _: self.update_preview())
        self.auto = QCheckBox("Auto")
        self.auto.setChecked(True)
        self.auto.setToolTip("Update the preview after every change")
        upd = QPushButton("Update")
        upd.clicked.connect(self.update_preview)
        self.view_warning = QLabel("⚠ Not the Render view")
        self.view_warning.setProperty("role", "alert")
        self.view_warning.setToolTip("The preview shows another view than the one that will be rendered")
        self.view_warning.hide()
        self.preview.view_moved.connect(self._show_view_warning)
        reset = QPushButton("Show Render view")
        reset.setToolTip("Show the view the render camera will use")
        reset.clicked.connect(self.view_changed)
        use = QPushButton("Use this view as Render view")
        use.setToolTip("Render from the current preview view")
        use.clicked.connect(self.use_preview_camera)
        for w in (self.play, self.slider, self.frame_label):
            ctl.addWidget(w, 1 if w is self.slider else 0)
        vl.addLayout(ctl)
        ctl = QHBoxLayout()
        for w in (self.res_combo, self.auto, upd):
            ctl.addWidget(w)
        ctl.addStretch(1)
        vl.addLayout(ctl)
        ctl = QHBoxLayout()                        # own row: the warning must not widen the window
        ctl.addStretch(1)
        ctl.addWidget(self.view_warning)
        ctl.addWidget(reset)
        ctl.addWidget(use)
        vl.addLayout(ctl)
        self.views.addWidget(view)
        self.render_view = RenderView(lambda: self._open(self.runner.result), self._open_folder)
        self.views.addWidget(self.render_view)
        right.addWidget(area)

        self.tabs = QTabWidget()
        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumBlockCount(5000)
        self.tabs.addTab(self.log_view, "Log")
        right.addWidget(self.tabs)
        right.setSizes([700, 170])
        split.addWidget(right)
        split.setStretchFactor(0, 0)               # a larger window enlarges the preview
        split.setStretchFactor(1, 1)
        split.setSizes([theme.scaled(640), 860])
        lay.addWidget(split, 1)
        self.nav.setCurrentRow(0)
        return root

    def apply_theme(self) -> None:
        t = theme.DARK if self.dark else theme.LIGHT
        QApplication.instance().setPalette(theme.palette(t))
        self.setStyleSheet(theme.stylesheet(t))
        if hasattr(self, "preview"):
            self.preview.set_theme(self.dark)

    def change_text_size(self, step: int) -> None:
        """One step larger (+1) or smaller (−1); 0 resets."""
        s = theme.set_scale(theme.scale() + step * theme.SCALE_STEP if step else 1.0)
        _settings().setValue("text_scale", s)
        self.apply_theme()
        theme.rescale(self)
        self._fit_left()

    def _fit_nav(self) -> int:
        """Make the menu as wide as its longest label (the selected one is semi-bold); returns the width."""
        self.nav.ensurePolished()
        font = self.nav.font()
        font.setWeight(QFont.DemiBold)
        text = max(QFontMetrics(font).horizontalAdvance(p.title) for p in self.pages)
        self.nav.setFixedWidth(text + 48)       # padding of the items and the list, and some air
        return text + 48

    def _fit_left(self) -> None:
        """Settings column: wide enough for every page at this text size, up to 55 % of the screen."""
        nav = self._fit_nav()
        w = min(max(theme.scaled(495) + nav, 480), int(0.55 * self.screen().availableGeometry().width()))
        self.left.setMinimumWidth(w)
        self.split.setSizes([w, max(sum(self.split.sizes()) - w, 1)])

    def show_help(self, key: str) -> None:
        if self.help_panel is None:
            self.help_panel = HelpPanel(self)
        self.help_panel.show_key(key, self.pages_stack.mapToGlobal(QPoint(self.pages_stack.width() + 16, 24)))

    def toggle_theme(self) -> None:
        self.dark = not self.dark
        self.apply_theme()

    # --- logging / status ---------------------------------------------------

    def log(self, line: str) -> None:
        self.log_view.appendPlainText(line)

    def _log_threadsafe(self, line: str) -> None:
        QTimer.singleShot(0, self, lambda: self.log(str(line)))

    def set_status(self, text: str, st: str = "") -> None:
        self.status.setText(text if len(text) <= 80 else text[:79] + "…")
        self.status.setToolTip(text)
        self.status.setProperty("state", st)
        self.status.style().polish(self.status)

    def _page(self, i: int) -> None:
        self.pages_stack.setCurrentIndex(i)
        self.pages[i].refresh()

    # --- opening ------------------------------------------------------------

    def _refresh_recent(self) -> None:
        recent = [p for p in _settings().value("recent", [], list) or [] if Path(p).exists()]
        self.start.set_recent(recent)

    def _remember(self, path: str) -> None:
        s = _settings()
        recent = [p for p in (s.value("recent", [], list) or []) if p != path]
        s.setValue("recent", [path] + recent[: MAX_RECENT - 1])
        self._refresh_recent()

    def open_any(self, path: str) -> None:
        if path.lower().endswith(".json"):
            self.open_config(path)
        else:
            self.open_data(path)

    def open_case(self, path: str = "") -> None:
        """Open a FELiCS settings file: choose one of its results, settings filled in from the case."""
        from isoblend.felics import list_modes, read_settings

        if not path:
            path, _ = QFileDialog.getOpenFileName(self, "Open FELiCS case", "", CASE_FILTER)
        if not path:
            return
        try:
            case = read_settings(path)
            modes = list_modes(case)
        except (OSError, ValueError, TypeError, AttributeError) as exc:
            self._failed("Could not read the FELiCS settings", str(exc))
            return
        real_modes = [m for m in modes if m.is_mode]
        if not modes:
            result = self._ask_for_result(case)
        elif len(real_modes) == 1:
            result = str(real_modes[0].path)
        else:
            dlg = ResultDialog(self, case, modes)
            result = dlg.path() if dlg.exec() else ""
        if result:
            self.log(f"[gui] FELiCS case {path}")
            self.open_data(result, case=case)

    def _ask_for_result(self, case) -> str:
        """No results where the settings say: explain, and let the user point to a file."""
        where = str(case.export_folder) if case.export_folder else "(no Export.ExportFolder in the settings)"
        box = QMessageBox(QMessageBox.Information, "isoblend",
                          f"{case.settings.name} is a FELiCS settings file, but its results were not found.", parent=self)
        box.setInformativeText(f"Expected .xmf files in:\n{where}\n\nIf the results are somewhere else, choose a "
                               "file there; coordinate system, mesh and boundaries still come from the settings.")
        choose = box.addButton("Choose a result file…", QMessageBox.AcceptRole)
        box.addButton(QMessageBox.Cancel)
        box.exec()
        if box.clickedButton() is not choose:
            return ""
        return QFileDialog.getOpenFileName(self, "Result file", str(case.settings.parent), DATA_FILTER)[0]

    def open_data(self, path: str = "", case=None) -> None:
        if not path:
            path, _ = QFileDialog.getOpenFileName(self, "Open data file", "", DATA_FILTER)
        if not path:
            return
        self.set_status("reading …", "busy")
        self.log(f"[gui] reading {path}")

        def work():
            from isoblend.io import read_source

            mesh = read_source(path)
            logs = []
            raw = state.new_config(path, mesh, log=logs.append, case=case)
            return mesh, raw, logs

        def done(res):
            mesh, raw, logs = res
            self.meshes = {str(Path(path).resolve()): mesh}
            for ln in logs:
                self.log(ln)
            self._enter(raw, None, Path(path).parent)
            self._remember(str(case.settings.resolve()) if case is not None else path)

        run_task(work, done=done, failed=lambda e: self._failed("Could not read the data file", e))

    def open_config(self, path: str = "") -> None:
        if not path:
            path, _ = QFileDialog.getOpenFileName(self, "Open config", "", CONFIG_FILTER)
        if not path:
            return
        try:
            raw = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            self._failed("Could not read the config", str(exc))
            return
        from isoblend.felics import is_settings

        if is_settings(raw):
            self.open_case(path)
            return
        if not isinstance(raw, dict) or not ("source" in raw or "sources" in raw):
            self._failed("Could not open the file", f"{Path(path).name} is neither an isoblend config (no 'sources') "
                                                    "nor a FELiCS settings file (no 'Case').")
            return
        if "source" in raw and "sources" not in raw:
            raw["sources"] = {"main": raw.pop("source")}
        self.meshes = {}
        self._enter(raw, Path(path), Path(path).parent)
        self._remember(path)

    def _enter(self, raw: dict, config_path: Path | None, base_dir: Path) -> None:
        self.raw = raw
        self.config_path = config_path
        self.base_dir = base_dir
        self.modified = config_path is None
        self.engine.invalidate()
        self._boundaries = None
        self.last_result = None
        self._render_view = None
        self._show_view_warning()
        self._data_id += 1              # a preview still running for the previous data is dropped
        self._dirty = True
        self.play.setChecked(False)
        self.slider.blockSignals(True)
        self.slider.setValue(0)
        self.slider.blockSignals(False)
        self.preview._has_view = False
        self.stack.setCurrentIndex(1)
        self.view_tabs.setCurrentIndex(0)
        self._title()
        self.reload_all()
        self._probe_sources()

    def _title(self) -> None:
        name = self.config_path.name if self.config_path else "unsaved config"
        self.file_label.setText(name + (" •" if self.modified else ""))
        self.setWindowTitle(f"isoblend — {name}")

    # --- source probing (fields, components, info) -------------------------

    def _abs(self, p: str) -> str:
        if not p:
            return p
        q = Path(os.path.expandvars(p))
        return str((self.base_dir / q).resolve() if not q.is_absolute() else q.resolve())

    def _probe_sources(self) -> None:
        todo = [self._abs(s.get("path", "")) for s in self.raw.get("sources", {}).values()]
        todo = [p for p in todo if p and p not in self.meshes and Path(p).exists()]
        first = self.last_result is None
        if not todo:
            self.reload_all()
            self.schedule_preview(now=first)
            return
        if first:
            self.schedule_preview(now=True)         # needs no information about the sources

        def work():
            from isoblend.io import read_source

            return {p: read_source(p) for p in todo}

        def done(res):
            self.meshes.update(res)
            self.reload_all()
            if not first:
                self.schedule_preview()

        run_task(work, done=done, failed=lambda e: (self.log(e), None if first else self.schedule_preview()))

    def _mesh(self, source: str):
        src = self.raw.get("sources", {}).get(source)
        return self.meshes.get(self._abs(src.get("path", ""))) if src else None

    def fields_of(self, source: str) -> list[str]:
        mesh = self._mesh(source)
        if mesh is not None:
            return list(mesh.fields)
        src = self.raw.get("sources", {}).get(source)
        try:
            from isoblend.io import list_fields

            return list_fields(self._abs(src["path"])) if src else []
        except Exception:  # noqa: BLE001 — unreadable file: no list
            return []

    def components_of(self, source: str, field: str) -> int:
        mesh = self._mesh(source)
        if mesh is None or field not in mesh.fields:
            return 1
        arr = mesh.fields[field]
        return 1 if arr.ndim == 1 else int(arr.shape[1])

    def source_info(self, source: str) -> str:
        mesh = self._mesh(source)
        if mesh is None:
            src = self.raw.get("sources", {}).get(source, {})
            return "File not found." if src.get("path") and not Path(self._abs(src["path"])).exists() else ""
        md = mesh.metadata
        parts = [f"{mesh.dim}D, {mesh.n_points:,} points"]
        if mesh.cells:
            parts.append(", ".join(f"{len(v):,} {k}" for k, v in mesh.cells.items()))
        if md.get("analysis"):
            parts.append(f"{md['analysis']} {md.get('kind') or ''}".strip())
        if md.get("omega") is not None:
            parts.append(f"ω = {md['omega']:.4g}")
        bounds = zip("xyz", mesh.bounds(), strict=False)
        parts.append("bounds " + "  ".join(f"{c} [{lo:.3g}, {hi:.3g}]" for c, (lo, hi) in bounds))
        fields = ", ".join(f"{n}{'(c)' if mesh.is_complex(n) else ''}" for n in mesh.fields)
        return " · ".join(parts) + f"\nFields: {fields}"

    def data_ranges(self) -> dict[str, tuple[float, float]]:
        """Extent of the data per crop direction (see state.data_ranges)."""
        return state.data_ranges(self.raw, self._mesh)

    def norm_info(self, layer: int) -> str:
        r = self.last_result
        if r is None or layer >= len(r.norms):
            return ""
        return f"max |q̂| of this layer = {r.norms[layer]:.4g}  (relative levels are multiplied by this)"

    # --- geometry ------------------------------------------------------------

    def boundaries(self) -> tuple[list, str]:
        if self._boundaries is None:
            try:
                from isoblend.config import config_from_dict
                from isoblend.geometry import list_boundaries

                cfg = config_from_dict(self.raw, base_dir=self.base_dir)
                self._boundaries = (list_boundaries(cfg), "")
            except Exception as exc:  # noqa: BLE001 — show in the page
                self._boundaries = ([], f"Boundaries not available: {exc}")
        return self._boundaries

    def boundaries_changed(self) -> None:
        self._boundaries = None
        self.pages[3].refresh()
        self._changed("geometry")

    # --- change handling -----------------------------------------------------

    def reload_all(self) -> None:
        for p in self.pages:
            p.refresh()
        self._validate()

    def source_changed(self, name: str) -> None:
        self._boundaries = None
        self._changed(f"sources.{name}")
        self._probe_sources()

    def layers_changed(self) -> None:
        self.pages[2].refresh()
        self._changed("isosurfaces")

    def _changed(self, key: str = "") -> None:
        self.modified = True
        self._title()
        if key.startswith(("coordinates", "sampling", "sources")):
            self._boundaries = None
        if self._validate():
            if key.startswith(("camera", "render.resolution")):
                self.view_changed()
            self.schedule_preview(key)

    def _validate(self) -> bool:
        from isoblend.config import ConfigError, config_from_dict

        try:
            config_from_dict(self.raw, base_dir=self.base_dir)
        except (ConfigError, TypeError, ValueError) as exc:
            self.set_status(str(exc), "error")
            return False
        self.set_status("ready", "ok")
        return True

    def schedule_preview(self, key: str = "", now: bool = False) -> None:
        """Update the preview soon, or at once for data that was just opened."""
        visual = ("camera", "lighting", "render", "output", "surfaces")
        if key.startswith(visual) or ".material" in key:
            return
        self._dirty = True
        if self.auto.isChecked():
            if now:
                self.update_preview()
            else:
                self.debounce.start()

    def update_preview(self) -> None:
        if not self.raw or not self._validate():
            return
        if self._busy:
            self._pending = True
            return
        self._busy, self._dirty, self._request_id = True, False, self._data_id
        self.set_status("computing preview …", "busy")
        run_task(self.engine.compute, copy.deepcopy(self.raw), self.base_dir, self.slider.value(),
                 self.res_combo.currentData(), done=self._preview_done, failed=self._preview_failed)

    def _preview_done(self, res) -> None:
        self._busy = False
        if self._request_id != self._data_id:       # another file was opened meanwhile
            self._pending = False
            self.update_preview()
            return
        self.last_result = res
        self.slider.blockSignals(True)
        self.slider.setRange(0, len(res.times) - 1)
        self.slider.setValue(res.frame)
        self.slider.blockSignals(False)
        self._frame_text(res)
        self.preview.render_size = tuple(state.get(self.raw, "render.resolution"))
        self.preview.show_result(res)
        if not self.preview.has_view:
            self.view_changed()
        else:                                      # an automatic camera follows the scene
            self._compare_views()
        n = sum(1 for it in res.items if it.surface is not None)
        self.set_status(f"{n} isosurface(s), {len(res.geometry)} geometry object(s)", "ok")
        self.pages[2].norm_info.setText(self.norm_info(self.pages[2].current))
        if self._pending:
            self._pending = False
            self.update_preview()
        self._fill_frames()

    def _fill_frames(self) -> None:
        """Compute the frames that are not shown yet in the background."""
        ready, total = self.engine.ready()
        if self._filling or ready >= total or self.engine.full or self.engine.stopped:
            return
        self._filling = True

        def finished(_=None):
            self._filling = False
            self._frames_progress()
            self._fill_frames()             # settings may have changed just as it ended

        def failed(err):                    # not again: it would fail the same way
            self._filling = False
            self.log(err)

        run_task(self.engine.fill, lambda: QTimer.singleShot(0, self, self._frames_progress),
                 done=finished, failed=failed)

    def _frames_progress(self) -> None:
        if self.last_result is not None:
            self._frame_text(self.last_result)
            if not self._framed_first and self.engine.stored(0) is not None:
                self._compare_views()

    def _preview_failed(self, err: str) -> None:
        self._busy = False
        self.log(err)
        self.set_status(err.splitlines()[0], "error")
        if self._pending:
            self._pending = False
            self.update_preview()

    def _frame_text(self, res) -> None:
        n = len(res.times)
        if n <= 1:
            self.frame_label.setText("static")
        else:
            T = 2 * 3.141592653589793 / res.omega if res.omega else 0.0
            phase = res.times[res.frame] / T * 360 if T else 0.0
            ready = self.engine.ready()[0]
            more = f"  · {ready} ready" if self._filling and ready < n else ""
            self.frame_label.setText(f"frame {res.frame + 1}/{n}  ({phase % 360:.0f}°){more}")

    def _frame_moved(self, i: int) -> None:
        res = self.last_result
        if res is None:
            return
        items = None if self._dirty or self._busy else self.engine.stored(i)
        if items is None:
            self.update_preview()
            return
        self.last_result = replace(res, items=items, frame=i)
        self._frame_text(self.last_result)
        self.preview.show_result(self.last_result)

    def _play_step(self) -> None:
        if self._busy or self.slider.maximum() == 0:
            return
        self.slider.setValue((self.slider.value() + 1) % (self.slider.maximum() + 1))

    def crop_to_isosurfaces(self, margin: float, done) -> None:
        """Set the crop to the box around the isosurfaces of all frames, plus margin (fraction of its size).

        done() is called when finished, also if nothing was changed.
        """
        if not self._validate():
            done()
            return
        self.set_status("measuring the isosurfaces …", "busy")
        data_id, crop = self._data_id, copy.deepcopy(state.get(self.raw, "sampling.crop"))

        def finished(found):
            done()
            if data_id != self._data_id:
                return
            if found is None or crop != state.get(self.raw, "sampling.crop"):
                self.set_status("settings changed meanwhile, crop not set", "warn")
            elif not found:
                self.set_status("no isosurface to crop to", "warn")
            else:
                new = state.crop_around(found, self.data_ranges(), margin)
                state.put(self.raw, "sampling.crop", new)
                self.pages[1].refresh()
                self._changed("sampling.crop")
                self.log("[gui] crop set to the isosurfaces: " + (", ".join(
                    f"{k} {['data' if v is None else v for v in lim]}" for k, lim in new.items()) or "whole data"))

        def failed(err):
            done()
            self.log(err)
            self.set_status(err.splitlines()[0], "error")

        run_task(self.engine.surface_ranges, copy.deepcopy(self.raw), self.base_dir, self.slider.value(),
                 self.res_combo.currentData(), done=finished, failed=failed)

    # --- camera ----------------------------------------------------------------

    def _camera_view(self):
        """(config, view in Blender coordinates) of the render camera, or None before the first preview."""
        res = self.last_result
        if res is None:
            return None
        from isoblend.config import ConfigError, config_from_dict
        from isoblend.render import camera_view

        try:
            cfg = config_from_dict(self.raw, base_dir=self.base_dir)
            first = self.engine.stored(0)          # the render frames its first image, not the one shown
            self._framed_first = first is not None or res.frame == 0
            return cfg, camera_view(cfg, res.bounds, res.items if first is None else first, res.geometry)[0]
        except (ConfigError, TypeError, ValueError):
            return None

    def current_camera(self) -> dict | None:
        """The render camera in physical coordinates, with its rotation in degrees."""
        from isoblend.scene_math import from_blender, rotation_from_view

        found = self._camera_view()
        if found is None:
            return None
        cfg, view = found
        up = cfg.camera.up_axis
        return {"location": from_blender(view["location"], up).tolist(),
                "target": from_blender(view["target"], up).tolist(), "ortho_scale": view["ortho_scale"],
                "rotation": rotation_from_view(view["location"] - view["target"], view["up"])}

    def view_changed(self) -> None:
        """Show the render camera in the preview and its numbers on the camera page."""
        found = self._camera_view()
        if found is not None:
            cfg, view = found
            self.preview.render_size = tuple(cfg.render.resolution)
            self.preview.apply_camera(cfg.camera, view)
        self._compare_views()
        self.pages[5].show_camera()

    def _compare_views(self) -> None:
        """Find the view of the render again, and warn if the preview shows another one."""
        from isoblend.scene_math import from_blender

        found = self._camera_view()
        self._render_view = None
        if found is not None:
            cfg, view = found
            self._render_view = {k: from_blender(view[k], cfg.camera.up_axis) for k in ("location", "target", "up")}
            self._render_view.update(ortho_scale=view["ortho_scale"], fov_deg=cfg.camera.fov_deg)
        self._show_view_warning()

    def _show_view_warning(self) -> None:
        from isoblend.scene_math import same_view

        self.view_warning.setVisible(self._render_view is not None and self.preview.has_view
                                     and not same_view(self.preview.shown_view(), self._render_view))

    def use_preview_camera(self) -> None:
        if self.last_result is None:
            return
        cam = self.preview.physical_camera()
        for k in ("location", "target", "up", "orthographic"):
            state.put(self.raw, f"camera.{k}", cam[k])
        for k in ("fov_deg", "ortho_scale"):
            if k in cam:
                state.put(self.raw, f"camera.{k}", cam[k])
        state.delete(self.raw, "camera.view_direction")
        self.pages[5].refresh()
        self._changed("camera")
        self.log("[gui] render camera set to the preview view")

    # --- saving ------------------------------------------------------------------

    def _resolved(self) -> dict:
        """The config with absolute paths (for saving elsewhere and for rendering)."""
        from isoblend.config import config_from_dict, config_to_dict

        cfg = config_from_dict(self.raw, base_dir=self.base_dir)
        return config_to_dict(cfg)

    def save(self) -> bool:
        if self.config_path is None:
            return self.save_as()
        self._write(self.config_path)
        return True

    def save_as(self) -> bool:
        start = str(self.config_path or (self.base_dir / "isoblend_config.json"))
        path, _ = QFileDialog.getSaveFileName(self, "Save config", start, CONFIG_FILTER)
        if not path:
            return False
        self._write(Path(path))
        return True

    def _write(self, path: Path) -> None:
        if not self._validate():
            QMessageBox.warning(self, "isoblend", "The config has errors; fix them before saving.")
            return
        out = self._resolved() if path.parent.resolve() != self.base_dir.resolve() else self.raw
        out = {"schema_version": 1, **{k: v for k, v in out.items() if k != "schema_version"}}
        path.write_text(json.dumps(out, indent=2), encoding="utf-8")
        self.config_path, self.base_dir = path, path.parent
        if out is not self.raw:
            self.raw = out
        self.modified = False
        self._title()
        self._remember(str(path))
        self.log(f"[gui] saved {path}")

    # --- rendering ------------------------------------------------------------------

    def render(self, quick: bool) -> None:
        if self.runner.running or not self._validate():
            return
        resolved = self._resolved()
        if not resolved["output"].get("name"):
            resolved["output"]["name"] = self.config_path.stem if self.config_path else "isoblend"
        out_dir = Path(resolved["output"]["dir"])
        out_dir.mkdir(parents=True, exist_ok=True)
        cfg_path = out_dir / ".isoblend_gui_render.json"
        cfg_path.write_text(json.dumps(resolved, indent=2), encoding="utf-8")
        self.render_view.begin(resolved["animation"]["fps"])
        self.log(f"[gui] {'quick ' if quick else ''}render started")
        self.runner.start(cfg_path, quick=quick, blender=self.blender_exe)
        self.progress.setRange(0, 0)
        self.progress.show()
        self.cancel_btn.show()
        self.render_btn.setEnabled(False)
        self.quick_btn.setEnabled(False)
        self.set_status("rendering …", "busy")

    def runner_cancel(self) -> None:
        self.runner.cancel()
        self.log("[gui] render cancelled")

    def _progress(self, k: int, n: int) -> None:
        self.progress.setRange(0, n)
        self.progress.setValue(k)
        self.set_status(f"rendering frame {k}/{n}", "busy")

    def _frame_written(self, path: str) -> None:
        if self.render_view.add_frame(path):        # later frames leave the chosen view alone
            self.view_tabs.setCurrentIndex(1)

    def _render_finished(self, code: int, result: str) -> None:
        self.progress.hide()
        self.cancel_btn.hide()
        self.render_btn.setEnabled(True)
        self.quick_btn.setEnabled(True)
        if code == 0 and result:
            self.set_status("render finished", "ok")
            if result.lower().endswith(".png"):
                self.render_view.finish([result])
            elif self.runner.run_dir is not None:
                self.render_view.finish([str(p) for p in sorted(self.runner.run_dir.glob("frame_*.png"))])
            self.log(f"[gui] result: {result}")
        else:
            self.set_status(f"render failed (exit code {code})", "error")

    def _open(self, path: str) -> None:
        if path:
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    def _open_folder(self) -> None:
        target = self.runner.run_dir if self.runner.run_dir and self.runner.run_dir.exists() else None
        if target is None and self.runner.result:
            target = Path(self.runner.result).parent
        if target is None:
            target = Path(self._resolved()["output"]["dir"]) if self.raw else None
        if target is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(target)))

    # --- Blender ------------------------------------------------------------------------

    def _find_blender(self):
        from isoblend.blender_launch import blender_version, find_blender

        exe = find_blender(self.blender_exe)
        return exe, blender_version(exe)

    def _blender_found(self, res) -> None:
        exe, version = res
        self.blender_label.setText(f"Version {version}")
        self.blender_label.setToolTip(str(exe))
        self.log(f"[gui] Blender {version}: {exe}")

    # --- misc -----------------------------------------------------------------------------

    def _failed(self, title: str, err: str) -> None:
        self.set_status(title, "error")
        self.log(f"[gui] {title}: {err}")
        QMessageBox.critical(self, "isoblend", f"{title}:\n\n{err.splitlines()[0] if err else ''}")

    def dragEnterEvent(self, e):  # noqa: N802
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):  # noqa: N802
        urls = e.mimeData().urls()
        if urls:
            self.open_any(urls[0].toLocalFile())

    def closeEvent(self, e):  # noqa: N802
        if self.runner.running:
            if QMessageBox.question(self, "isoblend", "A render is running. Cancel it and quit?") != \
                    QMessageBox.Yes:
                e.ignore()
                return
            self.runner.cancel()
        if self.modified and self.raw:
            ans = QMessageBox.question(self, "isoblend", "Save the config before quitting?",
                                       QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel)
            if ans == QMessageBox.Cancel or (ans == QMessageBox.Save and not self.save()):
                e.ignore()
                return
        self.engine.stopped = True
        self.preview.close()
        e.accept()


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setApplicationName("isoblend")
    if sys.platform == "win32":                # otherwise the taskbar shows the icon of Python
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("isoblend.gui")
    app.setWindowIcon(QIcon(str(Path(__file__).with_name("icon.ico"))))
    win = MainWindow()
    win.show()
    if argv:
        win.open_any(argv[0])
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
