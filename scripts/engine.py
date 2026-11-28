"""Scene engine: renders one frame of a popout scene described by scene.json.

The canvas is pure white. A photo window in the middle is the "screen plane": the background only
lives inside it, while layers may cross its edges. Motion regions and anchors are written in the
pixel coordinates of each layer image, so changing the layout never breaks the animation.
The still preview is simply the frame at the end of the timeline, so cover == last frame.
"""
import json
import math
import os

import cv2
import numpy as np
from PIL import Image, ImageChops, ImageEnhance, ImageFilter

import effects

PAD = 420  # margin around the canvas so layers can move in from outside
TAU = 2 * math.pi


def seg(t, a, b):
    return min(max((t - a) / float(b - a), 0.0), 1.0)


def ease(x):
    return x * x * (3 - 2 * x)


def back(x, k=1.5):
    """Overshoot a little and settle; exactly 1 at x == 1."""
    y = x - 1
    return 1 + (k + 1) * y ** 3 + k * y ** 2


def smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


class Layer:
    def __init__(self, spec, scene):
        self.spec, self.scene = spec, scene
        W, H = scene.W, scene.H
        path = scene.path(spec["src"])
        src = Image.open(path).convert("RGBA")
        if spec.get("flip"):
            src = src.transpose(Image.FLIP_LEFT_RIGHT)
        self.src_size = src.size
        self.source_alpha = np.asarray(src.getchannel("A"))
        self.scale = float(spec.get("scale", 1.0))
        self.left = int(spec.get("left", 0))
        self.top = int(spec.get("top", 0))
        size = (max(1, round(src.width * self.scale)), max(1, round(src.height * self.scale)))
        # premultiplied resize keeps edges free of grey or key-colour fringes
        im = src.convert("RGBa").resize(size, Image.LANCZOS).convert("RGBA")
        big = Image.new("RGBA", (W + 2 * PAD, H + 2 * PAD), (0, 0, 0, 0))
        big.paste(im, (self.left + PAD, self.top + PAD))
        if spec.get("blur"):
            big = big.convert("RGBa").filter(ImageFilter.GaussianBlur(spec["blur"])).convert("RGBA")
        a = np.asarray(big, np.float32) / 255.0
        a[..., :3] *= a[..., 3:]
        self.big = a
        self.breakout = self._breakout_mask(spec.get("breakout", "all"))
        self._masks = {}

    # ---------- coordinates ----------
    def to_canvas(self, u, v):
        return self.left + u * self.scale, self.top + v * self.scale

    def to_source(self, x, y):
        return (x - self.left) / self.scale, (y - self.top) / self.scale

    def _polygon(self, points, supersample=4):
        """Anti-aliased mask of a source-space polygon on the padded canvas."""
        W, H = self.scene.W + 2 * PAD, self.scene.H + 2 * PAD
        pts = np.array([self.to_canvas(u, v) for u, v in points], np.float64) + PAD
        m = np.zeros((H, W), np.uint8)
        cv2.fillPoly(m, [np.round(pts * (1 << supersample)).astype(np.int32)], 255, cv2.LINE_AA, supersample)
        return m.astype(np.float32) / 255.0

    def _breakout_mask(self, spec):
        """Where the layer may appear outside the window (it may always appear inside)."""
        if spec == "all" or spec is None:
            return None
        polys = list(spec.get("polygons", []))
        if spec.get("top"):  # everything above the top edge of the window may stick out
            edge = (self.scene.window[1] - self.top) / self.scale + 36
            polys.append([[-4000, -4000], [8000, -4000], [8000, edge], [-4000, edge]])
        m = np.zeros((self.scene.H + 2 * PAD, self.scene.W + 2 * PAD), np.float32)
        for p in polys:
            m = np.maximum(m, self._polygon(p))
        return m

    def sample(self, big, sx, sy):
        return cv2.remap(big, (sx + PAD).astype(np.float32), (sy + PAD).astype(np.float32), cv2.INTER_CUBIC,
                         borderMode=cv2.BORDER_CONSTANT, borderValue=0)

    # ---------- motion weights ----------
    def factor(self, f, sx, sy, index):
        """One weight factor in 0..1, evaluated at canvas coords (sx, sy)."""
        kind = f["type"]
        if kind == "ramp":  # 0 at "from", 1 at "to" (either direction), source pixels
            u, v = self.to_source(sx, sy)
            c = u if f["axis"] == "x" else v
            return smooth((c - f["from"]) / float(f["to"] - f["from"]))
        if kind == "gaussian":  # soft spot around a source point
            cx, cy = self.to_canvas(*f["center"])
            sig = f["sigma"] * self.scale
            return np.exp(-((sx - cx) ** 2 + (sy - cy) ** 2) / (2 * sig ** 2))
        if kind in ("polygon", "outside_polygon"):  # feather is in canvas pixels
            if index not in self._masks:
                m = (self._polygon(f["points"]) > 0.5).astype(np.uint8)
                if kind == "polygon":
                    d = cv2.distanceTransform(m, cv2.DIST_L2, 5)
                    w = smooth(d / float(f.get("feather", 60)))
                else:
                    d = cv2.distanceTransform(1 - m, cv2.DIST_L2, 5)
                    w = np.clip(d / float(f.get("feather", 60)), 0, 1)
                self._masks[index] = w.astype(np.float32)
            return self.sample(self._masks[index], sx, sy)
        raise ValueError("unknown weight factor: %s" % kind)

    def weight(self, terms, sx, sy, key):
        """terms: list of factor lists. Factors multiply inside a term; terms combine by max."""
        out = None
        for i, term in enumerate(terms):
            factors = term if isinstance(term, list) else [term]
            w = None
            for j, f in enumerate(factors):
                v = self.factor(f, sx, sy, (key, i, j))
                w = v if w is None else w * v
            out = w if out is None else np.maximum(out, w)
        return out


