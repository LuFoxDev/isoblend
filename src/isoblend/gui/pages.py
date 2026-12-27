"""Settings pages of the main window; each edits a part of the raw config."""

from __future__ import annotations

import copy
import math
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QWidget,
)

from isoblend.config.schema import (
    COORDINATE_SYSTEMS,
    GEOMETRY_DISPLAYS,
    MATERIAL_PRESETS,
    NORMALIZATIONS,
    PARTS,
    IsosurfaceLayer,
)
from isoblend.gui import state, theme
from isoblend.gui.widgets import (
    ColorButton,
    FloatList,
    OptionalFloat,
    Page,
    PathEdit,
    card,
    combo,
    fit_columns,
    float_box,
    hint,
    int_box,
    row,
)
from isoblend.materials import GEOMETRY_PARAMETERS, PARAMETERS, PRESETS, geometry_material

DATA_FILTER = "Flow data (*.xmf *.xdmf *.h5 *.vtu);;All files (*)"
CAD_FILTER = "CAD (*.step *.stp *.iges *.igs *.brep);;All files (*)"
SYSTEM_LABELS = {"cartesian3d": "Cartesian 3D (3D data)", "cartesian2d": "Cartesian 2D × e^{iβz}",
                 "cylindrical": "Cylindrical (x, r) × e^{imθ}"}
PART_LABELS = {"real": "Real part", "imag": "Imaginary part", "abs": "Magnitude", "phase": "Phase",
               "cos_phase": "cos(phase)"}
PLANE_LABELS = {"x": "y–z plane  (x = const)", "y": "x–z plane  (y = const)", "z": "x–y plane  (z = const)"}
VIEWS = (("choose…", None), ("Standard (15°, 15°)", (15, 15, 0)), ("Front: x right, y up", (0, 0, 0)),
         ("From above", (90, 0, 0)), ("From below", (-90, 0, 0)), ("From the left", (0, 90, 0)),
         ("From the right", (0, -90, 0)), ("From behind", (0, 180, 0)))
DISPLAY_LABELS = {"solid": "Solid", "solid_grid": "Solid + grid", "glass": "Glass", "empty": "Hidden"}


# ---------------------------------------------------------------------------
# Data sources
# ---------------------------------------------------------------------------

def material_editors(form, keys, on_change) -> dict[str, QWidget]:
    """One row per material parameter; on_change(key, value) is called after an edit."""
    rows: dict[str, QWidget] = {}
    for key in keys:
        par = PARAMETERS[key]
        if par.kind == "color":
            w = ColorButton()
            w.changed.connect(lambda v, k=key: on_change(k, v))
        else:
            w = float_box(par.lo, par.hi, par.decimals, par.step)
            w.valueChanged.connect(lambda v, k=key: on_change(k, v))
        rows[key] = w
        form.addRow(par.label, w)
    return rows


def show_material(form, rows: dict[str, QWidget], values: dict) -> None:
    """Fill in the values and hide the rows of parameters that are not in values."""
    for key, w in rows.items():
        form.setRowVisible(w, key in values)
        if key not in values:
            continue
        w.blockSignals(True)
        if isinstance(w, ColorButton):
            w.set_rgba(values[key])
        else:
            w.setValue(float(values[key]))
        w.blockSignals(False)


