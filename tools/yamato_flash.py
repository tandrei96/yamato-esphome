#!/usr/bin/env python3
"""Back up and flash a TYWE1S (ESP8266) Wi-Fi module, using an ESP32 as the USB-serial adapter.

  python yamato_flash.py check                check the connection to the module
  python yamato_flash.py backup               read the original firmware (can be resumed)
  python yamato_flash.py write firmware.bin   write ESPHome (only if a backup exists)
  python yamato_flash.py restore              write the original firmware back

The serial bridge is loaded only into the ESP32's RAM; the program in its flash is not touched.
"""
import argparse
import hashlib
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BRIDGE = Path(__file__).resolve().parent / "bridge_ram.bin"
BACKUPS = ROOT / "backup"
SIZES = {"512KB": 1 << 19, "1MB": 1 << 20, "2MB": 2 << 20, "4MB": 4 << 20}
BLOCK, PIECE = 0x10000, 0x4000
USB_ADAPTERS = {(0x10C4, 0xEA60), (0x1A86, 0x7523), (0x1A86, 0x55D4), (0x0403, 0x6001)}

REPLUG = """
>>> Restart the module in flashing mode:
    1. Unplug the ESP32's USB cable.
    2. Check the wires. BOOT on the Yamato board must be connected to GND.
    3. Wait 5 seconds, plug the cable back in and don't touch anything."""


class Stop(Exception):
    """Stop with a message for the user."""


class PortLost(Exception):
    """The ESP32 disappeared from USB."""


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# ------------------------------------------------------------------ connection through the ESP32

def ports():
    from serial.tools import list_ports
    return list(list_ports.comports())


def find_port(forced=None):
    if forced:
        return forced
    found = [p.device for p in ports() if (p.vid, p.pid) in USB_ADAPTERS]
    if len(found) == 1:
        return found[0]
    raise Stop("No ESP32 found on USB." if not found else
               f"Several adapters found: {', '.join(found)}. Choose one with --port.")


class Relay:
    """Keeps the port open the whole time and offers it on localhost.

    On Windows, closing and reopening the port resets the ESP32 and wipes the bridge from RAM.
    """

    def __init__(self, port, baud):
        import serial
        self.s = serial.Serial()
        self.s.port, self.s.baudrate, self.s.timeout = port, baud, 0.01
        self.s.dtr = self.s.rts = False
        self.s.open()
        self.srv = socket.create_server(("127.0.0.1", 0))
        self.url = f"socket://127.0.0.1:{self.srv.getsockname()[1]}"
        self.client, self.running = None, True
        threading.Thread(target=self._from_usb, daemon=True).start()
        threading.Thread(target=self._from_tcp, daemon=True).start()

    def enter_download(self):
        s = self.s
        s.dtr, s.rts = False, True
        time.sleep(0.1)
        s.dtr, s.rts = True, False
        time.sleep(0.05)
        s.dtr = False
        time.sleep(0.3)

    def _from_usb(self):
        import serial
        while self.running:
            try:
                data = self.s.read(max(1, self.s.in_waiting))
            except (serial.SerialException, OSError, TypeError):
                break                       # the port disappeared or was closed
            client = self.client
            if data and client:
                try:
                    client.sendall(data)
                except OSError:
                    pass                    # the client disconnected

    def _from_tcp(self):
        while self.running:
            try:
                client, _ = self.srv.accept()
            except OSError:
                return
            client.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            self.client = client
            try:
                while data := client.recv(4096):
                    self.s.write(data)
            except OSError:                 # includes serial.SerialException
                pass
            self.client = None
            client.close()

    def close(self):
        self.running = False
        for thing in (self.srv, self.client, self.s):
            try:
                if thing:
                    thing.close()
            except OSError:
                pass