# ---------- motions: each maps output coords back to where they come from ----------
def progress(m, t, timeline):
    a, b = m.get("time", timeline["burst"])
    return back(seg(t, a, b), m.get("overshoot", timeline.get("overshoot", 1.5)))


def idle(m, t, T):
    """Small wobble after the burst; zero on the last frame."""
    it = m.get("idle")
    if not it:
        return 0.0
    a, b = it.get("from", [1.5, 2.0])
    return math.sin(TAU * (t - T) / it.get("period", 1.4)) * seg(t, a, b)


def apply_motion(layer, m, k, sx, sy, t, T, timeline):
    kind = m["type"]
    if kind == "rise":  # starts displaced by "offset" (canvas px) and settles into place
        q = 1 - progress(m, t, timeline)
        return sx - m["offset"][0] * q, sy - m["offset"][1] * q
    if kind == "grow":  # uniform scale about an anchor, from "from_scale" to 1
        ax, ay = layer.to_canvas(*m["anchor"])
        s = m["from_scale"] + (1 - m["from_scale"]) * progress(m, t, timeline)
        return ax + (sx - ax) / s, ay + (sy - ay) / s
    if kind == "slide_in":  # eased entrance from "from" (canvas px), no overshoot
        a, b = m.get("time", timeline["burst"])
        q = 1 - ease(seg(t, a, b))
        return sx - m["from"][0] * q, sy - m["from"][1] * q
    if kind == "approach":  # travels from far (near a vanishing point) to its final place
        a, b = m["time"]
        p = ease(seg(t, a, b))
        s = m["from_scale"] + (1 - m["from_scale"]) * p
        ax, ay = layer.to_canvas(*m["vanishing_point"])
        bob = m.get("bob", {})
        dy = bob.get("amp", 0) * math.sin(TAU * (t - T) / bob.get("period", 1.1)) * (0.3 + 0.7 * p)
        return ax + (sx - ax) / s, ay + (sy - dy - ay) / s
    if kind == "lunge":  # the weighted region scales / rotates out toward the viewer
        p = progress(m, t, timeline)
        capped = min(p, m.get("max_progress", 99))
        wob = idle(m, t, T)
        s = m.get("from_scale", 1.0) + (1 - m.get("from_scale", 1.0)) * capped
        s += m.get("idle", {}).get("scale", 0) * wob
        angle = math.radians(m.get("from_angle", 0) * (1 - p) + m.get("idle", {}).get("angle", 0) * wob)
        lift = m.get("lift", [0, 0])
        lx, ly = lift[0] * (1 - min(p, 1.0)), lift[1] * (1 - min(p, 1.0))
        ax, ay = layer.to_canvas(*m["anchor"])
        qx, qy = sx, sy
        cx, cy = qx, qy
        for _ in range(m.get("iterations", 5)):  # inverse mapping: weight lives at the source point
            w = layer.weight(m["region"], cx, cy, (k, "w"))
            ks = 1 + (s - 1) * w
            dx, dy = qx - lx * w - ax, qy - ly * w - ay
            if angle:
                c, sn = np.cos(angle * w), np.sin(angle * w)
                dx, dy = dx * c + dy * sn, -dx * sn + dy * c
            cx, cy = (ax + dx / ks).astype(np.float32), (ay + dy / ks).astype(np.float32)
        return cx, cy
    if kind == "sway":  # travelling wave inside a region
        w = layer.weight(m["region"], sx, sy, (k, "w"))
        for axis in ("x", "y"):
            spec = m.get("d" + axis)
            if not spec:
                continue
            if spec.get("space") == "source":
                u, v = layer.to_source(sx, sy)
                c = u if spec["along"] == "x" else v
            else:
                c = sx if spec["along"] == "x" else sy
            base = c / spec["wavelength"] + spec.get("phase", 0.0)
            delta = spec["amp"] * (np.sin(base + spec["speed"] * (t - T)) - np.sin(base))
            if axis == "x":
                sx = (sx - w * delta).astype(np.float32)
            else:
                sy = (sy - w * delta).astype(np.float32)
        return sx, sy
    raise ValueError("unknown motion type: %s" % kind)


