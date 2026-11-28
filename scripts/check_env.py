"""Check Python, packages and ffmpeg before rendering (standard library only).

    python check_env.py
"""
from __future__ import print_function

import importlib.util
import json
import platform
import shutil
import subprocess
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
MODULES = [("numpy", "numpy"), ("PIL", "Pillow"), ("cv2", "opencv-python")]


def main():
    problems, commands = [], []
    exe = sys.executable or ""
    if "WindowsApps" in exe:
        problems.append("this is the Windows Store python stub; use a real Python installation")
    if sys.version_info < (3, 8):
        problems.append("Python %s is too old; 3.8 or newer is required" % platform.python_version())
    missing = [pkg for mod, pkg in MODULES if importlib.util.find_spec(mod) is None]
    if missing:
        problems.append("missing packages: " + ", ".join(missing))
        commands.append('"%s" -m pip install -r "%s"' % (exe, ROOT / "requirements.txt"))
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg and importlib.util.find_spec("imageio_ffmpeg") is None:
        problems.append("ffmpeg not found")
        commands.append('"%s" -m pip install imageio-ffmpeg   (or install ffmpeg and add it to PATH)' % exe)
    exe_ff = ffmpeg
    if not exe_ff and importlib.util.find_spec("imageio_ffmpeg") is not None:
        import imageio_ffmpeg
        exe_ff = imageio_ffmpeg.get_ffmpeg_exe()
    if exe_ff:
        try:
            listing = subprocess.run([exe_ff, "-hide_banner", "-encoders"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30).stdout
            if b"libx264" not in listing:
                problems.append("this ffmpeg cannot encode H.264 (no libx264)")
                commands.append('"%s" -m pip install imageio-ffmpeg   and put its binary first on PATH' % exe)
        except Exception as e:
            problems.append("ffmpeg failed to run: %s" % e)
    free_gb = round(shutil.disk_usage(str(Path.cwd())).free / 1024 ** 3, 1)
    if free_gb < 1:
        problems.append("less than 1 GB free disk space here")
    print(json.dumps({"status": "OK" if not problems else "NEEDS_SETUP", "python": platform.python_version(), "interpreter": exe,
                      "ffmpeg": ffmpeg or ("imageio-ffmpeg" if importlib.util.find_spec("imageio_ffmpeg") else None), "free_disk_gb": free_gb,
                      "problems": problems, "recommended_commands": commands}, ensure_ascii=False, indent=1))
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
