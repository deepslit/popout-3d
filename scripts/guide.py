"""Draw the composition diagram to attach as a reference when generating a subject.

    python guide.py guide.png [--mirror]

A complete subject on a diagonal: one big part thrust toward the viewer at lower left, a compact body
and head in the upper middle, one small flourish reaching up to the right, empty corners all round.
"""
import argparse
import os

from PIL import Image, ImageDraw


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("output")
    ap.add_argument("--mirror", action="store_true", help="thrust at lower right instead")
    args = ap.parse_args()
    k = 2
    im = Image.new("RGB", (1024 * k, 1536 * k), (246, 246, 246))
    d = ImageDraw.Draw(im)

    def ell(box, fill):
        d.ellipse([v * k for v in box], fill=fill)

    def line(points, width, fill):
        d.line([(x * k, y * k) for x, y in points], fill=fill, width=width * k, joint="curve")
        for x, y in points:
            ell([x - width / 2, y - width / 2, x + width / 2, y + width / 2], fill)

    line([(760, 520), (880, 400), (930, 280), (880, 200), (820, 190)], 70, (150, 150, 160))  # small flourish, top right
    line([(660, 980), (700, 1100), (720, 1150)], 90, (140, 140, 150))  # far limb, receding
    ell([330, 520, 850, 1000], (110, 110, 122))  # body
    ell([250, 300, 790, 780], (90, 90, 102))  # head / focal point
    line([(470, 820), (350, 950), (260, 1060)], 190, (70, 70, 82))  # arm toward the viewer
    ell([50, 890, 440, 1290], (45, 45, 55))  # big foreground part
    if args.mirror:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
    im.resize((1024, 1536), Image.LANCZOS).save(args.output)
    print(args.output)


if __name__ == "__main__":
    main()
