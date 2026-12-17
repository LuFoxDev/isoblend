"""
Config schema v1.

A config is one JSON object:

    {
      "schema_version": 1,
      "sources":     {"response": {"path": "...xmf"}, "forcing": {"path": "...xmf"}},
      "coordinates": {"system": "cartesian2d", "wavenumber": 10.47, "wave": "travelling"},
      "sampling":    {"resolution": [200, 80, 80], "crop": {"x": [-1, 5]}},
      "isosurfaces": [{"source": "response", "field": "ux", "mode": "dual", "levels": [0.2]}],
      "animation":   {"frames": 60, "periods": 1},
      "surfaces":    {"gradient_normals": true},
      "camera":      {"up_axis": "y", "fov_deg": 30},
      "lighting":    {"preset": "studio"},
      "render":      {"engine": "CYCLES", "samples": 128, "resolution": [1920, 1080]},
      "output":      {"dir": "output", "video": true},
      "geometry":    {}
    }

"source": {...} is accepted as shorthand for "sources": {"main": {...}}.
All positions (camera, lights) are in the physical coordinates of the data;
camera.up_axis says which physical axis points up in the image.
geometry is kept as a plain dict until its schema is defined (roadmap phase 3).
"""

from __future__ import annotations

from dataclasses import dataclass
from dataclasses import field as _field

SCHEMA_VERSION = 1

COORDINATE_SYSTEMS = ("cartesian3d", "cartesian2d", "cylindrical")
WAVES = ("travelling", "standing")
PARTS = ("real", "imag", "abs", "phase", "cos_phase")
MODES = ("single", "dual", "multi")
SCALES = ("relative", "absolute")
NORMALIZATIONS = ("max", "median")
SYMMETRY_MODES = ("sym", "antisym")
FORMATS = ("auto", "xdmf", "felics_h5", "vtu")
MATERIAL_PRESETS = ("default", "brushed_glass", "water")
UP_AXES = ("x", "y", "z")
ENGINES = ("CYCLES", "EEVEE", "WORKBENCH")
LIGHTING_PRESETS = ("studio", "none")
SMOOTH_TYPES = ("laplacian", "smooth")

RED = (1.0, 0.15, 0.05, 1.0)
BLUE = (0.05, 0.15, 1.0, 1.0)
YELLOW = (1.0, 0.80, 0.05, 1.0)
LIGHT_BLUE = (0.05, 0.65, 1.0, 1.0)


class ConfigError(ValueError):
    pass


def _choice(where: str, value, options) -> None:
    if value not in options:
        raise ConfigError(f"{where}: {value!r} is not one of {list(options)}")


def _range2(where: str, value) -> None:
    if value is not None and (not isinstance(value, (list, tuple)) or len(value) != 2):
        raise ConfigError(f"{where}: expected [min, max], got {value!r}")


@dataclass
class SymmetryConfig:
    """Mirror half-domain data across a plane (see isoblend.core.symmetry.mirror)."""

    axis: str = "z"
    position: float | None = None        # None: the data's maximum along axis
    mode: str = "sym"
    normal_components: list[str] = _field(default_factory=lambda: ["uz", "w"])

    def validate(self, where: str) -> None:
        _choice(f"{where}.axis", self.axis, ("x", "y", "z"))
        _choice(f"{where}.mode", self.mode, SYMMETRY_MODES)


@dataclass
class SourceConfig:
    path: str = ""
    format: str = "auto"
    # Angular frequency ω (real part animates). None: from the file (FELiCS
    # name / <Time> / .h5), else 0. frequency_hz is an alternative (ω = 2πf).
    omega: float | None = None
    frequency_hz: float | None = None
    symmetry: SymmetryConfig | None = None

    def validate(self, where: str) -> None:
        if not self.path:
            raise ConfigError(f"{where}.path is empty")
        _choice(f"{where}.format", self.format, FORMATS)
        if self.omega is not None and self.frequency_hz is not None:
            raise ConfigError(f"{where}: set either omega or frequency_hz, not both")
        if self.symmetry is not None:
            self.symmetry.validate(f"{where}.symmetry")


