#!/usr/bin/env python3
"""Copie de siguranță și scriere pentru modulul Wi-Fi TYWE1S (ESP8266), printr-un ESP32
folosit ca adaptor USB-serial.

  python yamato_flash.py check                verifică legătura cu modulul
  python yamato_flash.py backup               citește programul original (se poate relua)
  python yamato_flash.py write firmware.bin   scrie ESPHome (numai dacă există copia)
  python yamato_flash.py restore              scrie înapoi programul original

Puntea serială se încarcă numai în memoria RAM a ESP32-ului; programul lui din flash nu se atinge.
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
>>> Repornește modulul în modul de scriere:
    1. Scoate cablul USB al ESP32-ului.
    2. Verifică firele. BOOT de pe placa Yamato trebuie să fie legat la GND.
    3. Așteaptă 5 secunde, bagă cablul la loc și nu mai atinge nimic."""


class Stop(Exception):
    """Oprire cu mesaj pentru utilizator."""


class PortLost(Exception):
    """ESP32-ul a dispărut din USB."""


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# ------------------------------------------------------------------ legătura prin ESP32

def ports():
    from serial.tools import list_ports
    return list(list_ports.comports())


def find_port(forced=None):
    if forced:
        return forced
    found = [p.device for p in ports() if (p.vid, p.pid) in USB_ADAPTERS]
    if len(found) == 1:
        return found[0]
    raise Stop("Nu găsesc ESP32-ul în USB." if not found else
               f"Văd mai multe adaptoare: {', '.join(found)}. Alege unul cu --port.")


