"""Draw a labelled coordinate grid over a layer, for picking motion polygons and anchors.

    python grid.py layer.png grid.jpg [--box x0 y0 x1 y1] [--step 100] [--zoom 1.2]

Numbers are pixel coordinates of the layer image itself, which is what scene.json expects.
"""
import argparse
import os

from PIL import Image, ImageDraw


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("input")
    ap.add_argument("output")
    ap.add_argument("--box", type=int, nargs=4)
    ap.add_argument("--step", type=int, default=100)
    ap.add_argument("--zoom", type=float, default=0, help="default fits the longer side to 1600 px")
    args = ap.parse_args()
    im = Image.open(args.input).convert("RGBA")
    x0, y0, x1, y1 = args.box or (0, 0, im.width, im.height)
    crop = im.crop((x0, y0, x1, y1))
    base = Image.new("RGBA", crop.size, (90, 190, 210, 255))
    base.alpha_composite(crop)
    k = args.zoom or 1600.0 / max(crop.size)
    base = base.convert("RGB").resize((int(crop.width * k), int(crop.height * k)), Image.LANCZOS)
    d = ImageDraw.Draw(base)
    for x in range((x0 // args.step + 1) * args.step, x1, args.step):
        px = (x - x0) * k
        d.line([(px, 0), (px, base.height)], fill=(255, 0, 160))
        d.rectangle([px + 2, 2, px + 30, 14], fill=(255, 255, 255))
        d.text((px + 4, 2), str(x), fill=(0, 0, 0))
    for y in range((y0 // args.step + 1) * args.step, y1, args.step):
        py = (y - y0) * k
        d.line([(0, py), (base.width, py)], fill=(255, 0, 160))
        d.rectangle([2, py + 2, 30, py + 14], fill=(255, 255, 255))
        d.text((4, py + 2), str(y), fill=(0, 0, 0))
    os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
    base.save(args.output, quality=93)
    print("%s (layer is %dx%d)" % (args.output, im.width, im.height))


if __name__ == "__main__":
    main()
