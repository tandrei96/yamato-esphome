"""Tests without hardware: a simulated module that fails and disconnects."""
import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import get_component  # noqa: E402
import yamato_flash as yf  # noqa: E402

ORIGINAL = (b"\xe9original" + bytes(range(256)) * 4096)[:1 << 20]
NEW = b"\xe9" + b"esphome" * 1000


class FakeLink:
    def __init__(self, flash=ORIGINAL, mac="aa:bb:cc:dd:ee:ff", fail=()):
        self.flash, self.mac, self.fail = bytearray(flash), mac, dict(fail)
        self.calls, self.connects, self.writes = 0, 0, 0

    def connect(self):
        self.connects += 1
        return {"mac": self.mac, "size": len(self.flash)}

    def module(self, cmd, *a):
        self.calls += 1
        problem = self.fail.pop(self.calls, None)
        if problem == "lost":
            raise yf.PortLost()
        if cmd == "read-flash":
            addr, n, path = int(a[0], 16), int(a[1], 16), a[2]
            Path(path).write_bytes(self.flash[addr:addr + (n // 2 if problem else n)])
            return (2, "error") if problem else (0, "")
        self.writes += 1
        self.flash[:] = b"\xff" * len(self.flash)
        if problem:
            return 2, "error"
        data = Path(a[-1]).read_bytes()
        self.flash[:len(data)] = data
        return 0, "Hash of data verified"


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        yf.BACKUPS = self.dir / "backup"
        self.fw = self.dir / "firmware.bin"
        self.fw.write_bytes(NEW)
        out = contextlib.redirect_stdout(io.StringIO())
        out.__enter__()
        self.addCleanup(out.__exit__, None, None, None)

    def test_order_covers_whole_memory_once(self):
        for size in yf.SIZES.values():
            self.assertEqual(sorted(yf.pieces(size)), list(range(0, size, yf.PIECE)))

    def test_backup_survives_errors_and_is_exact(self):
        link = FakeLink(fail={3: "error", 9: "lost"})
        yf.do_backup(link)
        self.assertEqual(yf.load_backup(link.mac)["path"].read_bytes(), ORIGINAL)
        self.assertEqual(link.connects, 3)

    def test_backup_resumes(self):
        with self.assertRaises(yf.Stop):
            yf.do_backup(FakeLink(fail={n: "error" for n in range(6, 40)}))
        again = FakeLink()
        yf.do_backup(again)
        self.assertEqual(again.calls, len(ORIGINAL) // yf.PIECE - 5)

    def test_write_refused_without_backup(self):
        link = FakeLink()
        with self.assertRaises(yf.Stop):
            yf.do_write(link, self.fw, assume_yes=True)
        self.assertEqual(bytes(link.flash), ORIGINAL)

    def test_write_refused_for_other_module_or_damaged_backup(self):
        link = FakeLink()
        yf.do_backup(link)
        other = FakeLink(mac="11:22:33:44:55:66")
        with self.assertRaises(yf.Stop):
            yf.do_write(other, self.fw, assume_yes=True)
        path = yf.load_backup(link.mac)["path"]
        path.write_bytes(path.read_bytes()[:-1] + b"\x00")
        with self.assertRaises(yf.Stop):
            yf.do_write(link, self.fw, assume_yes=True)
        self.assertEqual((link.writes, other.writes), (0, 0))

    def test_write_retries_then_restore_brings_original_back(self):
        link = FakeLink()
        yf.do_backup(link)
        link.fail = {link.calls + 1: "error", link.calls + 2: "lost"}
        yf.do_write(link, self.fw, assume_yes=True)
        self.assertEqual(bytes(link.flash[:len(NEW)]), NEW)
        yf.do_write(link, None, assume_yes=True)
        self.assertEqual(bytes(link.flash), ORIGINAL)

    def test_esphome_is_not_accepted_as_original(self):
        flash = NEW + b"\xff" * ((1 << 20) - len(NEW))
        with self.assertRaises(yf.Stop):
            yf.do_backup(FakeLink(flash=flash))

    def test_patch_is_applied_once(self):
        src = '#include "a.h"\r\n\r\n#include <cmath>\r\n\r\nnamespace x {}\r\n'
        once = get_component.patch(src)
        self.assertEqual(once.count("#undef bit"), 1)
        self.assertEqual(get_component.patch(once), once)


if __name__ == "__main__":
    unittest.main()