@dataclass
class CoordinatesConfig:
    system: str = "cartesian3d"
    # cartesian2d: Q = q̂(x, y) e^{iβz} (travelling) or the ±β average (standing)
    wavenumber: float = 0.0
    wave: str = "travelling"
    spanwise_components: list[str] = _field(default_factory=lambda: ["uz", "w"])
    # spanwise extent: z_range [z0, z1] or z_periods × 2π/β starting at 0
    z_range: list[float] | None = None
    z_periods: float = 1.0
    # cylindrical: Q = q̂(x, r) e^{imθ}; θ in degrees, e.g. [0, 180] shows half
    m: float = 0.0
    theta_range_deg: list[float] = _field(default_factory=lambda: [0.0, 360.0])

    def validate(self, where: str) -> None:
        _choice(f"{where}.system", self.system, COORDINATE_SYSTEMS)
        _choice(f"{where}.wave", self.wave, WAVES)
        _range2(f"{where}.z_range", self.z_range)
        _range2(f"{where}.theta_range_deg", self.theta_range_deg)
        if self.system == "cartesian2d" and self.z_range is None and self.wavenumber == 0:
            raise ConfigError(f"{where}: cartesian2d with wavenumber 0 needs an explicit z_range")
        if self.z_periods <= 0:
            raise ConfigError(f"{where}.z_periods must be > 0")
        t0, t1 = self.theta_range_deg
        if not 0 < t1 - t0 <= 360:
            raise ConfigError(f"{where}.theta_range_deg must span (0, 360] degrees")

    def z_extent(self) -> tuple[float, float]:
        import math

        if self.z_range is not None:
            return float(self.z_range[0]), float(self.z_range[1])
        return 0.0, self.z_periods * 2.0 * math.pi / abs(self.wavenumber)


@dataclass
class SamplingConfig:
    # (nx, ny, nz) on a Cartesian grid, (nx, nr, nθ) on a cylindrical grid
    resolution: list[int] = _field(default_factory=lambda: [200, 100, 100])
    # physical bounds per axis: {"x": [min, max], "y": [...], "z"/"r": [...]}; None = data bound
    crop: dict = _field(default_factory=dict)
    # mask factor for holes / outside the data (see isoblend.core.interpolate)
    hole_factor: float = 2.0
    # Gaussian pre-filter before marching cubes, in voxels (0 = off)
    smoothing_sigma: float = 0.0

    def validate(self, where: str) -> None:
        if len(self.resolution) != 3 or any(int(n) < 2 for n in self.resolution):
            raise ConfigError(f"{where}.resolution must be 3 integers >= 2, got {self.resolution}")
        for k, v in self.crop.items():
            _choice(f"{where}.crop key", k, ("x", "y", "z", "r"))
            _range2(f"{where}.crop.{k}", v)


@dataclass
class IsosurfaceLayer:
    field: str = ""
    source: str = "main"
    component: int | str | None = None       # vector fields: index or "magnitude"
    part: str = "real"
    # single: +level; dual: ±level; multi: one surface per level (own colour each)
    mode: str = "dual"
    levels: list[float] = _field(default_factory=lambda: [0.2])
    scale: str = "relative"                   # relative: level × normalisation
    normalization: str = "max"
    # dual: [positive, negative]; single: [colour]; multi: one per level
    colors: list[list[float]] = _field(default_factory=list)
    alpha: float = 1.0
    material: dict = _field(default_factory=dict)
    name: str | None = None

    def validate(self, where: str) -> None:
        if not self.field:
            raise ConfigError(f"{where}.field is empty")
        _choice(f"{where}.part", self.part, PARTS)
        _choice(f"{where}.mode", self.mode, MODES)
        _choice(f"{where}.scale", self.scale, SCALES)
        _choice(f"{where}.normalization", self.normalization, NORMALIZATIONS)
        if not self.levels:
            raise ConfigError(f"{where}.levels is empty")
        if self.mode == "single" and len(self.levels) != 1:
            raise ConfigError(f"{where}: mode 'single' takes exactly one level")
        _choice(f"{where}.material.preset", self.material.get("preset", "default"), MATERIAL_PRESETS)
        if not 0.0 <= self.alpha <= 1.0:
            raise ConfigError(f"{where}.alpha must be in [0, 1]")

    def label(self, index: int) -> str:
        return self.name or f"{self.source}.{self.field}" + (
            f"[{self.component}]" if self.component is not None else "") + f".{self.part}#{index}"

    def surface_colors(self) -> list[tuple]:
        """Colour of each surface this layer draws, in the order of pipeline.frame()."""
        cols = [tuple(c) for c in self.colors]
        if self.mode == "dual":
            pos = cols[0] if len(cols) > 0 else RED
            neg = cols[1] if len(cols) > 1 else BLUE
            return [pos, neg] * len(self.levels)
        if self.mode == "single":
            return [cols[0] if cols else RED]
        return [cols[i] if i < len(cols) else RED for i in range(len(self.levels))]


