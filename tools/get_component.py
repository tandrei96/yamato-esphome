#!/usr/bin/env python3
"""Download the pioneer_minisplit ESPHome component and apply the one fix it needs.

The component has no published license, so it is not included in this project.
The version is pinned so the result is always the same.
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = "https://github.com/rog713/pioneer-wyt-esphome"
COMMIT = "81fa322ed353746c69e31bd6d567dfd45e85370f"
DEST = Path(__file__).resolve().parent.parent / "esphome" / "components" / "pioneer_minisplit"
ANCHOR = "#include <cmath>\n"
FIX = ANCHOR + """
// Arduino.h defines bit(b) as a macro, which breaks the two-argument bit() helper below.
#ifdef bit
#undef bit
#endif
"""


def patch(text):
    text = text.replace("\r\n", "\n")
    if "#undef bit" in text:
        return text
    if text.count(ANCHOR) != 1:
        raise SystemExit("bb_protocol.cpp has changed; the fix can no longer be applied automatically.")
    return text.replace(ANCHOR, FIX)


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if not shutil.which("git"):
        raise SystemExit("Git is required: https://git-scm.com")
    print("Downloading", REPO, flush=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        def git(*args):
            subprocess.run(["git", "-C", tmp, *args], check=True)

        try:
            git("init", "-q")
            git("fetch", "-q", "--depth", "1", REPO, COMMIT)
            git("-c", "core.autocrlf=false", "checkout", "-q", "FETCH_HEAD")
        except subprocess.CalledProcessError:
            raise SystemExit("Download failed. Check your internet connection and try again.")
        source = Path(tmp) / "esphome" / "components" / DEST.name
        fixed = patch((source / "bb_protocol.cpp").read_text(encoding="utf-8"))
        if DEST.exists():
            shutil.rmtree(DEST)
        shutil.copytree(source, DEST)
    (DEST / "bb_protocol.cpp").write_text(fixed, encoding="utf-8", newline="\n")
    print("Done:", DEST)


if __name__ == "__main__":
    main()
