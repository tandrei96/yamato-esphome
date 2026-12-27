#!/usr/bin/env python3
"""Descarcă componenta ESPHome pioneer_minisplit și aplică singura corecție necesară.

Componenta nu are o licență publicată, așa că nu este inclusă în acest proiect.
Versiunea este fixată, ca rezultatul să fie mereu același.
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
        raise SystemExit("bb_protocol.cpp s-a schimbat; corecția nu mai poate fi aplicată automat.")
    return text.replace(ANCHOR, FIX)


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if not shutil.which("git"):
        raise SystemExit("Ai nevoie de Git: https://git-scm.com")
    print("Descarc", REPO, flush=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        def git(*args):
            subprocess.run(["git", "-C", tmp, *args], check=True)

        try:
            git("init", "-q")
            git("fetch", "-q", "--depth", "1", REPO, COMMIT)
            git("-c", "core.autocrlf=false", "checkout", "-q", "FETCH_HEAD")
        except subprocess.CalledProcessError:
            raise SystemExit("Descărcarea nu a reușit. Verifică internetul și încearcă din nou.")
        source = Path(tmp) / "esphome" / "components" / DEST.name
        fixed = patch((source / "bb_protocol.cpp").read_text(encoding="utf-8"))
        if DEST.exists():
            shutil.rmtree(DEST)
        shutil.copytree(source, DEST)
    (DEST / "bb_protocol.cpp").write_text(fixed, encoding="utf-8", newline="\n")
    print("Gata:", DEST)


if __name__ == "__main__":
    main()
