# Conventions

These definitions are fixed for isoblend. Absolute isosurface levels are only
meaningful because of them, so any change here is a breaking change.

## Time dependence

Every field is handled as a complex spatial amplitude **Q(x)** sampled on a
grid, and the rendered field at time *t* is

```
q(x, t) = Re[ Q(x) · e^{−iωt} ]
```

with ω the real part of the mode's angular frequency (growth rates are not
animated). Real-valued data (e.g. a mean flow) is simply Q real and ω = 0.

The quantity rendered by a layer (`part`) is

| part | value | animated |
|---|---|---|
| `real` | Re[Q e^{−iωt}] | yes |
| `imag` | Im[Q e^{−iωt}] (= `real` a quarter period earlier) | yes |
| `abs` | \|Q\| (envelope) | no |
| `phase` | arg(Q e^{−iωt}) ∈ (−π, π] — has a branch cut at ±π | yes |
| `cos_phase` | cos(arg(Q e^{−iωt})) — phase without the branch cut | yes |

## Expansion of 2D data

The spatial factor of the expansion is applied once to Q; it never depends on t.

* **`cartesian3d`** — Q is the 3D mode itself.
* **`cartesian2d`, travelling** — `Q(x, y, z) = q̂(x, y) · e^{iβz}`
* **`cartesian2d`, standing** — the average of the ±β waves, where the
  spanwise velocity component (`spanwise_components`, default `uz`, `w`)
  changes sign in the reflected wave:
    * ordinary components: `Q = q̂ · cos(βz)`
    * spanwise components: `Q = i · q̂ · sin(βz)`
* **`cylindrical`** — the mode lives on the meridional half-plane (x, r ≥ 0)
  and `Q(x, r, θ) = q̂(x, r) · e^{imθ}`. Vector components stay cylindrical
  (u_x, u_r, u_θ).

With these definitions the peak of |q(x, t)| over a period equals max|q̂| for
every expansion, so relative and absolute levels agree across all coordinate
systems. (blender-tsb-viz used 2·Re for travelling waves, an extra factor 2,
and 4 terms for standing waves; relative levels are unaffected by that.)

## Phase reference

By default all fields are rotated by one common phase φ so that the reference
field (the first isosurface layer) is **real and positive** at its maximum
|Q| at t = 0:

```
Q ← Q · e^{−iφ},   φ = arg Q(x_peak),   x_peak = argmax |Q_ref|
```

One φ for all sources keeps the physical relative phase between, for example,
a resolvent response and its forcing. `animation.phase_offset_deg` adds a
further rotation. (blender-tsb-viz used φ + π, which made the peak *negative*
at t = 0.)

## Normalisation (relative levels)

A relative level L draws the surface at `L · N`, with

* `max`: N = max |Q| over the sampled volume — exactly the peak of
  |Re[Q e^{−iωt}]| over one period, no period scan needed (for a static field,
  ω = 0, N = max|Re Q| resp. max|Im Q|);
* `median`: N = median |Q| over the voxels inside the data — robust against
  isolated outliers (e.g. near-axis amplification of a vorticity curl).

## Axes

The core works in the **physical** coordinates of the data, (x, y, z).
For `cylindrical` data, y = r cos θ and z = r sin θ (θ = 0 points along +y),
x is the axis of revolution. Mapping physical axes onto Blender axes (which
axis is "up") is a scene setting, applied only when meshes are handed to
Blender.