class DataPage(Page):
    title = "Data"

    def __init__(self, window):
        super().__init__(window)
        frame, form = card("Sources", "sources")
        self.sources = QListWidget()
        theme.sized(self.sources, "setMaximumHeight", 110)
        self.sources.currentRowChanged.connect(self._select)
        form.addRow(self.sources)
        add, rename, remove = QPushButton("Add…"), QPushButton("Rename…"), QPushButton("Remove")
        self.forcing_btn = QPushButton("Add resolvent forcing")
        add.clicked.connect(self._add)
        rename.clicked.connect(self._rename)
        remove.clicked.connect(self._remove)
        self.forcing_btn.clicked.connect(self._add_forcing)
        form.addRow(row(add, rename, remove, self.forcing_btn))
        self.box.addWidget(frame)

        frame, form = card("Selected source", "selected-source")
        self.path = self.bind(PathEdit(DATA_FILTER), lambda: f"sources.{self.current}.path",
                              on_change=lambda _: self.window.source_changed(self.current))
        form.addRow("File", self.path)
        self.fmt = self.bind(combo(["auto", "xdmf", "felics_h5", "vtu"]), lambda: f"sources.{self.current}.format")
        form.addRow("Format", self.fmt)
        self.omega = self.bind(OptionalFloat("from file"), lambda: f"sources.{self.current}.omega")
        form.addRow("ω override", self.omega)
        self.info = hint("")
        self.info.setTextInteractionFlags(Qt.TextSelectableByMouse)
        form.addRow(self.info)
        self.box.addWidget(frame)

        frame, form = card("Half-domain symmetry", "symmetry")
        self.sym_axis = QComboBox()
        self.sym_axis.currentIndexChanged.connect(self._sym_plane)
        self.sym_all = QCheckBox("Apply to all sources")
        self.sym_all.setChecked(True)
        self.sym_all.toggled.connect(self._sym_all_toggled)
        form.addRow("Mirror across", self.sym_axis)
        self.sym_mode = self.bind(combo([("symmetry plane", "sym"), ("antisymmetry plane", "antisym")]),
                                  lambda: f"sources.{self.current}.symmetry.mode",
                                  on_change=lambda _: self._share_symmetry())
        form.addRow("The plane is a", self.sym_mode)
        self.sym_at = QComboBox()
        self.sym_at.currentIndexChanged.connect(self._sym_position)
        self.sym_pos = OptionalFloat("")
        self.sym_pos.editingFinished.connect(self._sym_position)
        self.sym_pos_row = row(self.sym_at, self.sym_pos, stretch_last=True)
        form.addRow("Position", self.sym_pos_row)
        form.addRow(self.sym_all)
        self.sym_info = hint("")
        form.addRow(self.sym_info)
        self.sym_form = form
        self.box.addWidget(frame)
        self.finish()
        self.current = ""
        self._config = None             # the config the "all sources" switch was set for

    def after_refresh(self) -> None:
        names = list(self.raw.get("sources", {}))
        if [self.sources.item(i).text() for i in range(self.sources.count())] != names:
            self.sources.blockSignals(True)
            self.sources.clear()
            self.sources.addItems(names)
            self.sources.blockSignals(False)
            if names:
                self.sources.setCurrentRow(names.index(self.current) if self.current in names else 0)
        if not self.current and names:
            self.current = names[0]
        if self._config is not self.raw:
            self._config = self.raw
            settings = [s.get("symmetry") for s in self.raw.get("sources", {}).values()]
            self.sym_all.blockSignals(True)
            self.sym_all.setChecked(all(s == settings[0] for s in settings))
            self.sym_all.blockSignals(False)
        self._refresh_symmetry()
        has_forcing = "forcing" in self.raw.get("sources", {})
        self.forcing_btn.setVisible("response" in self.raw.get("sources", {}) and not has_forcing)
        self.info.setText(self.window.source_info(self.current))

    def _select(self, i: int) -> None:
        if i < 0:
            return
        self.current = self.sources.item(i).text()
        self.refresh()

    # --- symmetry plane ---

    def _bounds(self) -> list[tuple[float, float]]:
        mesh = self.window._mesh(self.current)
        return list(mesh.bounds()) if mesh is not None else []

    def _symmetry(self) -> dict | None:
        return self.raw.get("sources", {}).get(self.current, {}).get("symmetry")

    def _refresh_symmetry(self) -> None:
        sym, bounds = self._symmetry(), self._bounds()
        axis = sym.get("axis", "z") if sym else None
        axes = "xyz"[: len(bounds)] or "xyz"
        if len(bounds) == 2 and state.get(self.raw, "coordinates.system") == "cylindrical":
            axes = "x"                                   # the revolution covers the radial direction
        self.sym_axis.blockSignals(True)
        self.sym_axis.clear()
        self.sym_axis.addItem("nothing (data covers the full domain)", None)
        for a in "xyz":
            if a in axes or a == axis:
                self.sym_axis.addItem(PLANE_LABELS[a], a)
        self.sym_axis.setCurrentIndex(max(self.sym_axis.findData(axis), 0) if axis else 0)
        self.sym_axis.blockSignals(False)
        for w in (self.sym_mode, self.sym_pos_row, self.sym_info):
            self.sym_form.setRowVisible(w, bool(sym))
        self.sym_form.setRowVisible(self.sym_all, len(self.raw.get("sources", {})) > 1)
        if not sym:
            return
        i = "xyz".index(axis)
        lo, hi = bounds[i] if i < len(bounds) else (None, None)
        pos = sym.get("position")
        self.sym_at.blockSignals(True)
        self.sym_at.clear()
        for key, name, v in (("min", "minimum", lo), ("max", "maximum", hi)):
            self.sym_at.addItem(f"{name} of the data" + (f"  ({axis} = {v:g})" if v is not None else ""), key)
        self.sym_at.addItem(f"{axis} =", "value")
        at = "max" if pos is None else pos if isinstance(pos, str) else "value"
        self.sym_at.setCurrentIndex(max(self.sym_at.findData(at), 0))
        self.sym_at.blockSignals(False)
        self.sym_pos.setVisible(at == "value")
        self.sym_pos.set_value(pos if at == "value" else None)
        self.sym_info.setText(self._symmetry_text(axis, {"min": lo, "max": hi}.get(at, pos), lo, hi))

    @staticmethod
    def _symmetry_text(axis, p, lo, hi) -> str:
        if p is None or lo is None:
            return ""
        a, b = min(lo, 2 * p - hi), max(hi, 2 * p - lo)
        text = f"Data {axis} = {lo:g} … {hi:g}, with its mirror image {axis} = {a:g} … {b:g}."
        tol = 1e-6 * (hi - lo)
        if lo + tol < p < hi - tol:
            text += " Warning: the plane lies inside the data, so data and mirror image overlap."
        elif p < lo - tol or p > hi + tol:
            text += " Warning: the plane does not touch the data, which leaves a gap."
        return text

    def _share_symmetry(self) -> None:
        """Copy the symmetry of the selected source to all others (if switched on)."""
        if self.sym_all.isChecked():
            for name in self.raw.get("sources", {}):
                if name != self.current:
                    state.put(self.raw, f"sources.{name}.symmetry", copy.deepcopy(self._symmetry()))

    def _sym_all_toggled(self, on: bool) -> None:
        if on:
            self._sym_changed()

    def _sym_changed(self) -> None:
        self._share_symmetry()
        self.refresh()
        self.window.source_changed(self.current)

    def _sym_plane(self, _i: int) -> None:
        axis = self.sym_axis.currentData()
        if axis is None:
            state.put(self.raw, f"sources.{self.current}.symmetry", None)
        else:
            i, bounds = "xyz".index(axis), self._bounds()
            # symmetry planes usually lie at 0: start with the side of the data next to it
            near_min = i < len(bounds) and abs(bounds[i][0]) <= abs(bounds[i][1])
            state.put(self.raw, f"sources.{self.current}.symmetry",
                      {"axis": axis, "mode": (self._symmetry() or {}).get("mode", "sym"),
                       "position": "min" if near_min else "max"})
        self._sym_changed()

    def _sym_position(self, *_) -> None:
        sym = self._symmetry()
        if not sym:
            return
        at = self.sym_at.currentData()
        if at == "value":
            v = self.sym_pos.value()
            if v is None:                                # just switched to a value: start where the plane is
                i, bounds = "xyz".index(sym.get("axis", "z")), self._bounds()
                v = 0.0
                if i < len(bounds):
                    v = float(bounds[i][0 if sym.get("position") == "min" else 1])
            at = v
        if at == sym.get("position"):
            return
        sym["position"] = at
        self._sym_changed()

    def _add(self) -> None:
        p, _ = QFileDialog.getOpenFileName(self, "Add data file", "", DATA_FILTER)
        if not p:
            return
        name, ok = QInputDialog.getText(self, "Source name", "Name (used by the isosurface layers):",
                                        text=Path(p).stem.split("_")[0].lower() or "source")
        if ok and name:
            shared = copy.deepcopy(self._symmetry()) if self.sym_all.isChecked() else None
            self.raw.setdefault("sources", {})[name] = {"path": p, "symmetry": shared}
            self.current = name
            self.refresh()
            self.window.source_changed(name)

    def _rename(self) -> None:
        old = self.current
        new, ok = QInputDialog.getText(self, "Rename source", "New name:", text=old)
        if not ok or not new or new == old or new in self.raw["sources"]:
            return
        self.raw["sources"] = {(new if k == old else k): v for k, v in self.raw["sources"].items()}
        for layer in self.raw.get("isosurfaces", []):
            if layer.get("source", "main") == old:
                layer["source"] = new
        if self.raw.get("geometry", {}).get("source") == old:
            self.raw["geometry"]["source"] = new
        self.current = new
        self.window.reload_all()

    def _remove(self) -> None:
        if len(self.raw.get("sources", {})) <= 1:
            return
        self.raw["sources"].pop(self.current, None)
        self.current = next(iter(self.raw["sources"]))
        self.window.reload_all()

    def _add_forcing(self) -> None:
        from isoblend.io.names import partner_path

        resp = self.raw["sources"]["response"]["path"]
        cand = partner_path(resp, "forcing")
        p = str(cand) if cand.exists() else QFileDialog.getOpenFileName(self, "Forcing file",
                                                                         str(Path(resp).parent), DATA_FILTER)[0]
        if not p:
            return
        shared = self.raw["sources"]["response"].get("symmetry") if self.sym_all.isChecked() else None
        self.raw["sources"]["forcing"] = {"path": p, "symmetry": copy.deepcopy(shared)}
        field = next((ly["field"] for ly in self.raw.get("isosurfaces", []) if ly.get("source") == "response"),
                     "ux")
        self.raw.setdefault("isosurfaces", []).append(
            {"source": "forcing", "field": field, "mode": "dual", "levels": [0.3],
             "colors": [[1.0, 0.8, 0.05, 1.0], [0.05, 0.65, 1.0, 1.0]]})
        self.window.reload_all()