@dataclass
class AnimationConfig:
    frames: int = 100
    periods: float = 1.0
    fps: int = 25
    omega: float | None = None          # None: from the reference layer's source
    # "auto": rotate all fields by one phase so the first layer's field peaks
    # real and positive at t = 0; "none": keep the file's phase
    phase_reference: str = "auto"
    phase_offset_deg: float = 0.0

    def validate(self, where: str) -> None:
        if self.frames < 1:
            raise ConfigError(f"{where}.frames must be >= 1")
        if self.periods <= 0:
            raise ConfigError(f"{where}.periods must be > 0")
        _choice(f"{where}.phase_reference", self.phase_reference, ("auto", "none"))


@dataclass
class SurfacesConfig:
    """Mesh treatment shared by all isosurfaces."""

    # shade with the field-gradient normals from marching cubes (Cartesian grids)
    gradient_normals: bool = True
    # Blender smoothing modifier on every isosurface (0 iterations = off);
    # "laplacian" keeps the volume, "smooth" is stronger but shrinks slightly
    smooth_type: str = "laplacian"
    smooth_iterations: int = 0
    smooth_factor: float = 0.5
    subdivision_levels: int = 0

    def validate(self, where: str) -> None:
        _choice(f"{where}.smooth_type", self.smooth_type, SMOOTH_TYPES)
        if self.smooth_iterations < 0 or self.subdivision_levels < 0:
            raise ConfigError(f"{where}: smooth_iterations / subdivision_levels must be >= 0")


@dataclass
class CameraConfig:
    """
    Camera in physical data coordinates. Without location the camera is placed
    automatically: it looks at target (default: centre of the data) along
    view_direction (default: from front-left above) and backs off until the
    whole data box fits into the image (margin > 1 leaves space around it).
    """

    up_axis: str = "y"                       # physical axis pointing up in the image
    # automatic framing: "surfaces" fits the isosurfaces of the first frame,
    # "data" the whole sampled box
    fit: str = "surfaces"
    location: list[float] | None = None
    target: list[float] | None = None
    up: list[float] | None = None            # default: the up_axis direction
    view_direction: list[float] | None = None  # from target towards the camera
    fov_deg: float = 30.0
    orthographic: bool = False
    ortho_scale: float | None = None         # visible width; None = fit
    margin: float = 1.05
    # Blender Euler XYZ override in degrees (as shown in Blender's UI)
    rotation_euler_deg: list[float] | None = None
    zoom_percent: float = 0.0                # cinematic zoom-in over zoom_frames
    zoom_frames: int = 50

    def validate(self, where: str) -> None:
        _choice(f"{where}.up_axis", self.up_axis, UP_AXES)
        _choice(f"{where}.fit", self.fit, ("surfaces", "data"))
        for key in ("location", "target", "up", "view_direction", "rotation_euler_deg"):
            v = getattr(self, key)
            if v is not None and len(v) != 3:
                raise ConfigError(f"{where}.{key} must have 3 entries")
        if not 0 < self.fov_deg < 180:
            raise ConfigError(f"{where}.fov_deg must be in (0, 180)")
        if self.margin <= 0:
            raise ConfigError(f"{where}.margin must be > 0")


