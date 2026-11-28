"""Render a scene.json: still preview and layout lint, then the 3-second video and checks.

    python run_pipeline.py --scene <workdir>/scene.json --stage still     # a few seconds
    python run_pipeline.py --scene <workdir>/scene.json --stage render    # video + cover
    python run_pipeline.py --scene <workdir>/scene.json --stage verify    # technical checks
    python run_pipeline.py --scene <workdir>/scene.json --stage all

Everything is written to <workdir>/output (change with --out).
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time

import cv2
import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True  # keep an installed (possibly read-only) skill folder clean
import engine  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def find_ffmpeg():
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        sys.exit("ffmpeg not found. Install it, or: pip install imageio-ffmpeg")


# ---------- still + lint ----------
def lint(scene, img, alphas):
    W, H = scene.W, scene.H
    x0, y0, x1, y1 = scene.window
    rgb = np.asarray(img, np.float32)
    white = rgb.min(-1) > 244
    warnings = []
    roles = [layer.spec.get("role", "subject") for layer in scene.layers]
    subj = np.zeros((H, W), bool)
    for a, role in zip(alphas, roles):
        m = a > 0.5
        if role == "scene":  # scenery only counts where it sticks out of the window
            m = m & (scene.win < 0.5)
        subj |= m
    outside = subj & (scene.win < 0.5)
    metrics = {
        "top_band": y0 / H, "bottom_band": (H - y1) / H,
        "clean_white_top": float(white[:y0].mean()) if y0 else 0.0,
        "clean_white_bottom": float(white[y1:].mean()) if y1 < H else 0.0,
        "top_edge_crossed": float(subj[max(y0 - 3, 0):y0, x0:x1].any(0).mean()) if y0 else 0.0,
        "bottom_edge_crossed": float(subj[y1:y1 + 3, x0:x1].any(0).mean()) if y1 < H else 0.0,
        "subject_share": float(subj.mean()),
        "breakout_share": float(outside.sum() / max(subj.sum(), 1)),
    }
    if min(metrics["top_band"], metrics["bottom_band"]) < 0.15:
        warnings.append("THIN_BAND: a white band is under 15% of the height; keep the window around y 270-1160 on 1080x1440")
    for side in ("top", "bottom"):
        if metrics["clean_white_" + side] < 0.55:
            warnings.append("BUSY_%s_BAND: less than 55%% of the %s white band is clean; break out less or drop decoration" % (side.upper(), side))
        if metrics[side + "_edge_crossed"] > 0.62:
            warnings.append("%s_EDGE_HIDDEN: over 62%% of the %s window edge is covered; viewers cannot see where the frame is" % (side.upper(), side))
    if outside.sum() < 0.004 * W * H:
        warnings.append("NOTHING_POPS_OUT: almost nothing crosses the window edges")
    for i, layer in enumerate(scene.layers):
        if layer.spec.get("role") == "scene" or layer.spec.get("allow_cut"):
            continue
        a = layer.source_alpha
        h = a.shape[0]
        for col, edge, name in ((a[:, :3], layer.left, "left"), (a[:, -3:], layer.left + a.shape[1] * layer.scale, "right")):
            rows = np.nonzero((col > 128).any(1))[0]
            if len(rows) < 0.03 * h or not (x0 + 2 < edge < x1 - 2):
                continue
            ys = layer.top + rows * layer.scale
            if ((ys > y0) & (ys < y1)).any():
                warnings.append("CUT_EDGE_VISIBLE: layer %d (%s) is cut off on its %s side and that cut lands inside the window; widen the image (widen.py) or align the window edge to it"
                                % (i, layer.spec["src"], name))
    return metrics, warnings


def stage_still(scene, out):
    t0 = time.time()
    img, alphas = scene.frame(scene.T, keep_alpha=True)
    img.save(os.path.join(out, "still.png"))
    metrics, warnings = lint(scene, img, alphas)
    # cut-out check: every layer over a saturated backdrop, so fringes and holes show
    thumbs = []
    for layer in scene.layers:
        im = Image.open(scene.path(layer.spec["src"])).convert("RGBA")
        base = Image.new("RGBA", im.size, (40, 110, 210, 255))
        base.alpha_composite(im)
        base.thumbnail((720, 720))
        thumbs.append(base.convert("RGB"))
        if (np.asarray(im.getchannel("A")) > 250).mean() > 0.995:
            warnings.append("NO_ALPHA: %s is fully opaque; it needs a transparent background (see matte.py)" % layer.spec["src"])
    sheet = Image.new("RGB", (sum(t.width for t in thumbs) + 12 * (len(thumbs) + 1), max(t.height for t in thumbs) + 24), (225, 226, 232))
    x = 12
    for t in thumbs:
        sheet.paste(t, (x, 12))
        x += t.width + 12
    sheet.save(os.path.join(out, "cutout_check.jpg"), quality=90)
    report = {"metrics": {k: round(v, 3) for k, v in metrics.items()}, "layout_warnings": warnings}
    json.dump(report, open(os.path.join(out, "layout_report.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("still.png (%.1fs)" % (time.time() - t0))
    print("metrics:", report["metrics"])
    for w in warnings:
        print("LINT WARNING", w)
    if not warnings:
        print("layout lint: no warnings")


# ---------- video ----------
def stage_render(scene, out):
    n = int(round(scene.fps * scene.T))
    path = os.path.join(out, "video_3s.mp4")
    enc = subprocess.Popen(
        [find_ffmpeg(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (scene.W, scene.H),
         "-r", str(scene.fps), "-i", "-", "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
         "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
         "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-movflags", "+faststart", path], stdin=subprocess.PIPE)
    picks = {round(t / scene.T * (n - 1)): t for t in (0.0, 0.55, 0.75, 0.95, 1.2, 1.5, 2.0, scene.T)}
    sheet = Image.new("RGB", (4 * 360 + 60, 2 * 480 + 36), (225, 226, 232))
    t0 = time.time()
    slot = 0
    for i in range(n):
        img = scene.frame(i * scene.T / (n - 1))
        enc.stdin.write(img.tobytes())
        if i in picks:
            cell = img.resize((360, 480), Image.LANCZOS)
            ImageDraw.Draw(cell).text((6, 6), "%.2fs" % (i * scene.T / (n - 1)), fill=(200, 0, 0))
            sheet.paste(cell, (12 + (slot % 4) * 372, 12 + (slot // 4) * 492))
            slot += 1
        if i == n - 1:
            img.save(os.path.join(out, "cover.png"))
    enc.stdin.close()
    if enc.wait() != 0:
        sys.exit("ffmpeg failed")
    sheet.save(os.path.join(out, "keyframes.jpg"), quality=90)
    print("video_3s.mp4: %d frames in %.1fs, %.2f MB" % (n, time.time() - t0, os.path.getsize(path) / 1048576))


# ---------- verification ----------
def read_frames(path, W, H):
    raw = subprocess.run([find_ffmpeg(), "-v", "error", "-i", path, "-vf", "scale=in_color_matrix=bt709,format=rgb24",
                          "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3)


def stage_verify(scene, out):
    path = os.path.join(out, "video_3s.mp4")
    if not os.path.exists(path):
        sys.exit("render first: %s is missing" % path)
    f = read_frames(path, scene.W, scene.H)
    problems = []
    expected = int(round(scene.fps * scene.T))
    if len(f) != expected:
        problems.append("frame count %d, expected %d" % (len(f), expected))
    size_mb = os.path.getsize(path) / 1048576
    if size_mb > 20:
        problems.append("video is %.1f MB; the video-to-live mini tool accepts up to 20 MB" % size_mb)
    cover = np.asarray(Image.open(os.path.join(out, "cover.png")).convert("RGB"), np.float32)
    last_diff = float(np.abs(f[-1].astype(np.float32) - cover).mean())
    if last_diff > 4:
        problems.append("last frame differs from cover.png (mean %.1f)" % last_diff)
    # what still moves after the subject has popped out
    settled = scene.cfg.get("settled_after", 1.8)
    tail = f[int(settled * scene.fps):].astype(np.float32)
    delta = (tail.max(0) - tail.min(0)).mean(-1)
    base = np.asarray(Image.fromarray(f[-1]).convert("L").convert("RGB"), np.float32) * 0.45 + 140
    a = np.clip((delta - 8) / 70, 0, 1)[..., None]
    heat = np.clip(base * (1 - a) + np.array([230, 20, 40], np.float32) * a, 0, 255).astype(np.uint8)
    heat_img = Image.fromarray(heat)
    draw = ImageDraw.Draw(heat_img)
    regions = []
    for r in scene.cfg.get("static_regions", []):
        layer = scene.layers[r["layer"]]
        u0, v0, u1, v1 = r["box"]
        x0, y0 = layer.to_canvas(u0, v0)
        x1, y1 = layer.to_canvas(u1, v1)
        box = [max(int(x0), 0), max(int(y0), 0), min(int(x1), scene.W), min(int(y1), scene.H)]
        share = float((delta[box[1]:box[3], box[0]:box[2]] > 25).mean())
        regions.append({"name": r["name"], "moving_pixels": round(share, 4)})
        draw.rectangle(box, outline=(20, 110, 255), width=4)
        if share > 0.03:
            problems.append("static region '%s' still moves (%.1f%% of its pixels)" % (r["name"], share * 100))
    heat_img.resize((scene.W // 2, scene.H // 2), Image.LANCZOS).save(os.path.join(out, "motion_check.jpg"), quality=90)
    # strip around the window edges during the burst, where seams and clipping show up
    x0, y0, x1, y1 = scene.window
    strips = []
    for t in (0.55, 0.8, 1.0, 1.2):
        frame = Image.fromarray(f[min(int(t * scene.fps), len(f) - 1)])
        for y in (y0, y1):
            strips.append(frame.crop((0, max(y - 70, 0), scene.W, min(y + 70, scene.H))))
    edge = Image.new("RGB", (scene.W * 2 + 36, 4 * 152 + 12), (225, 60, 200))
    for i, s in enumerate(strips):
        edge.paste(s, (12 + (i % 2) * (scene.W + 12), 12 + (i // 2) * 152))
    edge.save(os.path.join(out, "edge_check.jpg"), quality=90)
    report = {"technical_status": "PASS" if not problems else "FAIL", "problems": problems, "frames": len(f),
              "size_mb": round(size_mb, 2), "last_frame_vs_cover": round(last_diff, 2), "static_regions": regions,
              "visual_checks_not_automated": ["cut-out fringes (cutout_check.jpg)", "clipping or seams while bursting (keyframes.jpg, edge_check.jpg)",
                                              "only intended parts move (motion_check.jpg)", "subject anatomy and text"]}
    json.dump(report, open(os.path.join(out, "verify_report.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(report, ensure_ascii=False, indent=1))
    return not problems


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--scene", required=True, help="path to scene.json")
    ap.add_argument("--out", help="output folder (default: <scene folder>/output)")
    ap.add_argument("--stage", choices=["still", "render", "verify", "all"], default="all")
    args = ap.parse_args()
    cv2.setNumThreads(0 if os.environ.get("POPOUT_SINGLE_THREAD") else cv2.getNumberOfCPUs())
    scene = engine.Scene(args.scene)
    out = args.out or os.path.join(scene.root, "output")
    os.makedirs(out, exist_ok=True)
    ok = True
    if args.stage in ("still", "all"):
        stage_still(scene, out)
    if args.stage in ("render", "all"):
        stage_render(scene, out)
    if args.stage in ("verify", "all"):
        ok = stage_verify(scene, out)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