# ---------------------------------------------------------------------------
# Coordinates and sampling
# ---------------------------------------------------------------------------

class CoordinatesPage(Page):
    title = "Coordinates"

    def __init__(self, window):
        super().__init__(window)
        frame, form = card("Coordinate system", "coordinate-system")
        self.system = self.bind(combo([(SYSTEM_LABELS[s], s) for s in COORDINATE_SYSTEMS]),
                                "coordinates.system", on_change=lambda _: self._visibility())
        form.addRow("System", self.system)
        self.box.addWidget(frame)

        self.cart, form = card("Spanwise expansion  (Cartesian 2D)", "spanwise-expansion")
        form.addRow("Wavenumber β", self.bind(float_box(-1e6, 1e6, 6), "coordinates.wavenumber"))
        form.addRow("Wave", self.bind(combo([("travelling  e^{iβz}", "travelling"),
                                             ("standing  cos βz", "standing")]), "coordinates.wave"))
        self.periods = self.bind(float_box(0.01, 1000, 3, 0.5), "coordinates.z_periods")
        form.addRow("Periods in z", self.periods)
        self.z0, self.z1 = OptionalFloat(""), OptionalFloat("")
        for w in (self.z0, self.z1):
            w.editingFinished.connect(self._z_range)
        form.addRow("…or z range", row(self.z0, "to", self.z1))
        form.addRow(hint("Spanwise extent: the number of wavelengths 2π/β, or an explicit z range "
                         "(needed for β = 0). Velocity components listed as spanwise (uz, w) use "
                         "i·sin βz for standing waves."))
        self.box.addWidget(self.cart)

        self.cyl, form = card("Azimuthal expansion  (cylindrical)", "azimuthal-expansion")
        form.addRow("Azimuthal m", self.bind(float_box(-1000, 1000, 3, 1), "coordinates.m"))
        self.t_start = float_box(-360, 360, 1, 15)
        self.t_extent = float_box(1, 360, 1, 15)
        self.t_start.valueChanged.connect(self._theta)
        self.t_extent.valueChanged.connect(self._theta)
        form.addRow("Rendered sector (°)", self.t_extent)
        form.addRow("Starting at θ (°)", self.t_start)
        form.addRow(hint("Applies to the isosurfaces. The walls have their own sector on the Geometry page."))
        self.box.addWidget(self.cyl)

        frame, form = card("Sampling grid", "sampling-grid")
        self.sampling_form = form
        self.res = [self.bind(int_box(2, 2000), f"sampling.resolution.{i}") for i in range(3)]
        self.res_label = QLabel("")
        form.addRow("Resolution", row(*self.res))
        form.addRow("", self.res_label)
        self.crop_rows, self.extent = {}, {}
        for key in ("x", "y", "z", "r"):
            lo, hi = OptionalFloat("data"), OptionalFloat("data")
            for w in (lo, hi):
                w.editingFinished.connect(lambda k=key: self._crop(k))
                theme.sized(w, "setFixedWidth", 76)
            self.crop_rows[key] = (lo, hi)
            self.extent[key] = hint("")
            self.extent[key].setWordWrap(False)
            self.extent[key].setToolTip("Extent of the data")
            form.addRow(f"Crop {key}", row(lo, "to", hi, self.extent[key]))
        reset = QPushButton("Reset crop to data")
        reset.clicked.connect(self._reset_crop)
        self.crop_btn = QPushButton("Crop to isosurfaces")
        self.crop_btn.setToolTip("Box around the isosurfaces of all frames of the preview, plus the margin")
        self.crop_btn.clicked.connect(self._crop_to_isosurfaces)
        self.margin = float_box(0, 100, 1, 1)
        self.margin.setValue(5)
        self.margin.setSuffix(" %")
        self.margin.setToolTip("Added on every side, in percent of the size of the isosurfaces")
        form.addRow("", row(self.crop_btn, "margin", self.margin))
        form.addRow("", row(reset))
        self.changed.connect(lambda _: self._show_extent())
        form.addRow("Hole mask factor", self.bind(float_box(0.5, 100, 2, 0.5), "sampling.hole_factor"))
        form.addRow("Pre-smoothing (voxels)", self.bind(float_box(0, 10, 2, 0.25), "sampling.smoothing_sigma"))
        self.box.addWidget(frame)
        self.finish()

    def after_refresh(self) -> None:
        zr = state.get(self.raw, "coordinates.z_range")
        self.z0.set_value(zr[0] if zr else None)
        self.z1.set_value(zr[1] if zr else None)
        t0, t1 = state.get(self.raw, "coordinates.theta_range_deg")
        for w, v in ((self.t_start, t0), (self.t_extent, t1 - t0)):
            w.blockSignals(True)
            w.setValue(v)
            w.blockSignals(False)
        crop = state.get(self.raw, "sampling.crop") or {}
        for key, (lo, hi) in self.crop_rows.items():
            v = crop.get(key) or [None, None]
            lo.set_value(v[0])
            hi.set_value(v[1])
        self._visibility()
        self._show_extent()

    def _visibility(self) -> None:
        system = state.get(self.raw, "coordinates.system")
        self.cart.setVisible(system == "cartesian2d")
        self.cyl.setVisible(system == "cylindrical")
        names = {"cylindrical": ("x", "r", "θ")}.get(system, ("x", "y", "z"))
        self.res_label.setText("   ".join(f"n{n}" for n in names))
        for key, visible in (("y", system != "cylindrical"), ("z", system != "cylindrical"),
                             ("r", system == "cylindrical")):
            self.sampling_form.setRowVisible(self.crop_rows[key][0].parentWidget(), visible)

    def _z_range(self) -> None:
        a, b = self.z0.value(), self.z1.value()
        state.put(self.raw, "coordinates.z_range", [a, b] if a is not None and b is not None else None)
        self.changed.emit("coordinates.z_range")

    def _theta(self) -> None:
        t0 = self.t_start.value()
        state.put(self.raw, "coordinates.theta_range_deg", [t0, t0 + self.t_extent.value()])
        self.changed.emit("coordinates.theta_range_deg")

    def _crop(self, key: str) -> None:
        lo, hi = (w.value() for w in self.crop_rows[key])
        crop = dict(state.get(self.raw, "sampling.crop") or {})
        if lo is None and hi is None:
            crop.pop(key, None)
        else:
            crop[key] = [lo, hi]
        state.put(self.raw, "sampling.crop", crop)
        self.changed.emit("sampling.crop")

    def _show_extent(self) -> None:
        found = self.window.data_ranges()
        for key, lab in self.extent.items():
            lab.setText("data: {:.4g} to {:.4g}".format(*found[key]) if key in found else "")

    def _crop_to_isosurfaces(self) -> None:
        self.crop_btn.setEnabled(False)
        self.window.crop_to_isosurfaces(self.margin.value() / 100, lambda: self.crop_btn.setEnabled(True))

    def _reset_crop(self) -> None:
        state.put(self.raw, "sampling.crop", {})
        self.refresh()
        self.changed.emit("sampling.crop")