def background_image(scene, bg, window):
    """Cover-fit the background into the window, with optional grading for pale pictures."""
    x0, y0, x1, y1 = window
    w, h = x1 - x0, y1 - y0
    im = Image.open(scene.path(bg["src"])).convert("RGB")
    anchor = bg.get("anchor", [0.5, 0.5])
    s = max(w / im.width, h / im.height) * bg.get("zoom", 1.0)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    left, top = round((im.width - w) * anchor[0]), round((im.height - h) * anchor[1])
    im = im.crop((left, top, left + w, top + h))
    if bg.get("blur"):
        im = im.filter(ImageFilter.GaussianBlur(bg["blur"]))
    if bg.get("saturation"):
        im = ImageEnhance.Color(im).enhance(bg["saturation"])
    if bg.get("floor_shade"):  # darken the lower part so a pale photo still shows its bottom edge
        r, g, b, k = bg["floor_shade"]
        ramp = Image.new("L", (1, h), 0)
        for y in range(h):
            u = max(0.0, (y / (h - 1) - 0.3) / 0.7)
            ramp.putpixel((0, y), int(255 * k * u ** 1.2))
        shaded = ImageChops.multiply(im, Image.new("RGB", im.size, (r, g, b)))
        im = Image.composite(shaded, im, ramp.resize(im.size))
    return im