class Link:
    """Starts the bridge and runs esptool through it."""

    def __init__(self, port, baud, log):
        self.port, self.baud, self.log, self.relay = port, baud, log, None
        # At low speed a 16 KB block takes longer than esptool's default 3 second timeout.
        self.cfg = Path(tempfile.mkdtemp()) / "esptool.cfg"
        self.cfg.write_text("[esptool]\ntimeout = 20\nserial_write_timeout = 30\n"
                            "erase_write_timeout_per_mb = 400\n", encoding="ascii")

    def present(self):
        return self.port in [p.device for p in ports()]

    def close(self):
        if self.relay:
            self.relay.close()
            self.relay = None

    def esptool(self, chip, *args):
        cmd = [sys.executable, "-m", "esptool", "--chip", chip, "--port", self.relay.url, "--baud", "115200",
               "--before", "no-reset", "--after", "no-reset", *map(str, args)]
        env = dict(os.environ, ESPTOOL_CFGFILE=str(self.cfg), PYTHONUTF8="1", NO_COLOR="1", COLUMNS="160")
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
        out = p.stdout.decode("utf-8", "replace")
        self.log("$ esptool " + " ".join(map(str, args)) + "\n" + out + f"\n= exit code {p.returncode}")
        if p.returncode and not self.present():
            raise PortLost()
        return p.returncode, out

    def module(self, *args):
        return self.esptool("esp8266", *args)

    def _bridge_ready(self):
        import serial
        try:
            s = serial.serial_for_url(self.relay.url, timeout=0.05)
        except serial.SerialException:
            return False
        try:
            for _ in range(5):              # "?" asks for the bridge status
                s.write(b"?")
                data, end = b"", time.time() + 0.5
                while time.time() < end:
                    data += s.read(256)
                    if b"#YBR L" in data:
                        s.write(b"G")       # "G" makes the bridge transparent
                        time.sleep(0.5)
                        return True
            return False
        except serial.SerialException:
            return False
        finally:
            s.close()

    def start(self):
        import serial
        self.close()
        try:
            self.relay = Relay(self.port, self.baud)
            for _ in range(3):
                self.relay.enter_download()
                code, _out = self.esptool("esp32", "--no-stub", "load-ram", BRIDGE)
                if code == 0 and self._bridge_ready():
                    return
        except serial.SerialException as e:
            if not self.present():
                raise PortLost() from e
            raise Stop(f"Cannot open {self.port}: {e}. Close any other program that is using it.") from e
        if not self.present():
            raise PortLost()
        raise Stop("The bridge does not start on the ESP32. Try another USB cable or another ESP32 board.")

    def detect(self):
        code, out = self.module("flash-id")
        mac = re.search(r"MAC:\s*([0-9a-fA-F:]{17})", out)
        size = re.search(r"Detected flash size:\s*(\S+)", out)
        if code or not mac or not size:
            return None
        if size[1] not in SIZES:
            raise Stop(f"Unknown flash size: {size[1]}.")
        return {"mac": mac[1].lower(), "size": SIZES[size[1]]}

    def wait_replug(self):
        print(REPLUG, flush=True)
        self.close()
        while self.present():
            time.sleep(0.3)
        print("    USB unplugged. Waiting for it to come back...", flush=True)
        while not self.present():
            time.sleep(0.3)
        time.sleep(1)

    def connect(self):
        while True:
            try:
                if not self.present():
                    raise PortLost()
                self.start()
                for _ in range(2):
                    info = self.detect()
                    if info:
                        print(f"Module found: MAC {info['mac']}, {info['size'] // 1024} KB flash.", flush=True)
                        return info
                print("The module does not answer in flashing mode.")
            except PortLost:
                print("The ESP32 is not connected to USB.")
            self.wait_replug()


# ------------------------------------------------------------------ backup

def folder(mac):
    return BACKUPS / mac.replace(":", "")


def load_backup(mac):
    """The valid backup of the module with this MAC, or None."""
    d = folder(mac)
    try:
        st = json.loads((d / "info.json").read_text(encoding="utf-8"))
        image = d / "original.bin"
        if st["mac"] == mac and image.stat().st_size == st["size"] and sha256(image) == st["sha256"]:
            return {**st, "path": image}
    except (OSError, ValueError, KeyError):
        pass
    return None


def pieces(size):
    """The program first, then the end of the flash (settings), then the rest."""
    blocks = list(range(0, size, BLOCK))
    first = len(blocks) // 4
    order = blocks[:first] + blocks[first:][::-1]
    return [b + k for b in order for k in range(0, BLOCK, PIECE)]


