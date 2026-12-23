"""Load, validate and save isoblend configs (schema in :mod:`isoblend.config.schema`)."""

from __future__ import annotations

import dataclasses
import difflib
import json
import os
import re
import types
import typing
from pathlib import Path

from isoblend.config.schema import (
    SCHEMA_VERSION,
    AnimationConfig,
    CameraConfig,
    Config,
    ConfigError,
    CoordinatesConfig,
    GeometryConfig,
    GeometryStyle,
    IsosurfaceLayer,
    LightingConfig,
    OutputConfig,
    RenderConfig,
    SamplingConfig,
    SourceConfig,
    StepImport,
    SurfacesConfig,
    SymmetryConfig,
)

__all__ = ["SCHEMA_VERSION", "AnimationConfig", "CameraConfig", "Config", "ConfigError",
           "CoordinatesConfig", "GeometryConfig", "GeometryStyle", "IsosurfaceLayer", "LightingConfig",
           "OutputConfig", "RenderConfig", "SamplingConfig", "SourceConfig", "StepImport", "SurfacesConfig",
           "SymmetryConfig", "config_from_dict", "config_to_dict", "load_config", "save_config"]


# keys of removed features: ignored, so that older configs still load
RETIRED = {"camera": ("zoom_percent", "zoom_frames")}


def _expand_env(obj):
    if isinstance(obj, str):
        return re.sub(r"\$\{([^}]+)\}", lambda m: os.environ.get(m.group(1), m.group(0)), obj)
    if isinstance(obj, dict):
        return {k: _expand_env(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_expand_env(v) for v in obj]
    return obj


def _dataclass_in(tp):
    """The dataclass inside a type hint such as X, X | None, Optional[X]."""
    if dataclasses.is_dataclass(tp):
        return tp
    if typing.get_origin(tp) in (typing.Union, types.UnionType):
        for arg in typing.get_args(tp):
            if dataclasses.is_dataclass(arg):
                return arg
    return None


def _build(cls, data, where: str):
    if not isinstance(data, dict):
        raise ConfigError(f"{where}: expected an object, got {type(data).__name__}")
    hints = typing.get_type_hints(cls)
    names = [f.name for f in dataclasses.fields(cls)]
    kwargs = {}
    for key, value in data.items():
        if key.startswith("_"):          # "_comment" etc. are allowed and ignored
            continue
        if key in RETIRED.get(where, ()):
            continue
        if key not in names:
            hint = difflib.get_close_matches(key, names, n=1)
            raise ConfigError(f"{where}: unknown key {key!r}" + (f" — did you mean {hint[0]!r}?" if hint else
                                                                 f". Valid keys: {names}"))
        kwargs[key] = _convert(hints[key], value, f"{where}.{key}" if where else key)
    return cls(**kwargs)


def _convert(tp, value, where: str):
    if value is None:
        return None
    dc = _dataclass_in(tp)
    if dc is not None:
        return _build(dc, value, where)
    origin, args = typing.get_origin(tp), typing.get_args(tp)
    if origin is list and args and dataclasses.is_dataclass(args[0]):
        if not isinstance(value, list):
            raise ConfigError(f"{where}: expected a list")
        return [_build(args[0], v, f"{where}[{i}]") for i, v in enumerate(value)]
    if origin is dict and len(args) == 2 and dataclasses.is_dataclass(args[1]):
        if not isinstance(value, dict):
            raise ConfigError(f"{where}: expected an object")
        return {k: _build(args[1], v, f"{where}.{k}") for k, v in value.items()}
    return value


def config_from_dict(raw: dict, base_dir: str | Path | None = None) -> Config:
    """Build and validate a Config. Relative source paths are resolved against base_dir."""
    raw = _expand_env(dict(raw))
    if "source" in raw:
        if "sources" in raw:
            raise ConfigError("use either 'source' or 'sources', not both")
        raw["sources"] = {"main": raw.pop("source")}
    cfg = _build(Config, raw, "")
    if base_dir is not None:
        for src in cfg.sources.values():
            if src.path and not os.path.isabs(src.path):
                src.path = str((Path(base_dir) / src.path).resolve())
        g = cfg.geometry
        for attr in ("mesh", "boundary_names"):
            if getattr(g, attr) and not os.path.isabs(getattr(g, attr)):
                setattr(g, attr, str((Path(base_dir) / getattr(g, attr)).resolve()))
        for st in g.step:
            if st.path and not os.path.isabs(st.path):
                st.path = str((Path(base_dir) / st.path).resolve())
        if not os.path.isabs(cfg.output.dir):
            cfg.output.dir = str((Path(base_dir) / cfg.output.dir).resolve())
    return cfg.validate()


def load_config(path: str | Path) -> Config:
    path = Path(path)
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    try:
        cfg = config_from_dict(raw, base_dir=path.parent)
    except ConfigError as exc:
        raise ConfigError(f"{path.name}: {exc}") from None
    if cfg.output.name is None:
        cfg.output.name = path.stem
    return cfg


def config_to_dict(cfg: Config) -> dict:
    return dataclasses.asdict(cfg)


def save_config(cfg: Config, path: str | Path) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(config_to_dict(cfg), f, indent=2)
        f.write("\n")
