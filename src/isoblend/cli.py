"""Command line: isoblend gui | inspect <file> | check <config.json> | render <config.json> | blender."""

from __future__ import annotations

import argparse
import sys
import time


def _inspect(args) -> int:
    from isoblend.io import read_source

    mesh = read_source(args.path, fmt=args.format)
    print(f"{args.path}")
    print(f"  format   : {mesh.metadata.get('format')}   {mesh.dim}D, {mesh.n_points} points")
    for name, (lo, hi) in zip("xyz", mesh.bounds(), strict=False):
        print(f"  {name}        : [{lo:.6g}, {hi:.6g}]")
    if mesh.cells:
        print("  cells    : " + ", ".join(f"{k} {len(v)}" for k, v in mesh.cells.items()))
    for key in ("analysis", "kind", "omega", "gain_number", "gain", "flat_z"):
        if mesh.metadata.get(key) is not None:
            print(f"  {key:<9}: {mesh.metadata[key]}")
    print("  fields   :")
    for name, arr in mesh.fields.items():
        kind = "complex" if mesh.is_complex(name) else "real"
        shape = "" if arr.ndim == 1 else f" ({arr.shape[1]} components)"
        print(f"    {name:<24} {kind}{shape}")
    for w in mesh.metadata.get("warnings", []):
        print(f"  warning  : {w}")
    return 0


def _check(args) -> int:
    from isoblend.config import load_config
    from isoblend.pipeline import Pipeline

    pipe = Pipeline(load_config(args.config))
    t0 = time.perf_counter()
    pipe.load()
    print(pipe.summary())
    times = pipe.times()
    t = times[min(args.frame, len(times) - 1)]
    t1 = time.perf_counter()
    items = pipe.frame(t)
    print(f"frame at t = {t:.6g}  (load {t1 - t0:.1f}s, contour {time.perf_counter() - t1:.1f}s)")
    for it in items:
        s = it.surface
        what = f"{s.n_faces} faces, {len(s.vertices)} vertices" if s is not None else "no surface"
        print(f"  {it.label:<40} level {it.level_abs:+.4g}: {what}")
    return 0


def _render(args) -> int:
    from isoblend.config import load_config
    from isoblend.render import RenderError, render

    if (args.config is None) == (args.resume is None):
        print("render: give a config file or --resume RUN_FOLDER")
        return 2
    try:
        cfg = None if args.resume else load_config(args.config)
        if cfg is not None and args.output:
            cfg.output.dir = args.output
        out = render(cfg, resume=args.resume, blender=args.blender, quick=args.quick, verbose=args.verbose)
    except (RenderError, FileNotFoundError) as exc:
        print(f"[isoblend] error: {exc}")
        return 1
    print(f"[isoblend] done: {out}")
    return 0


def _blender(args) -> int:
    from isoblend.blender_launch import blender_version, candidates, find_blender

    try:
        exe = find_blender(args.blender)
    except FileNotFoundError as exc:
        print(exc)
        return 1
    print(f"using    : {exe}  (Blender {blender_version(exe)})")
    others = [c for c in candidates() if c != exe]
    if others:
        print("also found: " + "\n            ".join(others))
    return 0


def _gui(args) -> int:
    try:
        from isoblend.gui.app import main as gui_main
    except ImportError as exc:
        print(f"The GUI needs PySide6 and PyVista: pip install isoblend[gui]  ({exc})")
        return 1
    return gui_main([args.path] if args.path else [])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="isoblend", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("inspect", help="show the fields, bounds and metadata of a data file")
    p.add_argument("path")
    p.add_argument("--format", default="auto")
    p.set_defaults(func=_inspect)

    p = sub.add_parser("check", help="load a config and extract the isosurfaces of one frame (no Blender)")
    p.add_argument("config")
    p.add_argument("--frame", type=int, default=0)
    p.set_defaults(func=_check)

    p = sub.add_parser("render", help="render images / a video with Blender")
    p.add_argument("config", nargs="?")
    p.add_argument("--resume", metavar="RUN_FOLDER", help="render the frames missing in an earlier run")
    p.add_argument("--quick", action="store_true", help="16 samples, half resolution, at most 12 frames")
    p.add_argument("--output", metavar="DIR", help="override output.dir")
    p.add_argument("--blender", metavar="EXE", help="Blender executable (default: auto-detect)")
    p.add_argument("-v", "--verbose", action="store_true", help="show all Blender output")
    p.set_defaults(func=_render)

    p = sub.add_parser("gui", help="open the graphical interface")
    p.add_argument("path", nargs="?", help="a data file or config to open")
    p.set_defaults(func=_gui)

    p = sub.add_parser("blender", help="show which Blender isoblend would use")
    p.add_argument("--blender", metavar="EXE")
    p.set_defaults(func=_blender)

    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