# ---------------------------------------------------------------------------
# Isosurface layers
# ---------------------------------------------------------------------------

class IsosurfacePage(Page):
    title = "Isosurfaces"

    def __init__(self, window):
        super().__init__(window)
        frame, form = card("Layers", "layers")
        self.layers = QListWidget()
        theme.sized(self.layers, "setMaximumHeight", 130)
        self.layers.currentRowChanged.connect(self._select)
        form.addRow(self.layers)
        buttons = []
        for text, fn in (("Add", self._add), ("Duplicate", self._duplicate), ("Remove", self._remove),
                         ("↑", lambda: self._move(-1)), ("↓", lambda: self._move(1))):
            b = QPushButton(text)
            b.clicked.connect(fn)
            buttons.append(b)
        form.addRow(row(*buttons))
        self.box.addWidget(frame)

        p = self._p
        frame, form = card("Quantity", "quantity")
        self.source = self.bind(QComboBox(), p("source"), on_change=lambda _: self._fields())
        form.addRow("Source", self.source)
        self.field = self.bind(QComboBox(), p("field"), on_change=lambda _: self._components())
        form.addRow("Field", self.field)
        self.component = self.bind(QComboBox(), p("component"))
        self.component_label = QLabel("Component")
        form.addRow(self.component_label, self.component)
        self.part = self.bind(combo([(PART_LABELS[x], x) for x in PARTS]), p("part"))
        form.addRow("Show", self.part)
        self.box.addWidget(frame)

        frame, form = card("Levels", "levels")
        self.mode = self.bind(combo([("± pair", "dual"), ("single", "single"), ("several levels", "multi")]),
                              p("mode"), on_change=lambda _: self._swatches())
        form.addRow("Surfaces", self.mode)
        self.levels = self.bind(FloatList(), p("levels"), on_change=lambda _: self._swatches())
        form.addRow("Level(s)", self.levels)
        self.scale = self.bind(combo([("relative to the maximum", "relative"), ("absolute value", "absolute")]),
                               p("scale"))
        form.addRow("Scale", self.scale)
        self.norm = self.bind(combo(list(NORMALIZATIONS)), p("normalization"))
        form.addRow("Normalisation", self.norm)
        self.norm_info = hint("")
        form.addRow(self.norm_info)
        self.box.addWidget(frame)

        frame, form = card("Look", "look")
        self.swatch_row = QWidget()
        self.swatch_lay = QHBoxLayout(self.swatch_row)
        self.swatch_lay.setContentsMargins(0, 0, 0, 0)
        form.addRow("Colours", self.swatch_row)
        self.alpha = self.bind(float_box(0, 1, 2, 0.05), p("alpha"))
        form.addRow("Opacity", self.alpha)
        self.material = self.bind(combo(list(MATERIAL_PRESETS)), p("material.preset"),
                                  on_change=self._preset_changed)
        form.addRow("Material", self.material)
        self.box.addWidget(frame)

        frame, form = card("Material options", "material-options")
        self.material_form = form
        used = [k for k in PARAMETERS if any(k in p for p in PRESETS.values())]
        self.material_rows = material_editors(form, used, self._material_option)
        reset = QPushButton("Reset to preset")
        reset.clicked.connect(lambda: (self._preset_changed(self.material.currentData()),
                                       self.changed.emit(f"isosurfaces.{self.current}.material")))
        form.addRow(row(reset))
        form.addRow(hint("Not visible in the preview; use Quick render to judge the material."))
        self.box.addWidget(frame)
        self.finish()
        self.current = 0
        self._swatch_buttons: list[ColorButton] = []

    def _p(self, key):
        return lambda: f"isosurfaces.{self.current}.{key}"

    def _layer(self) -> dict:
        layers = self.raw.setdefault("isosurfaces", [])
        return layers[self.current] if 0 <= self.current < len(layers) else {}

    def refresh(self) -> None:
        self._fill_combos()
        super().refresh()

    def _fill_combos(self) -> None:
        layers = self.raw.get("isosurfaces", [])
        labels = [self._label(i, ly) for i, ly in enumerate(layers)]
        self.layers.blockSignals(True)
        if [self.layers.item(i).text() for i in range(self.layers.count())] != labels:
            self.layers.clear()
            self.layers.addItems(labels)
        self.current = min(self.current, len(layers) - 1)
        self.layers.setCurrentRow(self.current)
        self.layers.blockSignals(False)
        self.source.blockSignals(True)
        self.source.clear()
        for name in self.raw.get("sources", {}):
            self.source.addItem(name, name)
        self.source.blockSignals(False)
        self._fields(emit=False)

    @staticmethod
    def _label(i, ly) -> str:
        comp = ly.get("component")
        comp = "" if comp is None else f"[{comp}]"
        mode = {"dual": "±", "single": "", "multi": "×"}.get(ly.get("mode", "dual"), "")
        levels = ", ".join(f"{v:g}" for v in ly.get("levels", [0.2]))
        return f"{i + 1}.  {ly.get('source', 'main')}.{ly.get('field', '?')}{comp}   {mode}{levels}"

    def _fields(self, emit=True) -> None:
        src = self._layer().get("source", "main")
        fields = self.window.fields_of(src)
        cur = self._layer().get("field", "")
        self.field.blockSignals(True)
        self.field.clear()
        for f in fields:
            self.field.addItem(f, f)
        if cur and cur not in fields:
            self.field.addItem(cur, cur)
        self.field.setCurrentIndex(max(self.field.findData(cur), 0))
        self.field.blockSignals(False)
        if emit and self.field.currentData() != cur:
            state.put(self.raw, f"isosurfaces.{self.current}.field", self.field.currentData())
        self._components()

    def _components(self) -> None:
        ly = self._layer()
        n = self.window.components_of(ly.get("source", "main"), ly.get("field", ""))
        self.component.blockSignals(True)
        self.component.clear()
        if n > 1:
            for i in range(n):
                self.component.addItem(f"{i}  ({'xyz'[i] if i < 3 else i})", i)
            self.component.addItem("magnitude (real fields)", "magnitude")
            self.component.setCurrentIndex(max(self.component.findData(ly.get("component", 0)), 0))
            if ly.get("component") is None:
                ly["component"] = 0
        else:
            ly.pop("component", None)
        self.component.blockSignals(False)
        self.component.setVisible(n > 1)
        self.component_label.setVisible(n > 1)
        self.norm_info.setText(self.window.norm_info(self.current))

    # --- material ---

    def _preset_changed(self, preset: str) -> None:
        """A new preset starts with its own values."""
        state.put(self.raw, f"isosurfaces.{self.current}.material", {"preset": preset})
        self._show_material()

    def _material_option(self, key: str, value) -> None:
        mat = dict(self._layer().get("material") or {})
        mat[key] = value
        state.put(self.raw, f"isosurfaces.{self.current}.material", mat)
        self.changed.emit(f"isosurfaces.{self.current}.material.{key}")

    def _show_material(self) -> None:
        mat = self._layer().get("material") or {}
        values = {**PRESETS.get(mat.get("preset", "default"), {}), **mat}
        show_material(self.material_form, self.material_rows, values)

    def after_refresh(self) -> None:
        self._show_material()
        self._swatches()
        self.norm_info.setText(self.window.norm_info(self.current))
        self.layers.blockSignals(True)
        if self.layers.currentItem() is not None:
            self.layers.currentItem().setText(self._label(self.current, self._layer()))
        self.layers.blockSignals(False)

    def _swatches(self) -> None:
        ly = self._layer()
        if not ly:
            return
        try:
            colors = IsosurfaceLayer(mode=ly.get("mode", "dual"), levels=ly.get("levels") or [0.2],
                                     colors=ly.get("colors", [])).surface_colors()
        except (TypeError, ValueError):
            return
        n = {"dual": 2, "single": 1}.get(ly.get("mode", "dual"), len(colors))
        while self.swatch_lay.count():
            w = self.swatch_lay.takeAt(0).widget()
            if w is not None:
                w.deleteLater()
        self._swatch_buttons = []
        names = ["+", "−"] if n == 2 and ly.get("mode", "dual") == "dual" else [None] * n
        for i in range(n):
            b = ColorButton()
            b.set_rgba(colors[i])
            b.changed.connect(self._colors_changed)
            if names[i]:
                self.swatch_lay.addWidget(QLabel(names[i]))
            self.swatch_lay.addWidget(b)
            self._swatch_buttons.append(b)
        self.swatch_lay.addStretch(1)
        if self.layers.currentItem() is not None:
            self.layers.currentItem().setText(self._label(self.current, ly))

    def _colors_changed(self, *_):
        state.put(self.raw, f"isosurfaces.{self.current}.colors", [b.rgba() for b in self._swatch_buttons])
        self.changed.emit(f"isosurfaces.{self.current}.colors")

    def _select(self, i: int) -> None:
        if i >= 0:
            self.current = i
            self.refresh()

    def _add(self) -> None:
        src = next(iter(self.raw.get("sources", {"main": {}})))
        fields = self.window.fields_of(src)
        self.raw.setdefault("isosurfaces", []).append(
            {"source": src, "field": fields[0] if fields else "", "mode": "dual", "levels": [0.2]})
        self.current = len(self.raw["isosurfaces"]) - 1
        self.window.layers_changed()

    def _duplicate(self) -> None:
        if not self._layer():
            return
        self.raw["isosurfaces"].insert(self.current + 1, copy.deepcopy(self._layer()))
        self.current += 1
        self.window.layers_changed()

    def _remove(self) -> None:
        layers = self.raw.get("isosurfaces", [])
        if len(layers) <= 1:
            return
        layers.pop(self.current)
        self.current = max(0, self.current - 1)
        self.window.layers_changed()

    def _move(self, d: int) -> None:
        layers = self.raw.get("isosurfaces", [])
        j = self.current + d
        if 0 <= j < len(layers):
            layers[self.current], layers[j] = layers[j], layers[self.current]
            self.current = j
            self.window.layers_changed()


