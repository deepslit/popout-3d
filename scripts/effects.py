"""Particle overlays. Positions are canvas pixels; every effect is deterministic for a given seed.

Each function returns a full-canvas RGBA image for time t. Effects that stay on the cover
(petals, rain, steam) are written relative to t - T so the last frame is stable.
"""
import math
import random

from PIL import Image, ImageDraw, ImageFilter


def seg(t, a, b):
    return min(max((t - a) / float(b - a), 0.0), 1.0)


def outline(shape, n):
    """Sprite outline on an n x n square."""
    if shape == "ginkgo":  # fan with a notch and a short stalk, pointing right
        base, spread, rim = (0.34, 0.50), math.radians(62), []
        for i in range(61):
            f = i / 60
            a = spread * (2 * f - 1)
            r = 0.48 - 0.11 * math.exp(-((f - 0.5) / 0.05) ** 2) + 0.007 * math.sin(f * 38)
            rim.append((base[0] + r * math.cos(a), base[1] + r * math.sin(a)))

        def side(p, q):  # slightly hollow edge from the stalk out to the rim
            mx, my = (p[0] + q[0]) / 2 + 0.07, (p[1] + q[1]) / 2
            return [tuple((1 - s) ** 2 * p[k] + 2 * s * (1 - s) * (mx, my)[k] + s ** 2 * q[k] for k in (0, 1))
                    for s in (j / 12 for j in range(1, 12))]

        return [(n * x, n * y) for x, y in [base] + side(base, rim[0]) + rim + side(rim[-1], base)]
    if shape == "leaf":  # pointed oval
        top = [(0.08 + 0.84 * i / 40, 0.5 - 0.26 * math.sin(math.pi * i / 40) ** 0.9) for i in range(41)]
        return [(n * x, n * y) for x, y in top + [(x, 1 - y) for x, y in reversed(top)]]
    side = []
    for i in range(61):
        u = i / 60
        half = 0.36 * math.sin(math.pi * u ** 0.85) ** 0.8 if u < 0.93 else \
            0.36 * math.sin(math.pi * 0.93 ** 0.85) ** 0.8 * (1 - (u - 0.93) * 4)
        side.append((u, half))
    pts = side + [(0.9, 0.0)] + [(u, -h) for u, h in reversed(side)]
    return [(n * (0.08 + 0.84 * u), n * (0.5 + 0.84 * v)) for u, v in pts]


