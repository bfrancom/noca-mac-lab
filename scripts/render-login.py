"""Render the lab login jobs for review, without installing or loading anything."""
import os
import plistlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def render(home, output):
    if not home.is_absolute():
        raise ValueError("Need an absolute home directory")
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    for suffix in ("ollama", "router", "controllers"):
        label = "local.noca." + suffix
        source = ROOT / "templates" / (label + ".plist.in")
        # Substitute in parsed values so special characters in the path are escaped.
        def expand(obj):
            if isinstance(obj, dict):
                return {k: expand(v) for k, v in obj.items()}
            if isinstance(obj, list):
                return [expand(v) for v in obj]
            if isinstance(obj, str):
                return obj.replace("__HOME__", str(home))
            return obj
        job = expand(plistlib.loads(source.read_bytes()))
        if job["Label"] != label:
            raise ValueError(label)
        dest = output / (label + ".plist")
        with dest.open("xb") as stream:
            plistlib.dump(job, stream)
        print(dest)


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Usage: python3 scripts/render-login.py")
    os.umask(0o077)
    render(Path.home(), ROOT / ".local" / "login")
