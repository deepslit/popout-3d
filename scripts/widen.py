"""Widen a subject that was cut off at its left / right edges, keeping the original pixels.

1) Make a square canvas with the original centred and empty sides:
       python widen.py prepare subject_raw.png padded.png
   Ask the image tool to paint only the empty sides (same backdrop), then cut the result out with matte.py.
2) Align that result to the original cut-out and take only the new sides:
       python widen.py merge original_cut.png extended_cut.png wide.png

merge prints the match score (above ~0.9 is good). Output is wider than the original by --pad on
each side, so shift the layer's "left" by -pad*scale in scene.json.
"""
import argparse
import json
import os
import sys

import cv2
import numpy as np
from PIL import Image

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def prepare(args):
    im = Image.open(args.input)
    rgba = im.convert("RGBA")
    side = max(im.width, im.height)
    transparent = (np.asarray(rgba)[..., 3] < 8).mean() > 0.05
    fill = (0, 0, 0, 0) if transparent else rgba.getpixel((5, 5))
    canvas = Image.new("RGBA", (side, side), fill)
    canvas.paste(rgba, ((side - im.width) // 2, (side - im.height) // 2))
    (canvas if transparent else canvas.convert("RGB")).save(args.output)
    print("%s %dx%d, original placed at x=%d, backdrop=%s" % (args.output, side, side, (side - im.width) // 2,
                                                               "transparent" if transparent else fill[:3]))


def grey(im, k):
    base = Image.new("RGBA", im.size, (128, 128, 128, 255))
    base.alpha_composite(im)
    return np.asarray(base.convert("L").resize((max(1, round(im.width / k)), max(1, round(im.height / k))), Image.LANCZOS), np.float32)


def merge(args):
    orig = Image.open(args.original).convert("RGBA")
    ext = Image.open(args.extended).convert("RGBA")
    w, h = orig.size
    pad, feather = args.pad, args.feather
    cfg = {"box": [int(.15 * w), int(.05 * h), int(.86 * w), int(.73 * h)],
           "left": [0, int(.45 * h), int(.3 * w), int(.85 * h)],
           "right": [int(.7 * w), int(.13 * h), w, int(.65 * h)]}
    if args.boxes:
        cfg.update(json.loads(args.boxes))

    def match(s, k, box):
        """Where does this patch of the original sit in the extended image scaled by s?"""
        big = ext.resize((round(ext.width * s), round(ext.height * s)), Image.LANCZOS)
        img, tpl = grey(big, k), grey(orig.crop(tuple(box)), k)
        if tpl.shape[0] > img.shape[0] or tpl.shape[1] > img.shape[1]:
            return -1.0, 0, 0
        res = cv2.matchTemplate(img, tpl, cv2.TM_CCOEFF_NORMED)
        _, score, _, loc = cv2.minMaxLoc(res)
        return float(score), int(round(box[0] - loc[0] * k)), int(round(box[1] - loc[1] * k))

    expected = max(w, h) / float(max(ext.size))  # padded canvas side / generated side
    scales = np.arange(max(expected * 0.85, 0.5), expected * 1.15, 0.01)
    best = max((match(s, 6, cfg["box"]) + (s,) for s in scales), key=lambda v: v[0])
    s0 = best[3]
    best = max((match(s, 2, cfg["box"]) + (s,) for s in np.arange(s0 - 0.012, s0 + 0.0121, 0.002)), key=lambda v: v[0])
    score, dx, dy, s = best
    shifts = {}
    for name in ("left", "right"):
        sc, sx, sy = match(s, 1, cfg[name])
        shifts[name] = (sx, sy) if abs(sx - dx) < 40 and abs(sy - dy) < 40 else (dx, dy)
    print("match score %.3f scale %.3f offset (%d, %d) left %s right %s" % (score, s, dx, dy, shifts["left"], shifts["right"]))
    if score < 0.8:
        print("WARNING: weak match; the generator probably recomposed the picture. Ask it to keep the centre unchanged.")

    width = w + 2 * pad
    big = ext.resize((round(ext.width * s), round(ext.height * s)), Image.LANCZOS).convert("RGBa")

    def placed(ox, oy):
        c = Image.new("RGBa", (width, h), (0, 0, 0, 0))
        c.paste(big, (int(pad + ox), int(oy)))
        return np.asarray(c, np.float32).copy()

    side = np.where((np.arange(width) < width // 2)[None, :, None], placed(*shifts["left"]), placed(*shifts["right"]))
    core = np.zeros((h, width, 4), np.float32)
    core[:, pad:pad + w] = np.asarray(orig.convert("RGBa"), np.float32)
    x = np.arange(width, dtype=np.float32) - pad
    d = np.minimum(x, w - 1 - x)  # distance inside the original's cut edges (negative outside)
    for half in (slice(0, width // 2), slice(width // 2, width)):  # match colours to the original first
        c, e = core[:, half], side[:, half]
        near = ((d[half] >= 4) & (d[half] < 110))[None, :]
        both = near & (c[..., 3] > 235) & (e[..., 3] > 235)
        if both.sum() > 200:
            gain = c[both][:, :3].mean(0) / np.maximum(e[both][:, :3].mean(0), 1)
            side[:, half, :3] = np.minimum(e[..., :3] * gain, e[..., 3:])
    wgt = np.clip((d - args.inner) / feather, 0, 1)
    wgt = (wgt * wgt * (3 - 2 * wgt))[None, :, None]
    out = core * wgt + side * (1 - wgt)
    Image.fromarray((out + 0.5).astype(np.uint8), "RGBa").convert("RGBA").save(args.output)
    print("%s %dx%d (pad %d each side). Check both seams on a coloured backdrop; if the generator redrew the edges, retry with --inner 90"
          % (args.output, width, h, pad))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("input")
    p.add_argument("output")
    m = sub.add_parser("merge")
    m.add_argument("original")
    m.add_argument("extended")
    m.add_argument("output")
    m.add_argument("--pad", type=int, default=210)
    m.add_argument("--inner", type=int, default=3, help="move the cross-fade this many pixels inward")
    m.add_argument("--feather", type=int, default=80)
    m.add_argument("--boxes", help='JSON overrides: {"box": [x0,y0,x1,y1], "left": [...], "right": [...]}')
    args = ap.parse_args()
    os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
    {"prepare": prepare, "merge": merge}[args.cmd](args)


if __name__ == "__main__":
    main()