@dataclass
class LightingConfig:
    # "studio": key/fill/rim area lights placed relative to camera and data
    preset: str = "studio"
    intensity: float = 1.0                   # scales the preset lights
    # extra lights (physical coordinates): {"type": "AREA"|"POINT"|"SPOT"|"SUN",
    # "location", "target", "energy", "size", "color", "shadow"}
    lights: list[dict] = _field(default_factory=list)
    # world: lighting/reflections from a ground→horizon→zenith gradient (or a
    # flat world_color), while the camera sees background (None = the world)
    world_gradient: bool = True
    world_color: list[float] = _field(default_factory=lambda: [0.8, 0.8, 0.8, 1.0])
    world_strength: float = 0.45
    ground_color: list[float] = _field(default_factory=lambda: [0.35, 0.37, 0.40, 1.0])
    horizon_color: list[float] = _field(default_factory=lambda: [1.0, 1.0, 1.0, 1.0])
    zenith_color: list[float] = _field(default_factory=lambda: [0.62, 0.72, 0.85, 1.0])
    background: list[float] | None = _field(default_factory=lambda: [1.0, 1.0, 1.0, 1.0])

    def validate(self, where: str) -> None:
        _choice(f"{where}.preset", self.preset, LIGHTING_PRESETS)
        for i, light in enumerate(self.lights):
            if "location" not in light:
                raise ConfigError(f"{where}.lights[{i}] needs a location")


@dataclass
class RenderConfig:
    engine: str = "CYCLES"
    samples: int = 128
    resolution: list[int] = _field(default_factory=lambda: [1920, 1080])
    device: str = "auto"                     # auto (GPU if available) | CPU | GPU
    denoise: bool = True
    transparent_background: bool = False
    # colour management: "Standard" keeps a white background white; "AgX"
    # rolls highlights off smoothly. look e.g. "Medium High Contrast"
    view_transform: str = "Standard"
    look: str = "None"
    exposure: float = 0.0
    # Cycles light paths; raise for stacked transparent / glass surfaces
    max_bounces: int | None = None
    transmission_bounces: int | None = None
    transparent_max_bounces: int | None = None

    def validate(self, where: str) -> None:
        _choice(f"{where}.engine", self.engine, ENGINES)
        _choice(f"{where}.device", self.device, ("auto", "CPU", "GPU"))
        if len(self.resolution) != 2 or min(self.resolution) < 16:
            raise ConfigError(f"{where}.resolution must be [width, height] (>= 16 px)")
        if self.samples < 1:
            raise ConfigError(f"{where}.samples must be >= 1")


@dataclass
class OutputConfig:
    dir: str = "output"                      # relative to the config file
    name: str | None = None                  # run name; default: config file name
    video: bool = True                       # assemble frames with ffmpeg (> 1 frame)
    ffmpeg: str = "ffmpeg"
    save_blend: bool = False                 # save the scene (first frame) as .blend


@dataclass
class Config:
    schema_version: int = SCHEMA_VERSION
    sources: dict[str, SourceConfig] = _field(default_factory=dict)
    coordinates: CoordinatesConfig = _field(default_factory=CoordinatesConfig)
    sampling: SamplingConfig = _field(default_factory=SamplingConfig)
    isosurfaces: list[IsosurfaceLayer] = _field(default_factory=list)
    animation: AnimationConfig = _field(default_factory=AnimationConfig)
    surfaces: SurfacesConfig = _field(default_factory=SurfacesConfig)
    camera: CameraConfig = _field(default_factory=CameraConfig)
    lighting: LightingConfig = _field(default_factory=LightingConfig)
    render: RenderConfig = _field(default_factory=RenderConfig)
    output: OutputConfig = _field(default_factory=OutputConfig)
    geometry: dict = _field(default_factory=dict)

    def validate(self) -> Config:
        if self.schema_version != SCHEMA_VERSION:
            raise ConfigError(f"schema_version {self.schema_version} is not supported "
                              f"(this isoblend reads version {SCHEMA_VERSION})")
        if not self.sources:
            raise ConfigError("no sources: set 'sources' (or the shorthand 'source')")
        for name, src in self.sources.items():
            src.validate(f"sources.{name}")
        self.coordinates.validate("coordinates")
        self.sampling.validate("sampling")
        if not self.isosurfaces:
            raise ConfigError("no isosurfaces defined")
        for i, layer in enumerate(self.isosurfaces):
            layer.validate(f"isosurfaces[{i}]")
            if layer.source not in self.sources:
                raise ConfigError(f"isosurfaces[{i}].source {layer.source!r} is not one of "
                                  f"{list(self.sources)}")
        self.animation.validate("animation")
        self.surfaces.validate("surfaces")
        self.camera.validate("camera")
        self.lighting.validate("lighting")
        self.render.validate("render")
        return self