class Scene:
    def __init__(self, scene_file):
        self.file = os.path.abspath(scene_file)
        self.root = os.path.dirname(self.file)
        with open(self.file, encoding="utf-8") as f:
            self.cfg = json.load(f)
        c = self.cfg
        self.W, self.H = c.get("canvas", [1080, 1440])
        self.window = c.get("window", [0, 270, self.W, 1160])
        self.T = float(c.get("duration", 3.0))
        self.fps = int(c.get("fps", 30))
        self.timeline = dict({"burst": [0.45, 1.35], "open": [0.45, 1.05], "overshoot": 1.5}, **c.get("timeline", {}))
        yy, xx = np.mgrid[0:self.H, 0:self.W].astype(np.float32)
        self.X, self.Y = xx, yy
        x0, y0, x1, y1 = self.window
        self.win = ((xx >= x0) & (xx < x1) & (yy >= y0) & (yy < y1)).astype(np.float32)
        # distance outside the window, used to grow the visible area when the frame "opens"
        self.outside = np.maximum(np.maximum(x0 - xx, xx - x1 + 1), np.maximum(y0 - yy, yy - y1 + 1))
        bg = np.asarray(background_image(self, c["background"], self.window), np.float32) / 255.0
        self.bg = cv2.copyMakeBorder(bg, y0 + PAD, self.H - y1 + PAD, x0 + PAD, self.W - x1 + PAD, cv2.BORDER_REPLICATE)
        self.layers = [Layer(s, self) for s in c["layers"]]

    def path(self, rel):
        return rel if os.path.isabs(rel) else os.path.join(self.root, rel)

    def reveal(self, e, feather=110.0):
        m = smooth((e - self.outside) / feather)
        return np.where(self.outside <= 0, 1.0, m).astype(np.float32)

    def _opening(self, layer, t):
        """How far outside the window this layer may show at time t (None = unlimited)."""
        spec = layer.spec.get("reveal", True)
        if spec is False:
            return None
        a, b = spec if isinstance(spec, list) else self.timeline["open"]
        e = 900 * ease(seg(t, a, b))
        return None if e >= 899 else e

    def _ellipse(self, cx, cy, rx, ry, power, squared_x=False):
        dx = (self.X - cx) / rx
        dx = dx ** 4 if squared_x else dx ** 2
        return np.exp(-(dx + ((self.Y - cy) / ry) ** 2) * power)

    def frame(self, t, keep_alpha=False):
        c, T = self.cfg, self.T
        x0, y0, x1, y1 = self.window
        push = c["background"].get("push", 0.08)
        a, b = self.timeline["burst"]
        z = 1 + push * (1 - min(max(back(seg(t, a, b + 0.25), 0.6), 0), 1))
        cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        bx = (cx + (self.X - cx) / z + PAD).astype(np.float32)
        by = (cy + (self.Y - cy) / z + PAD).astype(np.float32)
        bg = cv2.remap(self.bg, bx, by, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        img = np.where(self.win[..., None] > 0, np.clip(bg, 0, 1), 1.0).astype(np.float32)
        for k in c.get("contact", []):  # soft static shadow where something rests on a surface
            m = self._ellipse(k["at"][0], k["at"][1], k["radius"][0], k["radius"][1], 1.2, True) * k.get("alpha", 0.7) * 0.9 * self.win
            col = np.array(k.get("color", [30, 12, 4]), np.float32) / 255
            img = img * (1 - m[..., None]) + col * m[..., None]
        alphas = []
        for li, layer in enumerate(self.layers):
            sx, sy = self.X, self.Y
            for mi, m in enumerate(layer.spec.get("motions", [])):
                sx, sy = apply_motion(layer, m, (li, mi), sx.astype(np.float32), sy.astype(np.float32), t, T, self.timeline)
            sx, sy = sx.astype(np.float32), sy.astype(np.float32)
            cs = layer.spec.get("contact_shadow")
            if cs:  # shadow on water / ground that follows an approaching layer
                ap = next(m for m in layer.spec["motions"] if m["type"] == "approach")
                a0, a1 = ap["time"]
                s = ap["from_scale"] + (1 - ap["from_scale"]) * ease(seg(t, a0, a1))
                vx, vy = layer.to_canvas(*ap["vanishing_point"])
                px, py = layer.to_canvas(*cs["at"])
                m = self._ellipse(vx + (px - vx) * s, vy + (py - vy) * s, cs["radius"][0] * layer.scale * s,
                                  cs["radius"][1] * layer.scale * s, cs.get("power", 1.4)) * cs.get("alpha", 0.55) * self.win
                img = img * (1 - m[..., None])
            fg = np.clip(layer.sample(layer.big, sx, sy), 0, 1)
            if layer.breakout is not None:
                allowed = np.maximum(self.win, layer.sample(layer.breakout, sx, sy))
                fg = fg * allowed[..., None]
            e = self._opening(layer, t)
            if e is not None:
                fg = fg * self.reveal(e)[..., None]
            sh = layer.spec.get("shadow")
            if sh:  # only the part outside the window casts onto the white paper
                out_a = fg[..., 3] * (1 - self.win)
                moved = np.zeros_like(out_a)
                dx, dy = sh.get("dx", -18), sh.get("dy", 26)
                H, W = self.H, self.W
                moved[max(dy, 0):H + min(dy, 0), max(dx, 0):W + min(dx, 0)] = out_a[max(-dy, 0):H + min(-dy, 0), max(-dx, 0):W + min(-dx, 0)]
                sigma = float(sh.get("blur", 20))
                n = int(sigma * 2.5) * 2 + 3
                moved = cv2.GaussianBlur(moved, (n, n), sigma, borderType=cv2.BORDER_CONSTANT)
                moved = moved * sh.get("alpha", 0.24) * (1 - self.win)
                col = np.array(sh.get("color", [60, 44, 48]), np.float32) / 255
                img = img * (1 - moved[..., None]) + col * moved[..., None]
            img = fg[..., :3] + img * (1 - fg[..., 3:])
            if keep_alpha:
                alphas.append(fg[..., 3])
        for fx in c.get("effects", []):
            ov = np.asarray(effects.render(fx, t, self), np.float32) / 255.0
            a = ov[..., 3:]
            if fx.get("clip") == "window":
                a = a * self.win[..., None]
            img = ov[..., :3] * a + img * (1 - a)
        out = Image.fromarray((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8))
        return (out, alphas) if keep_alpha else out
