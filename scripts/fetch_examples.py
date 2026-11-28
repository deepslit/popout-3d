"""Download the example pictures (needed only to render the bundled examples).

    python fetch_examples.py [name ...]

The SkillHub package ships text only. Files come from the skill's GitHub repository and are verified
against the checksums in examples/manifest.json.
"""
import hashlib
import json
import sys
from pathlib import Path
from urllib.request import Request, urlopen

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://raw.githubusercontent.com/deepslit/popout-3d/main/examples/"


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def main():
    manifest = json.loads((ROOT / "examples" / "manifest.json").read_text(encoding="utf-8"))
    wanted = sys.argv[1:] or sorted({p.split("/")[0] for p in manifest})
    failed = []
    for rel, info in sorted(manifest.items()):
        if rel.split("/")[0] not in wanted:
            continue
        dst = ROOT / "examples" / rel
        if dst.exists() and sha256(dst.read_bytes()) == info["sha256"]:
            continue
        try:
            data = urlopen(Request(BASE + rel, headers={"User-Agent": "popout-3d"}), timeout=30).read()
        except Exception as e:
            print("  %s: %s" % (rel, e))
            failed.append(rel)
            continue
        if sha256(data) != info["sha256"]:
            print("  checksum mismatch for %s" % rel)
            failed.append(rel)
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(data)
        print("downloaded", rel)
    if failed:
        print("FAILED:", ", ".join(failed))
        print("Examples are optional; the skill works without them.")
        return 1
    print("examples ready")
    return 0


if __name__ == "__main__":
    sys.exit(main())
