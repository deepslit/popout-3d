"""Turn a flat-colour (green / blue / magenta) picture into a transparent cut-out.

    python matte.py in.png out.png [--key auto|green|blue|magenta] [--no-key-colour] [--warm]

An input that already has real transparency is passed through untouched. Use --no-key-colour when the
subject contains no trace of the key hue (removes green blotches seen through hair), and --warm for
yellow / orange subjects shot on blue.
"""
import argparse
import os
import sys

import cv2
import numpy as np
from PIL import Image

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

CROSS = cv2.getStructuringElement(cv2.MORPH_CROSS, (3, 3))


def keyness(c):
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    return {"green": g - np.maximum(r, b), "blue": b - np.maximum(r, g), "magenta": np.minimum(r, b) - g}


def matte(rgb, key_name="auto", no_key_colour=False, warm=False):
    h = rgb.shape[0]
    # judge the backdrop from the top edge and upper sides: subjects often run off the bottom
    edge = np.concatenate([rgb[:8].reshape(-1, 3), rgb[:h // 2, :8].reshape(-1, 3), rgb[:h // 2, -8:].reshape(-1, 3)])
    key = np.median(edge, axis=0)
    scores = {k: float(v[0, 0]) for k, v in keyness(key[None, None]).items()}
    name = max(scores, key=scores.get) if key_name == "auto" else key_name
    screen = scores[name]
    if screen < 0.35:
        raise ValueError("the backdrop is not a flat %s screen (strength %.2f); regenerate on a chroma colour or give a transparent PNG"
                         % ("chroma" if key_name == "auto" else name, screen))
    amount = keyness(rgb)[name]
    lo, hi = 0.06, screen * 0.82
    if warm:
        hi = 0.45
    alpha = np.clip((hi - amount) / (hi - lo), 0, 1).astype(np.float32)

    # drop stray specks but keep droplets and loose strands that have some area
    count, labels, stats, _ = cv2.connectedComponentsWithStats((alpha > 0.5).astype(np.uint8), connectivity=4)
    if count > 2:
        small = np.isin(labels, np.nonzero(stats[:, cv2.CC_STAT_AREA] < 24)[0])
        small &= labels > 0
        alpha[small] = 0

    eroded = cv2.erode(alpha, np.ones((3, 3), np.uint8))
    alpha = np.minimum(alpha, eroded * 0.5 + alpha * 0.5)
    alpha = np.clip((alpha - 0.06) / 0.94, 0, 1)

    # remove the screen colour from semi-transparent pixels (C = aF + (1-a)K)
    a3 = np.maximum(alpha, 0.35)[..., None]
    fg = np.clip((rgb - (1 - a3) * key) / a3, 0, 1)
    r, g, b = fg[..., 0].copy(), fg[..., 1].copy(), fg[..., 2].copy()
    inner = cv2.erode((alpha > 0.9).astype(np.uint8), CROSS, iterations=9)
    band = np.clip(cv2.GaussianBlur((1 - inner).astype(np.float32), (0, 0), 2), 0, 1)
    if name == "green":
        g_edge = np.minimum(g, r * 0.45 + b * 0.55)
        g = np.minimum(g, np.maximum(r, b)) * (1 - band) + g_edge * band
        floor = np.minimum(r, b) + 0.25 * np.abs(r - b)  # avoid purple rims from over-correcting
        g = g + band * np.maximum(0, floor - g)
    elif name == "blue":
        b_edge = np.minimum(b, r * 0.3 + g * 0.7)
        b = np.minimum(b, np.maximum(r, g)) * (1 - band) + b_edge * band
    else:
        spill = np.maximum(0, np.minimum(r, b) - g) * band
        r, b = r - spill, b - spill
        g = g * (1 - band) + np.minimum(g, (r + b) / 2 + 0.02) * band
    if warm:
        b = np.minimum(b, g * 0.92)
        g = g * (1 - band) + np.minimum(g, r * 0.9) * band
    if no_key_colour and name == "green":
        g = np.minimum(g, r * 0.75 + b * 0.25)
        sr, sg, sb = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        w = np.clip((sg / np.maximum(sr, 0.01) - 0.80) / 0.14, 0, 1) * (sg > sb * 1.15 + 0.03)
        w = cv2.GaussianBlur(cv2.dilate(w.astype(np.float32), np.ones((5, 5), np.uint8)), (0, 0), 1.5)
        g = g * (1 - w) + np.minimum(g, r * 0.68) * w
        b = b * (1 - w) + np.minimum(b, r * 0.52) * w
        r = np.clip(r * (1 + 0.12 * w), 0, 1)
    return np.dstack([r, g, b, alpha]), name, screen


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("input")
    ap.add_argument("output")
    ap.add_argument("--key", default="auto", choices=["auto", "green", "blue", "magenta"])
    ap.add_argument("--no-key-colour", action="store_true")
    ap.add_argument("--warm", action="store_true")
    args = ap.parse_args()
    src = Image.open(args.input)
    os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
    if src.mode in ("RGBA", "LA") or "transparency" in src.info:
        a = np.asarray(src.convert("RGBA"))[..., 3]
        if (a < 8).mean() > 0.05:
            src.convert("RGBA").save(args.output)
            print("already transparent (%.0f%% of pixels); copied unchanged" % ((a < 8).mean() * 100))
            return
    rgb = np.asarray(src.convert("RGB"), np.float32) / 255.0
    try:
        out, name, screen = matte(rgb, args.key, args.no_key_colour, args.warm)
    except ValueError as e:
        sys.exit("matte failed: %s" % e)
    im = Image.fromarray((out * 255 + 0.5).astype(np.uint8), "RGBA")
    im.save(args.output)
    print("key=%s strength=%.2f size=%s bbox=%s" % (name, screen, im.size, im.getchannel("A").getbbox()))


if __name__ == "__main__":
    main()