def petal_sprite(size, angle, soft, colors=((251, 170, 190), (255, 236, 238)), shape="petal"):
    n = size * 8
    mask = Image.new("L", (n, n), 0)
    draw = ImageDraw.Draw(mask)
    draw.polygon(outline(shape, n), fill=240)
    if shape == "ginkgo":
        draw.line([(n * 0.10, n * 0.56), (n * 0.36, n * 0.50)], fill=240, width=max(2, n // 28))
    grad = Image.linear_gradient("L").rotate(90).resize((n, n))
    rgb = Image.composite(Image.new("RGB", (n, n), tuple(colors[0])), Image.new("RGB", (n, n), tuple(colors[1])), grad)
    rgb = rgb.resize((size * 2, size * 2), Image.LANCZOS)
    mask = mask.resize((size * 2, size * 2), Image.LANCZOS)
    if soft:
        mask = mask.filter(ImageFilter.GaussianBlur(soft))
    im = rgb.convert("RGBA")
    im.putalpha(mask)
    return im.rotate(angle, Image.BICUBIC)


def petals(fx, t, scene):
    """items: [x, y, size, blur] positions on the cover; they drift in from the upper right."""
    W, H, T = scene.W, scene.H, scene.T
    rng_a = random.Random(fx.get("seed", 5))
    rng = random.Random(41)
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shape = fx.get("shape", "petal")
    default = {"ginkgo": ((222, 160, 30), (250, 212, 80)), "leaf": ((190, 96, 30), (236, 160, 60))}
    colors = fx.get("colors", default.get(shape, ((251, 170, 190), (255, 236, 238))))
    for x, y, size, soft in fx["items"]:
        ang = rng_a.uniform(0, 360)
        vx, vy, spin, ph = rng.uniform(-75, -25), rng.uniform(55, 120), rng.uniform(-120, 120), rng.uniform(0, 6.28)
        d = t - T
        px = x + vx * d + 14 * (math.sin(4 * d + ph) - math.sin(ph))
        py = y + vy * d
        if -2 * size < px < W + 2 * size and -2 * size < py < H + 2 * size:
            im = petal_sprite(size, ang + spin * d, soft, colors, shape)
            ox, oy = int(px - im.width / 2), int(py - im.height / 2)
            if -im.width < ox < W and -im.height < oy < H:  # slide in from off-canvas, never pop or stick at an edge
                ov.alpha_composite(im, (max(0, ox), max(0, oy)), (max(0, -ox), max(0, -oy)))
    return ov


def rain(fx, t, scene):
    """Streaks inside the window; "outside" adds a few greyer ones on the white paper."""
    W, H, T = scene.W, scene.H, scene.T
    x0, y0, x1, y1 = scene.window
    rng = random.Random(fx.get("seed", 9))
    k = 2
    r = Image.new("RGBA", (W * k, H * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(r)
    count = fx.get("count", 260)
    for i in range(count + fx.get("outside", 0)):
        inside = i < count
        x = rng.uniform(x0, x1) if inside else rng.uniform(30, W - 30)
        if inside:
            lo, hi = y0, y1 - 50
        else:
            lo, hi = rng.choice([(30, y0 - 60), (y1 + 10, H - 60)])
        y = rng.uniform(lo, hi)
        n = rng.uniform(16, 44)
        col = (205, 222, 245, rng.randint(55, 125)) if inside else (110, 135, 170, rng.randint(45, 90))
        wd = 2 if rng.random() < 0.8 else 3
        span = hi - lo
        yy = lo + (y - lo + (620 + n * 12) * (t - T)) % span
        xx = x - 0.16 * (yy - y)
        d.line([(xx * k, yy * k), ((xx - n * 0.16) * k, (yy + n) * k)], fill=col, width=wd)
    return r.resize((W, H), Image.LANCZOS)


def splash(fx, t, scene):
    """Droplets thrown out of "box" around "center_x" during "time"; gone before the end."""
    W, H = scene.W, scene.H
    rng = random.Random(fx.get("seed", 8))
    k, size = 3, fx.get("scale", 1.0)
    bx0, by0, bx1, by1 = fx["box"]
    cx = fx.get("center_x", (bx0 + bx1) / 2)
    t_a, t_b = fx.get("time", [0.62, 1.15])
    fill, line = tuple(fx.get("fill", (244, 234, 208))), tuple(fx.get("outline", (24, 44, 96)))
    ov = Image.new("RGBA", (W * k, H * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for _ in range(fx.get("count", 70)):
        t0 = rng.uniform(t_a, t_b)
        ox, oy = rng.uniform(bx0, bx1), rng.uniform(by0, by1)
        vx, vy = (ox - cx) * rng.uniform(0.7, 1.8), rng.uniform(-760, -260) * size
        r = rng.uniform(3, 10) * size
        a = t - t0
        life = rng.uniform(0.8, 1.5)
        if a < 0 or a > life:
            continue
        x, y = ox + vx * a, oy + vy * a + 520 * size * a * a
        al = int(255 * min(1, (life - a) / 0.3))
        d.ellipse([(x - r) * k, (y - r) * k, (x + r) * k, (y + r) * k], fill=fill + (al,), outline=line + (al,),
                  width=max(3, int(r * 0.9)))
    return ov.resize((W, H), Image.LANCZOS)


def drips(fx, t, scene):
    """Liquid drops falling from "box"; fade out before the end."""
    W, H, T = scene.W, scene.H, scene.T
    rng = random.Random(fx.get("seed", 4))
    k, size = 3, fx.get("scale", 1.0)
    bx0, by0, bx1, by1 = fx["box"]
    t_a, t_b = fx.get("time", [1.15, 2.45])
    color = tuple(fx.get("color", (238, 182, 72)))
    shine = tuple(fx.get("highlight", (255, 240, 190)))
    ov = Image.new("RGBA", (W * k, H * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for _ in range(fx.get("count", 16)):
        t0 = rng.uniform(t_a, t_b)
        ox, oy = rng.uniform(bx0, bx1), rng.uniform(by0, by1)
        r = rng.uniform(4, 9) * size
        a = t - t0
        if a < 0:
            continue
        y = oy + (60 * a + 560 * a * a) * size
        al = int(235 * min(1, a / 0.08) * (1 - seg(t, T - 0.35, T - 0.05)))
        if y > H + 20 or al <= 0:
            continue
        d.ellipse([(ox - r) * k, (y - r * 1.25) * k, (ox + r) * k, (y + r * 1.25) * k], fill=color + (al,))
        d.ellipse([(ox - r * 0.45) * k, (y - r * 0.7) * k, ox * k, (y - r * 0.1) * k], fill=shine + (al,))
    return ov.resize((W, H), Image.LANCZOS)


def steam(fx, t, scene):
    """Soft wisps rising from the line y = "y" between "x"[0] and "x"[1]."""
    W, H = scene.W, scene.H
    rng = random.Random(fx.get("seed", 12))
    s, size = 4, fx.get("scale", 1.0)
    x0, x1 = fx["x"]
    base_y = fx["y"]
    a = Image.new("L", (W // s, H // s), 0)
    d = ImageDraw.Draw(a)
    for _ in range(fx.get("count", 7)):
        bx, ph, sp = rng.uniform(x0, x1), rng.uniform(0, 6.28), rng.uniform(0.28, 0.45)
        age = (t * sp + rng.random()) % 1.0
        pts = []
        for j in range(14):
            local = 330 - 270 * age - j * 14
            yy = base_y + (local - 330) * size
            xx = bx + (18 + j * 3) * size * math.sin(local / 55 + ph + t * 2.2)
            pts.append((xx / s, yy / s))
        d.line(pts, fill=int(105 * math.sin(math.pi * age)), width=max(1, int((16 + 20 * age) * size / s)), joint="curve")
    a = a.filter(ImageFilter.GaussianBlur(4.5 * size)).resize((W, H), Image.BILINEAR)
    ov = Image.new("RGBA", (W, H), tuple(fx.get("color", (255, 244, 228))) + (0,))
    ov.putalpha(a)
    return ov


def snow(fx, t, scene):
    W, H, T = scene.W, scene.H, scene.T
    x0, y0, x1, y1 = scene.window
    rng = random.Random(fx.get("seed", 11))
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    n = fx.get("count", 170)
    for i in range(n):
        near = i < n // 12
        r = rng.uniform(7, 12) if near else rng.uniform(1.6, 4.2)
        x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
        y = y0 + (y - y0 + (60 + r * 14) * (t - T)) % (y1 - y0)
        x += 12 * (math.sin(2 * (t - T) + i) - math.sin(i))
        alpha = Image.new("L", (48, 48), 0)
        ImageDraw.Draw(alpha).ellipse([24 - r, 24 - r, 24 + r, 24 + r], fill=190 if near else 220)
        dot = Image.new("RGBA", (48, 48), (255, 255, 255, 0))
        dot.putalpha(alpha.filter(ImageFilter.GaussianBlur(3.4 if near else 0.8)))
        ov.alpha_composite(dot, (max(0, int(x) - 24), max(0, int(y) - 24)))
    return ov


EFFECTS = {"petals": petals, "rain": rain, "splash": splash, "drips": drips, "steam": steam, "snow": snow}


def render(fx, t, scene):
    kind = fx["type"]
    if kind not in EFFECTS:
        raise ValueError("unknown effect: %s (available: %s)" % (kind, ", ".join(sorted(EFFECTS))))
    return EFFECTS[kind](fx, t, scene)