def do_backup(link):
    info = link.connect()
    if load_backup(info["mac"]):
        print("A valid backup of this module already exists. Keeping it.")
        return
    d = folder(info["mac"])
    parts = d / "parts"
    parts.mkdir(parents=True, exist_ok=True)
    todo, fails, tmp = pieces(info["size"]), 0, parts / "piece.tmp"

    def part(addr):
        return parts / f"{addr:06x}.bin"

    def missing():
        return [a for a in todo if not (part(a).exists() and part(a).stat().st_size == PIECE)]

    while left := missing():
        a = left[0]
        try:                                # esptool checks every piece against the module's MD5
            code, _out = link.module("read-flash", hex(a), hex(PIECE), tmp)
            if code == 0 and tmp.stat().st_size == PIECE:
                os.replace(tmp, part(a))
                fails = 0
                print(f"\r  Backup: {100 * (len(todo) - len(left) + 1) // len(todo)}%   ", end="", flush=True)
                continue
        except PortLost:
            pass
        fails += 1
        print(f"\n  Piece {a:#x} failed ({fails}). The pieces already read are kept.")
        if fails >= 10:
            raise Stop("Too many errors in a row. Check the solder joints and power, then run backup again.")
        if link.connect()["mac"] != info["mac"]:
            raise Stop("The module was swapped during the backup.")

    data = b"".join(part(a).read_bytes() for a in range(0, info["size"], PIECE))
    if data[0] != 0xE9:
        raise Stop("What was read does not look like ESP8266 firmware.")
    if b"esphome" in data.lower():
        raise Stop("The module already runs ESPHome, so this is not a backup of the original firmware.")
    image = d / "original.bin"
    image.write_bytes(data)
    label = re.search(rb"esp_[A-Za-z0-9_]{0,24}tcl[A-Za-z0-9_.]{0,24}", data)
    (d / "info.json").write_text(json.dumps({
        "mac": info["mac"], "size": info["size"], "sha256": sha256(image),
        "firmware": label[0].decode() if label else None}, indent=1), encoding="utf-8")
    if not load_backup(info["mac"]):
        raise Stop("The saved backup does not pass verification.")
    print(f"\nBackup complete and verified: {image}")
    print("Keep a second copy elsewhere. Do not publish it: it may contain your Wi-Fi password and device keys.")


# ------------------------------------------------------------------ writing

def do_write(link, image, assume_yes=False):
    """image=None writes the original firmware back."""
    if image is not None:
        image = Path(image)
        if not image.is_file() or image.read_bytes()[:1] != b"\xe9":
            raise Stop(f"{image} is not ESP8266 firmware.")
    info = link.connect()
    saved = load_backup(info["mac"])
    if not saved:
        raise Stop("There is no complete backup of this module. Run this first: backup")
    image = image or saved["path"]
    if image.stat().st_size > info["size"]:
        raise Stop("The firmware does not fit in the module's flash.")
    print(f"About to erase module {info['mac']} and write {image.name}.")
    if not assume_yes and input('Type "yes" to continue: ').strip().lower() != "yes":
        raise Stop("Cancelled. Nothing was written.")
    for attempt in range(1, 6):
        print(f"Writing (attempt {attempt}). This takes a few minutes, don't touch anything...", flush=True)
        try:
            code, out = link.module("write-flash", "--flash-mode", "keep", "--flash-freq", "keep",
                                    "--flash-size", "keep", "--erase-all", "0x0", image)
            if code == 0 and "Hash of data verified" in out:
                print("\nDONE: written and verified.\n"
                      "Unplug USB, disconnect BOOT from GND and power the module up again.")
                return
        except PortLost:
            pass
        print("Writing was interrupted. The module is not damaged; starting over.")
        if link.connect()["mac"] != info["mac"]:
            raise Stop("The module was swapped. Nothing will be written to this one.")
    raise Stop("Writing failed. The backup is intact; restart the module and try again.")


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=("check", "backup", "write", "restore"))
    ap.add_argument("firmware", nargs="?", help="the .bin file for write")
    ap.add_argument("--port", help="ESP32 port, e.g. COM5 or /dev/ttyUSB0")
    ap.add_argument("--baud", type=int, default=38400, help="link speed (default 38400)")
    a = ap.parse_args()
    if (a.action == "write") != bool(a.firmware):
        ap.error("the firmware file is required for write and not accepted by the other actions")

    link = None
    with open(ROOT / "yamato_flash.log", "a", encoding="utf-8") as logfile:
        def log(text):
            logfile.write(time.strftime("%Y-%m-%d %H:%M:%S ") + text + "\n")
            logfile.flush()

        try:
            link = Link(find_port(a.port), a.baud, log)
            if a.action == "check":
                link.connect()
            elif a.action == "backup":
                do_backup(link)
            else:
                do_write(link, a.firmware)
        except Stop as e:
            log(f"STOP: {e}")
            sys.exit(f"\nSTOP: {e}")
        except KeyboardInterrupt:
            sys.exit("\nStopped.")
        finally:
            if link:
                link.close()


if __name__ == "__main__":
    main()