# ---------------------------------------------------------------------------
# Geometry
# ---------------------------------------------------------------------------

class GeometryPage(Page):
    title = "Geometry"

    def __init__(self, window):
        super().__init__(window)
        frame, form = card("Boundaries", "boundaries")
        self.mesh = self.bind(PathEdit("Meshes (*.msh);;All files (*)", placeholder="none: outline of the data"),
                              "geometry.mesh", on_change=lambda _: self.window.boundaries_changed())
        form.addRow("Mesh", self.mesh)
        self.names = self.bind(PathEdit("JSON (*.json)", placeholder="optional: FELiCS boundaries.json"),
                               "geometry.boundary_names", on_change=lambda _: self.window.boundaries_changed())
        form.addRow("Names", self.names)
        form.addRow(self.bind(QCheckBox("No mesh: use the outline of the data"),
                              "geometry.from_data", on_change=lambda _: self.window.boundaries_changed()))
        form.addRow(self.bind(QCheckBox("Cut the geometry to the sampled box"), "geometry.crop"))
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Boundary", "Elements", "Display", "Colour", "Opacity"])
        self.table.verticalHeader().setVisible(False)
        fit_columns(self.table, {1: 70, 2: 120, 3: 56, 4: 64})
        self.table.setSelectionMode(QAbstractItemView.NoSelection)
        theme.sized(self.table, "setMinimumHeight", 160)
        theme.sized(self.table, "setMinimumWidth", 410)       # room for the boundary names
        form.addRow(self.table)
        self.grid = OptionalFloat("auto")
        self.grid.editingFinished.connect(self._grid_spacing)
        form.addRow("Grid spacing", self.grid)
        self.status = hint("")
        form.addRow(self.status)
        self.box.addWidget(frame)

        self.sector, form = card("Azimuthal expansion of the geometry", "geometry-expansion")
        self.sector_form = form
        self.same_sector = QCheckBox("Same sector as the isosurfaces")
        self.same_sector.toggled.connect(self._sector)
        form.addRow(self.same_sector)
        self.g_extent, self.g_start = float_box(1, 360, 1, 15), float_box(-360, 360, 1, 15)
        self.g_extent.valueChanged.connect(self._sector)
        self.g_start.valueChanged.connect(self._sector)
        form.addRow("Rendered sector (°)", self.g_extent)
        form.addRow("Starting at θ (°)", self.g_start)
        form.addRow(hint("270° starting at 90° opens the walls towards the standard camera (θ = 0 is +y, 90° is +z)."))
        self.box.addWidget(self.sector)

        frame, form = card("CAD bodies (STEP)", "cad-bodies")
        self.steps = QTableWidget(0, 5)
        self.steps.setHorizontalHeaderLabels(["File", "Scale", "Display", "Opacity", ""])
        self.steps.verticalHeader().setVisible(False)
        fit_columns(self.steps, {1: 70, 2: 120, 3: 64, 4: 36})
        self.steps.setSelectionMode(QAbstractItemView.NoSelection)
        theme.sized(self.steps, "setMinimumHeight", 100)
        theme.sized(self.steps, "setMinimumWidth", 410)
        form.addRow(self.steps)
        add = QPushButton("Add STEP file…")
        add.clicked.connect(self._add_step)
        form.addRow(row(add))
        self.step_hint = hint("Scale converts CAD units to data units (e.g. 0.001 for mm → m). "
                              "Needs gmsh: pip install isoblend[step].")
        form.addRow(self.step_hint)
        self.box.addWidget(frame)

        self.material_card, form = card("Material options", "geometry-material")
        self.material_form = form
        self.material_object = combo([])
        self.material_object.currentIndexChanged.connect(lambda _: self._show_material())
        form.addRow("Object", self.material_object)
        self.material_rows = material_editors(form, GEOMETRY_PARAMETERS, self._material_option)
        reset, share = QPushButton("Reset"), QPushButton("Apply to all with this display")
        reset.setToolTip("Restore the original values of this display")
        reset.clicked.connect(self._reset_material)
        share.clicked.connect(self._share_material)
        form.addRow(row(reset, share))
        form.addRow(hint("Not visible in the preview; use Quick render to judge the material."))
        self.box.addWidget(self.material_card)
        self.finish()

    def after_refresh(self) -> None:
        self._show_sector()
        bs, err = self.window.boundaries()
        self.status.setText(err or ("" if bs else "No boundaries (no mesh given and no data outline)."))
        self.table.setRowCount(len(bs))
        styles = self.raw.get("geometry", {}).get("boundaries", {})
        from isoblend.geometry.boundaries import default_display

        for r, b in enumerate(bs):
            st = styles.get(b.name, {})
            it = QTableWidgetItem(b.name)
            it.setFlags(Qt.ItemIsEnabled)
            self.table.setItem(r, 0, it)
            it = QTableWidgetItem(str(b.n_cells))
            it.setFlags(Qt.ItemIsEnabled)
            self.table.setItem(r, 1, it)
            disp = combo([(DISPLAY_LABELS[d], d) for d in GEOMETRY_DISPLAYS])
            disp.setCurrentIndex(disp.findData(st.get("display", default_display(b))))
            disp.currentIndexChanged.connect(lambda _, n=b.name, w=disp: self._style(n, "display", w.currentData()))
            self.table.setCellWidget(r, 2, disp)
            col = ColorButton()
            dflt = [0.92, 0.96, 1.0, 1.0] if st.get("display") == "glass" else [0.78, 0.79, 0.81, 1.0]
            col.set_rgba(st.get("color") or dflt)
            col.changed.connect(lambda c, n=b.name: self._style(n, "color", c))
            self.table.setCellWidget(r, 3, col)
            alpha = float_box(0, 1, 2, 0.1)
            alpha.setValue(st.get("alpha", 1.0))
            alpha.valueChanged.connect(lambda v, n=b.name: self._style(n, "alpha", v))
            self.table.setCellWidget(r, 4, alpha)
        spacings = {s.get("grid_spacing") for s in styles.values() if s.get("grid_spacing")}
        self.grid.set_value(next(iter(spacings)) if len(spacings) == 1 else None)

        steps = self.raw.get("geometry", {}).get("step", [])
        self.steps.setRowCount(len(steps))
        for r, st in enumerate(steps):
            it = QTableWidgetItem(Path(st.get("path", "")).name)
            it.setToolTip(st.get("path", ""))
            it.setFlags(Qt.ItemIsEnabled)
            self.steps.setItem(r, 0, it)
            sc = OptionalFloat("1")
            sc.set_value(st.get("scale", 1.0))
            sc.editingFinished.connect(lambda r=r, w=sc: self._step(r, "scale", w.value() or 1.0))
            self.steps.setCellWidget(r, 1, sc)
            disp = combo([(DISPLAY_LABELS[d], d) for d in GEOMETRY_DISPLAYS])
            disp.setCurrentIndex(disp.findData(st.get("display", "glass")))
            disp.currentIndexChanged.connect(lambda _, r=r, w=disp: self._step(r, "display", w.currentData()))
            self.steps.setCellWidget(r, 2, disp)
            alpha = float_box(0, 1, 2, 0.1)
            alpha.setValue(st.get("alpha", 1.0))
            alpha.valueChanged.connect(lambda v, r=r: self._step(r, "alpha", v))
            self.steps.setCellWidget(r, 3, alpha)
            rm = QPushButton("✕")
            rm.clicked.connect(lambda _, r=r: self._remove_step(r))
            self.steps.setCellWidget(r, 4, rm)
        from isoblend.geometry import gmsh_available

        self.step_hint.setVisible(True)
        if not gmsh_available():
            self.step_hint.setText("STEP import needs gmsh, which is not installed: pip install isoblend[step]")
        self._fill_objects()

    # --- material ---

    def _objects(self) -> list[tuple[str, tuple, str]]:
        """(label, key, display) of the visible boundaries and CAD files."""
        from isoblend.geometry.boundaries import default_display

        geo = self.raw.get("geometry", {})
        styles = geo.get("boundaries", {})
        out = [(b.name, ("boundary", b.name), styles.get(b.name, {}).get("display", default_display(b)))
               for b in self.window.boundaries()[0]]
        out += [(Path(st.get("path", "")).name, ("step", i), st.get("display", "glass"))
                for i, st in enumerate(geo.get("step", []))]
        return [o for o in out if o[2] != "empty"]

    def _fill_objects(self) -> None:
        w, objects = self.material_object, self._objects()
        chosen = w.currentData()
        w.blockSignals(True)
        w.clear()
        for name, key, display in objects:
            w.addItem(f"{name}  ({DISPLAY_LABELS[display]})", (key, display))
            if chosen is not None and chosen[0] == key:
                w.setCurrentIndex(w.count() - 1)
        w.blockSignals(False)
        self.material_card.setVisible(bool(objects))
        self._show_material()

    def _object_style(self, key: tuple, create: bool = False) -> dict:
        """The part of the config that styles an object ({} if it has none yet)."""
        kind, which = key
        if kind == "step":
            return self.raw["geometry"]["step"][which]
        if create:
            return self._own_style(which)
        return self.raw.get("geometry", {}).get("boundaries", {}).get(which, {})

    def _show_material(self) -> None:
        if self.material_object.currentData() is None:
            return
        key, display = self.material_object.currentData()
        st = self._object_style(key)
        show_material(self.material_form, self.material_rows,
                      geometry_material(display, st.get("material"), st.get("roughness")))

    def _material_option(self, name: str, value) -> None:
        st = self._object_style(self.material_object.currentData()[0], create=True)
        st["material"] = {**(st.get("material") or {}), name: value}
        self.changed.emit(f"geometry.material.{name}")

    def _reset_material(self) -> None:
        st = self._object_style(self.material_object.currentData()[0])
        st.pop("material", None)
        st.pop("roughness", None)
        self._show_material()
        self.changed.emit("geometry.material")

    def _share_material(self) -> None:
        """Give all objects with the same display the values shown."""
        key, display = self.material_object.currentData()
        st = self._object_style(key)
        values = geometry_material(display, st.get("material"), st.get("roughness"))
        for _, other, d in self._objects():
            if d == display:
                self._object_style(other, create=True)["material"] = dict(values)
        self.changed.emit("geometry.material")

    def _show_sector(self) -> None:
        self.sector.setVisible(state.get(self.raw, "coordinates.system") == "cylindrical")
        own = state.get(self.raw, "geometry.theta_range_deg")
        t0, t1 = own or state.get(self.raw, "coordinates.theta_range_deg")
        for w, v in ((self.same_sector, own is None), (self.g_start, t0), (self.g_extent, t1 - t0)):
            w.blockSignals(True)
            w.setChecked(v) if w is self.same_sector else w.setValue(v)
            w.blockSignals(False)
        for w in (self.g_start, self.g_extent):
            self.sector_form.setRowVisible(w, own is not None)

    def _sector(self, *_) -> None:
        t0 = self.g_start.value()
        state.put(self.raw, "geometry.theta_range_deg",
                  None if self.same_sector.isChecked() else [t0, t0 + self.g_extent.value()])
        self._show_sector()
        self.changed.emit("geometry.theta_range_deg")

    def _own_style(self, name: str) -> dict:
        """The style of a boundary in the config, added with its default display if missing."""
        styles = self.raw.setdefault("geometry", {}).setdefault("boundaries", {})
        if name not in styles:
            from isoblend.geometry.boundaries import default_display

            b = next(b for b in self.window.boundaries()[0] if b.name == name)
            styles[name] = {"display": default_display(b)}
        return styles[name]

    def _style(self, name: str, key: str, value) -> None:
        st = self._own_style(name)
        st[key] = value
        if key == "display":
            st.pop("material", None)               # a new display starts with its own values
            if value == "solid_grid" and self.grid.value():
                st["grid_spacing"] = self.grid.value()
            self._fill_objects()
        self.changed.emit(f"geometry.boundaries.{name}.{key}")

    def _grid_spacing(self) -> None:
        v = self.grid.value()
        for st in self.raw.setdefault("geometry", {}).setdefault("boundaries", {}).values():
            if v is None:
                st.pop("grid_spacing", None)
            else:
                st["grid_spacing"] = v
        self.changed.emit("geometry.boundaries")

    def _step(self, r: int, key: str, value) -> None:
        st = self.raw["geometry"]["step"][r]
        st[key] = value
        if key == "display":
            st.pop("material", None)
            self._fill_objects()
        self.changed.emit(f"geometry.step.{r}.{key}")

    def _add_step(self) -> None:
        p, _ = QFileDialog.getOpenFileName(self, "CAD file", "", CAD_FILTER)
        if p:
            self.raw.setdefault("geometry", {}).setdefault("step", []).append(
                {"path": p, "scale": 1.0, "display": "glass"})
            self.refresh()
            self.changed.emit("geometry.step")

    def _remove_step(self, r: int) -> None:
        self.raw["geometry"]["step"].pop(r)
        self.refresh()
        self.changed.emit("geometry.step")


