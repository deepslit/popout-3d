"""Export the text-only package that Xiaohongshu SkillHub accepts.

    python tools/build_skillhub.py [--out dist/skillhub/popout-3d]

SkillHub rejects images, video, archives, YAML, dotfiles and files without an extension, so only an
explicit list is copied. Also refreshes examples/manifest.json (checksums for fetch_examples.py).
"""
import argparse
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
INCLUDE = ["SKILL.md", "README.md", "README.zh-CN.md", "requirements.txt", "scripts/*.py", "references/*.md",
           "examples/manifest.json", "examples/*/scene.json"]
ALLOWED = {".md", ".txt", ".py", ".json"}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp"}


def write_manifest():
    items = {}
    for f in sorted((ROOT / "examples").glob("*/layers/*")):
        if f.suffix.lower() in IMAGE_EXT:
            data = f.read_bytes()
            items[f.relative_to(ROOT / "examples").as_posix()] = {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
    with open(str(ROOT / "examples" / "manifest.json"), "wb") as f:
        f.write((json.dumps(items, indent=1) + "\n").encode("utf-8"))
    return len(items)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=str(ROOT / "dist" / "skillhub" / "popout-3d"))
    args = ap.parse_args()
    out = Path(args.out).resolve()
    if ROOT == out or out in ROOT.parents:
        sys.exit("refusing to write over the source tree")
    print("manifest: %d example files" % write_manifest())
    if out.exists():
        if not (out / "SKILL.md").exists() and any(out.iterdir()):
            sys.exit("%s exists and does not look like an earlier export; remove it yourself" % out)
        shutil.rmtree(out)
    files = []
    for pattern in INCLUDE:
        files += sorted(ROOT.glob(pattern))
    for f in files:
        rel = f.relative_to(ROOT)
        dst = out / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(f, dst)
    shutil.copyfile(ROOT / "LICENSE", out / "LICENSE.txt")

    problems = []
    total = 0
    for f in out.rglob("*"):
        if f.is_file():
            total += f.stat().st_size
            if f.suffix.lower() not in ALLOWED:
                problems.append("extension not accepted: %s" % f.relative_to(out))
            if f.stat().st_size > 10 * 1024 * 1024:
                problems.append("over 10 MB: %s" % f.relative_to(out))
    head = (out / "SKILL.md").read_text(encoding="utf-8").split("---")[1]
    if not re.search(r'^description: ".*"\s*$', head, re.M):
        problems.append("SKILL.md description must be a single double-quoted line")
    if total > 30 * 1024 * 1024:
        problems.append("package is over 30 MB")
    print("%s: %d files, %.0f KB" % (out, sum(1 for f in out.rglob("*") if f.is_file()), total / 1024))
    for p in problems:
        print("PROBLEM", p)
    if not problems:
        print('local checks passed; next: redskillhub-upload publish "%s" --dry-run --agent --source original' % out)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