class Relay:
    """Ține portul deschis tot timpul și îl oferă pe localhost.

    Pe Windows, închiderea și redeschiderea portului resetează ESP32-ul și șterge puntea din RAM.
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
                break                       # portul a dispărut sau a fost închis
            client = self.client
            if data and client:
                try:
                    client.sendall(data)
                except OSError:
                    pass                    # clientul s-a deconectat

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
            except OSError:                 # include serial.SerialException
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
    """Pornește puntea și rulează esptool prin ea."""

    def __init__(self, port, baud, log):
        self.port, self.baud, self.log, self.relay = port, baud, log, None
        # La viteză mică, un bloc de 16 KB durează mai mult decât limita implicită de 3 secunde.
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
        self.log("$ esptool " + " ".join(map(str, args)) + "\n" + out + f"\n= cod {p.returncode}")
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
            for _ in range(5):              # "?" cere starea punții
                s.write(b"?")
                data, end = b"", time.time() + 0.5
                while time.time() < end:
                    data += s.read(256)
                    if b"#YBR L" in data:
                        s.write(b"G")       # "G" face puntea transparentă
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
            raise Stop(f"Nu pot deschide {self.port}: {e}. Închide celelalte programe care îl folosesc.") from e
        if not self.present():
            raise PortLost()
        raise Stop("Puntea nu pornește pe ESP32. Încearcă alt cablu USB sau altă placă ESP32.")

    def detect(self):
        code, out = self.module("flash-id")
        mac = re.search(r"MAC:\s*([0-9a-fA-F:]{17})", out)
        size = re.search(r"Detected flash size:\s*(\S+)", out)
        if code or not mac or not size:
            return None
        if size[1] not in SIZES:
            raise Stop(f"Mărime de memorie necunoscută: {size[1]}.")
        return {"mac": mac[1].lower(), "size": SIZES[size[1]]}

    def wait_replug(self):
        print(REPLUG, flush=True)
        self.close()
        while self.present():
            time.sleep(0.3)
        print("    USB scos. Îl aștept înapoi...", flush=True)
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
                        print(f"Modul găsit: MAC {info['mac']}, memorie {info['size'] // 1024} KB.", flush=True)
                        return info
                print("Modulul nu răspunde în modul de scriere.")
            except PortLost:
                print("ESP32-ul nu este în USB.")
            self.wait_replug()


# ------------------------------------------------------------------ copia

def folder(mac):
    return BACKUPS / mac.replace(":", "")


def load_backup(mac):
    """Copia validă a modulului cu acest MAC sau None."""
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
    """Întâi programul, apoi sfârșitul memoriei (setările), apoi restul."""
    blocks = list(range(0, size, BLOCK))
    first = len(blocks) // 4
    order = blocks[:first] + blocks[first:][::-1]
    return [b + k for b in order for k in range(0, BLOCK, PIECE)]


def do_backup(link):
    info = link.connect()
    if load_backup(info["mac"]):
        print("Există deja o copie bună a acestui modul. O păstrez.")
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
        try:                                # esptool compară fiecare bucată cu suma MD5 din modul
            code, _out = link.module("read-flash", hex(a), hex(PIECE), tmp)
            if code == 0 and tmp.stat().st_size == PIECE:
                os.replace(tmp, part(a))
                fails = 0
                print(f"\r  Copie: {100 * (len(todo) - len(left) + 1) // len(todo)}%   ", end="", flush=True)
                continue
        except PortLost:
            pass
        fails += 1
        print(f"\n  Bucata {a:#x} a eșuat ({fails}). Bucățile citite rămân salvate.")
        if fails >= 10:
            raise Stop("Prea multe erori la rând. Verifică lipiturile și alimentarea, apoi pornește din nou backup.")
        if link.connect()["mac"] != info["mac"]:
            raise Stop("S-a schimbat modulul în timpul copiei.")

    data = b"".join(part(a).read_bytes() for a in range(0, info["size"], PIECE))
    if data[0] != 0xE9:
        raise Stop("Ce am citit nu arată ca un program ESP8266.")
    if b"esphome" in data.lower():
        raise Stop("Pe modul este deja ESPHome, deci aceasta nu este o copie a originalului.")
    image = d / "original.bin"
    image.write_bytes(data)
    label = re.search(rb"esp_[A-Za-z0-9_]{0,24}tcl[A-Za-z0-9_.]{0,24}", data)
    (d / "info.json").write_text(json.dumps({
        "mac": info["mac"], "size": info["size"], "sha256": sha256(image),
        "firmware": label[0].decode() if label else None}, indent=1), encoding="utf-8")
    if not load_backup(info["mac"]):
        raise Stop("Copia salvată nu trece verificarea.")
    print(f"\nCopie completă și verificată: {image}")
    print("Păstreaz-o și în alt loc. Nu o publica: poate conține parola Wi-Fi și cheile aparatului.")


# ------------------------------------------------------------------ scrierea

def do_write(link, image, assume_yes=False):
    """image=None scrie înapoi originalul."""
    if image is not None:
        image = Path(image)
        if not image.is_file() or image.read_bytes()[:1] != b"\xe9":
            raise Stop(f"{image} nu este un program ESP8266.")
    info = link.connect()
    saved = load_backup(info["mac"])
    if not saved:
        raise Stop("Nu există o copie completă a acestui modul. Rulează întâi: backup")
    image = image or saved["path"]
    if image.stat().st_size > info["size"]:
        raise Stop("Programul nu încape în memoria modulului.")
    print(f"Urmează să șterg modulul {info['mac']} și să scriu {image.name}.")
    if not assume_yes and input('Scrie "da" ca să continui: ').strip().lower() != "da":
        raise Stop("Anulat. Nu am scris nimic.")
    for attempt in range(1, 6):
        print(f"Scriu (încercarea {attempt}). Durează câteva minute, nu atinge nimic...", flush=True)
        try:
            code, out = link.module("write-flash", "--flash-mode", "keep", "--flash-freq", "keep",
                                    "--flash-size", "keep", "--erase-all", "0x0", image)
            if code == 0 and "Hash of data verified" in out:
                print("\nGATA: scris și verificat.\n"
                      "Scoate USB-ul, desprinde BOOT de la GND și pornește din nou modulul.")
                return
        except PortLost:
            pass
        print("Scrierea s-a întrerupt. Modulul nu este stricat, o iau de la capăt.")
        if link.connect()["mac"] != info["mac"]:
            raise Stop("S-a schimbat modulul. Nu scriu nimic pe acesta.")
    raise Stop("Nu am reușit să scriu. Copia originalului este întreagă; repornește și încearcă din nou.")


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=("check", "backup", "write", "restore"))
    ap.add_argument("firmware", nargs="?", help="fișierul .bin pentru write")
    ap.add_argument("--port", help="portul ESP32-ului, de ex. COM5 sau /dev/ttyUSB0")
    ap.add_argument("--baud", type=int, default=38400, help="viteza legăturii (implicit 38400)")
    a = ap.parse_args()
    if (a.action == "write") != bool(a.firmware):
        ap.error("fișierul firmware se dă numai cu write, unde este obligatoriu")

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
            sys.exit("\nOprit.")
        finally:
            if link:
                link.close()


if __name__ == "__main__":
    main()
