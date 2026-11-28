# Layout rules

Defaults that read well on a phone feed. The `still` stage measures them and warns.

## Canvas and window

- Canvas `1080x1440`, pure white.
- Window across the **full width**, vertically about `y = 270..1160`: white bands of roughly 19% each. Use side margins only if a layer is cut off at its sides and cannot be widened; then put the window edges exactly on the cut.
- The window must stay readable. Viewers need to see where the frame is before they can see something leave it: keep at least about 40% of the width of each edge visible, and keep most of both white bands clean.

## What pops out

- **One hero** breaks the bottom edge toward the viewer, large (paw, hand, boat bow, food).
- At most **one small second element** breaks the top edge (ears, hair loop, tail tip, roof, bowl rim).
- If another part also crosses the bottom (a second paw, a foot): keep it when it reads naturally; otherwise move or scale the layer, or regenerate with a tighter pose. A `breakout` polygon cannot hide part of a limb without a flat cut.
- Remove decoration that crowds the white bands (foreground branches, many petals, rain on the paper).
- The hero should be big. Shrinking a whole subject to create margins kills the effect; instead move the window, narrow the breakout area, or widen the artwork.

## Layer placement

- `scale`, `left`, `top` place a layer on the canvas. Subject width close to the canvas width usually works; the subject covers roughly 35–55% of the canvas.
- `"breakout": {"top": true, "polygons": [...]}` limits where a layer may leave the window: `top` lets everything above the window top stick out; each polygon (layer pixels) lets one extra part out, for example a hand traced below the bottom edge. Trace along real outlines: a straight polygon edge across a sleeve looks like a cut.
- Use `"breakout": "all"` (default) only when the layer is complete and nothing but the intended parts leaves the window.
- Shadows fall **only** from the parts outside the window, so the frame edge stays crisp.

## Numbers printed by `--stage still`

| metric | meaning | warns when |
|---|---|---|
| `top_band`, `bottom_band` | white band height / canvas height (aim about 0.19) | under 0.15 |
| `clean_white_top`, `clean_white_bottom` | share of that band still pure white | under 0.55 |
| `top_edge_crossed`, `bottom_edge_crossed` | share of that window edge's width covered by the subject | over 0.62 |
| `subject_share` | subject area / canvas (typical 0.35–0.55) | no warning |
| `breakout_share` | share of the subject that is outside the window | no warning; `NOTHING_POPS_OUT` when the outside area is under 0.4% of the canvas |

"No warnings" is the minimum, not approval: look at the still.

## Pale backgrounds

If the background is nearly white near an edge, the frame disappears. Set `"floor_shade": [205, 186, 202, 0.55]` (multiply colour and strength for the lower part) or raise `"saturation"`.

## Layers

Order in `layers` is back to front. Scenery that belongs to the place (buildings that poke out of the top) can be its own layer with `"role": "scene"`, so the checks do not count it as the subject. An object that must pass behind something else (a tail behind waves) needs its own layer behind it.
