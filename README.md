# Yamato AC with ESPHome

Local Home Assistant control for a Yamato mini-split air conditioner, with no cloud. The original Tuya Wi-Fi module (TYWE1S / ESP8266) is backed up and reflashed with ESPHome, using an ordinary ESP32 board as the USB adapter.

<p>
  <img src="images/board-front.jpg" height="380" alt="Front of the TYJW2 V2.0.0 board with the TYWE1S module">
  <img src="images/home-assistant.jpg" height="380" alt="Yamato AC controls and sensors in Home Assistant">
</p>

## Features

- Mode, temperature and fan control from Home Assistant
- Eco, Turbo, Mute, Sleep, display, freeze protection and louvers
- Indoor and outdoor temperature, energy, power and fault codes

Which features work depends on your AC model.

## Supported module

| | |
|---|---|
| Board | TYJW2 V2.0.0 |
| Module | TYWE1S, P/N `2.22.01.00710` (ESP8266EX, 2 MB flash) |
| Label | `esp_air_DIM_tcl_8M_QIO_TLS_1.3.3` |

If your label is different, only make a backup and check compatibility before writing anything. Some newer Tuya modules look the same but use a different chip (not an ESP8266) and won't work with this project.

## What has been tested

| Step | Status |
|---|---|
| Full 2 MB backup, verified | Works on real hardware |
| Writing ESPHome, verified | Works on real hardware |
| `Yamato-AC` network and discovery in Home Assistant | Works |
| The AC responds to commands from Home Assistant | Works |
| Compiling the configuration with ESPHome 2026.12.2 | Works |
| `tools/yamato_flash.py` as published here | Automated tests with a simulated module. It combines the steps used on the real board, but has not been run on hardware in this form |
| Going back to the original firmware (`restore`) | Tested with a simulated module only |

## ⚠️ Safety

- **Switch the AC off at the breaker** before opening it. There is mains voltage inside.
- Take the module out of the AC and work on it on a table. **Never connect USB while the module is plugged into the AC.**
- Power the module with **3.3 V only**, never 5 V.
- Only solder with USB unplugged.
- This may void your warranty. You do it at your own risk.

## Quick start

1. Connect the wires: [docs/GUIDE.md](docs/GUIDE.md#2-connect-the-wires).
2. Back up the original firmware:
   ```
   python -m pip install -r tools/requirements.txt
   python tools/yamato_flash.py backup
   ```
3. Download the component, fill in `esphome/secrets.yaml` and compile ESPHome:
   ```
   python tools/get_component.py
   cd esphome
   esphome compile yamato-ac.yaml
   ```
4. Back in the project folder, write the new firmware:
   ```
   python tools/yamato_flash.py write path/to/firmware.bin
   ```

**Full steps:** [docs/GUIDE.md](docs/GUIDE.md) · **Something not working?** [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md)

## Project contents

| File | Purpose |
|---|---|
| `esphome/yamato-ac.yaml` | ESPHome configuration |
| `esphome/secrets.example.yaml` | Template for your passwords |
| `tools/yamato_flash.py` | Backup, write and restore |
| `tools/bridge_ram.bin` | Serial bridge for the ESP32, loaded only into RAM |
| `tools/get_component.py` | Downloads and fixes the AC component |
| `tests/` | Automated tests, no hardware needed |

`bridge_ram.bin` is a 1344-byte precompiled program whose source code is not available. It does not modify the ESP32's flash. SHA-256:
`4b439c3fd5a933253e55d54d8800d2b6c01d8ba5a7e08766ebe477b58af74d07`

## Never publish these

`backup/`, `secrets.yaml`, `*.log` and compiled `firmware.bin` files. They may contain your Wi-Fi password and device keys. `.gitignore` already excludes them.

## Tests

```
python -m unittest discover -s tests
```

## Credits

Communication with the AC is handled by the [rog713/pioneer-wyt-esphome](https://github.com/rog713/pioneer-wyt-esphome) component, a fork of [KyleTeal/pioneer-wyt-esphome](https://github.com/KyleTeal/pioneer-wyt-esphome). It has no published license, so it is downloaded from its author instead of being copied here.

## License

[MIT](LICENSE) © 2026 AndreiT. The license covers only the files in this project, not the component downloaded by `tools/get_component.py`, which belongs to its authors.

This is an independent project, not affiliated with Yamato, TCL, Pioneer or Tuya.