# ---------------------------------------------------------------------------
# Animation, scene, render
# ---------------------------------------------------------------------------

class AnimationPage(Page):
    title = "Animation"

    def __init__(self, window):
        super().__init__(window)
        frame, form = card("Time", "time")
        form.addRow("Frames", self.bind(int_box(1, 100000), "animation.frames"))
        form.addRow("Periods", self.bind(float_box(0.01, 1000, 3, 0.5), "animation.periods"))
        form.addRow("Frames per second", self.bind(int_box(1, 240), "animation.fps"))
        form.addRow("ω override", self.bind(OptionalFloat("from the data"), "animation.omega"))
        form.addRow(hint("q(x, t) = Re[q̂ e^{−iωt}] is evaluated at each frame. A single frame renders "
                         "an image; static fields (magnitude, real data) always give one image."))
        self.box.addWidget(frame)
        frame, form = card("Phase", "phase")
        form.addRow("Reference", self.bind(combo([("first layer peaks at t = 0", "auto"),
                                                  ("phase of the file", "none")]), "animation.phase_reference"))
        form.addRow("Offset (°)", self.bind(float_box(-360, 360, 1, 15), "animation.phase_offset_deg"))
        self.box.addWidget(frame)
        self.finish()


class ScenePage(Page):
    title = "Camera & light"

    def __init__(self, window):
        super().__init__(window)
        frame, form = card("Camera", "camera")
        self.cam_form = form
        self.views = combo(list(VIEWS))
        self.views.currentIndexChanged.connect(self._preset_view)
        form.addRow("View", self.views)
        self.rot = [float_box(-360, 360, 1, 5) for _ in range(3)]
        for w in self.rot:
            w.valueChanged.connect(lambda _: self._rotate([b.value() for b in self.rot]))
        form.addRow("Rotation x, y, z (°)", row(*self.rot))
        form.addRow("Up in the image", self.bind(combo(["x", "y", "z"]), "camera.up_axis",
                                                 on_change=lambda _: state.delete(self.raw, "camera.up")))
        form.addRow("Projection", self.bind(combo([("perspective", False), ("orthographic", True)]),
                                            "camera.orthographic"))
        self.fov = self.bind(float_box(1, 170, 1, 5), "camera.fov_deg")
        form.addRow("Field of view (°)", self.fov)
        self.ortho = self.bind(OptionalFloat("auto"), "camera.ortho_scale")
        form.addRow("Visible width", self.ortho)
        form.addRow("Fit", self.bind(combo([("isosurfaces + geometry", "scene"), ("isosurfaces", "surfaces"),
                                            ("whole data box", "data")]), "camera.fit"))
        form.addRow("Margin", self.bind(float_box(0.5, 3, 2, 0.05), "camera.margin"))
        self.loc, self.tgt = [[OptionalFloat("auto") for _ in range(3)] for _ in range(2)]
        for w in self.loc:
            w.editingFinished.connect(lambda: self._point("location", self.loc))
        for w in self.tgt:
            w.editingFinished.connect(lambda: self._point("target", self.tgt))
        form.addRow("Position x, y, z", row(*self.loc))
        form.addRow("Look at x, y, z", row(*self.tgt))
        self.cam_info = hint("")
        form.addRow(self.cam_info)
        use, clear = QPushButton("Use the preview's view"), QPushButton("Standard view")
        use.setProperty("role", "primary")
        use.clicked.connect(self.window.use_preview_camera)
        clear.clicked.connect(self._auto_camera)
        form.addRow(row(use, clear))
        self.box.addWidget(frame)

        frame, form = card("Light", "light")
        form.addRow("Rig", self.bind(combo([("studio (key, fill, rim)", "studio"), ("none", "none")]),
                                     "lighting.preset"))
        form.addRow("Intensity", self.bind(float_box(0, 20, 2, 0.1), "lighting.intensity"))
        form.addRow(self.bind(QCheckBox("Sky gradient world"), "lighting.world_gradient"))
        form.addRow("World strength", self.bind(float_box(0, 10, 2, 0.05), "lighting.world_strength"))
        form.addRow("Background", self.bind(ColorButton(), "lighting.background"))
        self.box.addWidget(frame)

        frame, form = card("Isosurface meshes", "isosurface-meshes")
        form.addRow(self.bind(QCheckBox("Field-gradient normals (smoother)"), "surfaces.gradient_normals"))
        form.addRow("Smoothing iterations", self.bind(int_box(0, 200), "surfaces.smooth_iterations"))
        form.addRow("Smoothing", self.bind(combo(["laplacian", "smooth"]), "surfaces.smooth_type"))
        form.addRow("Subdivision", self.bind(int_box(0, 3), "surfaces.subdivision_levels"))
        self.box.addWidget(frame)
        self.finish()

    def after_refresh(self) -> None:
        self.show_camera()

    def show_camera(self) -> None:
        """The camera in numbers; automatic values appear as grey placeholders."""
        now = self.window.current_camera()
        location = state.get(self.raw, "camera.location")
        fixed = location or state.get(self.raw, "camera.view_direction")
        angles = now["rotation"] if now and fixed else state.get(self.raw, "camera.rotation_deg")
        for w, v in zip(self.rot, angles, strict=True):
            w.blockSignals(True)
            w.setValue(v)
            w.blockSignals(False)
        for key, boxes in (("location", self.loc), ("target", self.tgt)):
            vals = state.get(self.raw, f"camera.{key}") or [None] * 3
            for i, w in enumerate(boxes):
                w.set_value(vals[i])
                w.setPlaceholderText(f"{now[key][i]:.4g}" if now else "auto")
        ortho = bool(state.get(self.raw, "camera.orthographic"))
        self.cam_form.setRowVisible(self.fov, not ortho)
        self.cam_form.setRowVisible(self.ortho, ortho)
        if now and now["ortho_scale"]:
            self.ortho.setPlaceholderText(f"auto ({now['ortho_scale']:.4g})")
        self.cam_info.setText("Fixed position: Fit and Margin do not move the camera." if location else
                              "Automatic position: the scene fills the image.")

    def _changed_camera(self) -> None:
        self.changed.emit("camera")               # the window updates the preview and calls show_camera

    def _preset_view(self, _i: int) -> None:
        rot = self.views.currentData()
        self.views.blockSignals(True)
        self.views.setCurrentIndex(0)
        self.views.blockSignals(False)
        if rot:
            self._rotate(rot)

    def _rotate(self, rot) -> None:
        """Turn the scene; a camera with a fixed position moves around the point it looks at."""
        from isoblend.scene_math import from_blender, view_from_rotation

        rot = [float(a) for a in rot]
        now = self.window.current_camera()
        state.put(self.raw, "camera.rotation_deg", rot)
        state.delete(self.raw, "camera.view_direction")
        if state.get(self.raw, "camera.location") and now:
            axis = state.get(self.raw, "camera.up_axis")
            back, up = (from_blender(v, axis) for v in view_from_rotation(rot))
            dist = math.dist(now["location"], now["target"])
            state.put(self.raw, "camera.target", now["target"])
            state.put(self.raw, "camera.location", [t + dist * float(b)
                                                    for t, b in zip(now["target"], back, strict=True)])
            state.put(self.raw, "camera.up", [float(u) for u in up])
        self._changed_camera()

    def _point(self, key: str, boxes) -> None:
        """Position or look-at point: all empty = automatic, single empty entries keep their current value."""
        vals = [w.value() for w in boxes]
        if vals == (state.get(self.raw, f"camera.{key}") or [None] * 3):
            return
        if all(v is None for v in vals):
            state.delete(self.raw, f"camera.{key}")
            if key == "location":
                state.delete(self.raw, "camera.up")
        else:
            now = self.window.current_camera()
            fill = now[key] if now else [0.0] * 3
            state.put(self.raw, f"camera.{key}", [f if v is None else v for v, f in zip(vals, fill, strict=True)])
        self._changed_camera()

    def _auto_camera(self) -> None:
        for k in ("location", "target", "up", "view_direction", "rotation_deg", "rotation_euler_deg", "ortho_scale"):
            state.delete(self.raw, f"camera.{k}")
        self.refresh()
        self._changed_camera()


