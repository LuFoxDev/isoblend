"""Command line: isoblend inspect <file> | isoblend check <config.json>."""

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

    p = sub.add_parser("render", help="render with Blender (not implemented yet: roadmap phase 2)")
    p.add_argument("config")
    p.set_defaults(func=lambda a: (print("render is not implemented yet (roadmap phase 2)"), 2)[1])

    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
