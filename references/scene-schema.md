# `scene.json`

Paths are relative to the file's folder. Canvas coordinates are output pixels; **layer coordinates are pixels of that layer image** (after `flip`), so changing `scale` or `left` never breaks a motion.

```json
{
  "window": [0, 270, 1080, 1160],
  "background": {"src": "layers/background.jpg", "anchor": [0.5, 0.6], "zoom": 1.0, "blur": 1.0, "push": 0.08},
  "layers": [
    {
      "src": "layers/subject.webp", "scale": 0.9, "left": 60, "top": 90,
      "breakout": {"top": true, "polygons": [[[0, 900], [420, 900], [300, 1360], [0, 1340]]]},
      "shadow": {"dx": -20, "dy": 28, "blur": 20, "alpha": 0.24, "color": [60, 44, 48]},
      "motions": [{"type": "rise", "offset": [0, 55]}]
    }
  ],
  "effects": [{"type": "petals", "items": [[120, 180, 24, 1.6]]}],
  "static_regions": [{"name": "face", "layer": 0, "box": [460, 280, 690, 470]}]
}
```

## Examples to copy from

| example | what it shows |
|---|---|
| `cat` | simplest: one layer, the whole subject lunges at the camera, petals |
| `claude` | `breakout` polygons (hand and hair), lunge plus regional hair sway |
| `noodle` | food lunge and sway, steam and drips |
| `whale` | two layers, one object passing behind another, splash |
| `town` | three layers: scenery, a boat that approaches, a lantern sliding in, rain |

## Top level

| key | default | meaning |
|---|---|---|
| `title` | none | free note, not used |
| `canvas` | `[1080, 1440]` | output size |
| `window` | `[0, 270, 1080, 1160]` | photo window `x0, y0, x1, y1` |
| `duration`, `fps` | `3.0`, `30` | keep 3 s for live photos |
| `timeline` | `{"burst": [0.45, 1.35], "open": [0.45, 1.05], "overshoot": 1.5}` | when the subject comes out, when the frame lets it |
| `contact` | `[]` | static soft shadows where something rests: `{"at": [x, y], "radius": [rx, ry], "alpha": 0.7}` (canvas) |
| `settled_after` | `1.8` | `verify` measures motion after this time |
| `static_regions` | `[]` | boxes in layer pixels that must not move; `verify` fails a box when over 3% of its pixels vary by more than 25 of 255 after `settled_after` |

## `background`

`src`, `anchor` (which part to keep when cover-fitting, 0..1; it only has an effect along an axis where the scaled picture is larger than the window, so raise `zoom` to get room to move), `zoom`, `blur`, `push` (how much it recedes during the burst), `saturation`, `floor_shade` `[r, g, b, strength]`.

## `layers[]`

| key | meaning |
|---|---|
| `src` | RGBA image (PNG or WebP) |
| `scale`, `left`, `top` | placement on the canvas |
| `flip`, `blur` | mirror; soften a foreground element |
| `breakout` | `"all"` (default) or `{"top": bool, "polygons": [...]}` |
| `reveal` | `false` to never clip to the window at the start, or `[from, to]` seconds |
| `shadow` | drop shadow of the popped-out part; omit for none |
| `contact_shadow` | with an `approach` motion: `{"at": [u, v], "radius": [ru, rv], "alpha": 0.55}` darkens the water or ground under it |
| `role` | `"scene"` for scenery |
| `allow_cut` | silence the cut-edge warning for a deliberately cropped layer |
| `motions` | list, see [motion-presets.md](./motion-presets.md) |

## `effects[]` (canvas coordinates)

| type | parameters |
|---|---|
| `petals` | falling bits: `items` `[x, y, size, blur]` on the cover (`size` 20–45 reads well, a bit is about 1.7 × size pixels long; `blur` 0–2); `shape` `petal` / `leaf` / `ginkgo`; `colors` optional `[[r, g, b], [r, g, b]]` gradient; `seed` changes the angles |
| `rain` | `count`, `outside` (streaks on the paper), `seed` |
| `drips` | `box` where drops start, `time`, `count`, `color`, `scale` |
| `steam` | `x`: `[x0, x1]`, `y`, `scale`, `"clip": "window"` |
| `splash` | `box`, `center_x`, `time`, `count`, `fill`, `outline`, `scale` |
| `snow` | `count`, `seed` |