class RenderPage(Page):
    title = "Render"

    def __init__(self, window):
        super().__init__(window)
        frame, form = card("Blender", "blender")
        form.addRow("Engine", self.bind(combo([("Cycles (ray tracing)", "CYCLES"), ("EEVEE (fast)", "EEVEE"),
                                               ("Workbench (draft)", "WORKBENCH")]), "render.engine"))
        form.addRow("Samples", self.bind(int_box(1, 100000), "render.samples"))
        self.w, self.h = int_box(16, 16384), int_box(16, 16384)
        self.bind(self.w, "render.resolution.0")
        self.bind(self.h, "render.resolution.1")
        presets = combo([("presets…", None), ("1280 × 720", (1280, 720)), ("1920 × 1080", (1920, 1080)),
                         ("2560 × 1440", (2560, 1440)), ("3840 × 2160", (3840, 2160)), ("1080 × 1080", (1080, 1080))])
        presets.currentIndexChanged.connect(lambda _: self._preset(presets))
        form.addRow("Resolution", row(self.w, "×", self.h, presets))
        form.addRow("Device", self.bind(combo([("auto (GPU if available)", "auto"), ("GPU", "GPU"), ("CPU", "CPU")]),
                                        "render.device"))
        form.addRow(self.bind(QCheckBox("Denoise"), "render.denoise"))
        form.addRow(self.bind(QCheckBox("Transparent background (PNG alpha)"), "render.transparent_background"))
        form.addRow("Colour", self.bind(combo(["Standard", "AgX", "Filmic"]), "render.view_transform"))
        form.addRow("Exposure", self.bind(float_box(-10, 10, 2, 0.1), "render.exposure"))
        form.addRow("Blender", self.window.blender_label)
        self.box.addWidget(frame)

        frame, form = card("Output", "output")
        form.addRow("Folder", self.bind(PathEdit(directory=True), "output.dir"))
        form.addRow("Name", self.bind(QLineEdit(), "output.name"))
        form.addRow(self.bind(QCheckBox("Make a video (ffmpeg)"), "output.video"))
        form.addRow(self.bind(QCheckBox("Save the Blender scene (.blend)"), "output.save_blend"))
        form.addRow(hint("Each render goes to its own folder <name>_<date>; the video is written next to it."))
        self.box.addWidget(frame)
        self.finish()

    def _preset(self, w: QComboBox) -> None:
        v = w.currentData()
        if v:
            self.w.setValue(v[0])
            self.h.setValue(v[1])
        w.blockSignals(True)
        w.setCurrentIndex(0)
        w.blockSignals(False)
