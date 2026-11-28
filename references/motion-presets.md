# Motion presets

The 3 seconds: everything sits inside the window until ~0.45 s, bursts out by ~1.35 s with a little overshoot, then only small movements remain. The last frame is the approved still and the live-photo cover; every periodic motion is written so it returns to zero there.

**Pick one hero motion.** Add at most one or two quiet ones. Many things moving at once looks cheaper than one clear action.

Motions apply in order. `time` and `overshoot` can override the scene timeline per motion. Distances are canvas pixels; centres, anchors and regions are layer pixels.

## `rise` — start displaced, settle into place
`{"type": "rise", "offset": [0, 55]}`. Positive y starts lower. Use 40–70 for a whole subject.

## `lunge` — a part thrusts toward the viewer (paw, hand, food, tail)
```json
{"type": "lunge", "anchor": [220, 690], "from_scale": 0.70, "max_progress": 1.02,
 "region": [[{"type": "gaussian", "center": [465, 1114], "sigma": 223}, {"type": "ramp", "axis": "x", "from": 816, "to": 655}]]}
```
The weighted region grows from `from_scale` to full size about `anchor` (put it at the shoulder or the root, toward the body). A soft spot (`gaussian`) gives the edges of the part less weight than its centre, which suits a limb that stretches; for a large part that must scale as one piece, use ramps or a feathered polygon so the whole part has weight 1. Optional: `lift` `[dx, dy]` offset at the start, `from_angle` degrees for a swing, `idle` `{"scale": 0.012, "angle": 1.3, "period": 1.4, "from": [1.5, 2.0]}` for a gentle breath after landing.

A thing that must come from behind something else (a tail out of waves) needs its own layer behind, with a `ramp` region that keeps its root still.

## `approach` — travels from the distance (boat, vehicle, runner)
`{"type": "approach", "time": [0.2, 2.5], "from_scale": 0.40, "vanishing_point": [380, 372], "bob": {"amp": 4.5, "period": 1.1}}`
Give the layer a `contact_shadow` so it sits on the water or road, and `"reveal": [0.9, 1.5]`.

## `grow` — uniform gentle scale (scenery rising)
`{"type": "grow", "anchor": [627, 1178], "from_scale": 0.965, "overshoot": 1.1}`

## `slide_in` — enters from off-canvas, no overshoot
`{"type": "slide_in", "from": [460, -540], "time": [0.45, 1.4]}` with `"reveal": false`. The offset must carry the whole layer off the canvas, otherwise its cropped edges show.

## `sway` — travelling wave inside a region (hair, lanterns, water, hanging things)
```json
{"type": "sway", "region": [[{"type": "polygon", "points": [[710, 0], [1480, 0], [1480, 1225], [900, 900]], "feather": 100}]],
 "dx": {"amp": 10, "along": "y", "wavelength": 130, "speed": -7},
 "dy": {"amp": 6, "along": "x", "wavelength": 120, "speed": -6}}
```
`along` is the coordinate the wave travels over (add `"space": "source"` to use layer pixels), `speed` in rad/s, optional `phase`. Amplitudes: hair 6–10, water 1.5, waves 7–11, hanging lanterns 12 with `wavelength` ~170 along x and `speed` ~3.7.

Falling petals or leaves are the `petals` effect (`"shape": "petal" | "leaf" | "ginkgo"`), see [scene-schema.md](./scene-schema.md).

## Regions
`region` is a list of terms; factors inside a term multiply, terms combine by maximum.

| factor | weight |
|---|---|
| `ramp` `{"axis": "x"|"y", "from": a, "to": b}` | 0 at `from`, 1 at `to` (either direction) |
| `gaussian` `{"center": [u, v], "sigma": s}` | soft spot |
| `polygon` `{"points": [...], "feather": f}` | inside, fading in over `f` canvas px from the outline |
| `outside_polygon` | outside, fading in away from the outline (keep a head still while waves move) |

Trace polygons around **only** what should move. A rectangle over flowing hair will wobble the face, book and torso with it. After rendering, `motion_check.jpg` and `static_regions` show whether that happened.

## Common problems
- **Cropped edges appear while bursting**: the motion scales a layer inward past its own border; anchor the scale on that border or use `rise` instead.
- **Flat slice or soft, half-transparent edge with a faint shadow where the subject meets the frame**: expected for a few frames while the frame opens; if it lingers, shorten `timeline.open`.
- **Smeared or doubled shapes**: displacement changes too fast; use a wider ramp, a smaller `from_scale` change, or split the part into its own layer.
- **Stray fragments after splitting a layer**: widen the cut polygon into the empty area around the part.
