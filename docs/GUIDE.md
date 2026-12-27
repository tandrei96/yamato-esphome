# Full guide

## 1. What you need

- A classic ESP32 (ESP32-WROOM board with a CP2102 or CH340). ESP32-S2, S3 and C3 won't work. Neither will WROVER boards, where pins 16 and 17 are already in use.
- A USB **data** cable
- A soldering iron, solder and 5 short wires, ideally under 15 cm
- Python 3.10 or newer, [Git](https://git-scm.com) and [ESPHome](https://esphome.io/guides/installing_esphome)
- Optional: a multimeter and a 100-470 µF capacitor rated 6.3 V or more

Download the project, then run this in its folder:

```
python -m pip install -r tools/requirements.txt
```

## 2. Connect the wires

**Switch the AC off at the breaker**, then unplug the module and take it out. This is the connector on the AC's main board (orange arrow):

<img src="../images/ac-connector.jpg" width="300" alt="Wi-Fi module connector on the AC main board, marked with an orange arrow">

The pads are labelled on the back of the module board:

<img src="../images/board-back.jpg" width="600" alt="Back of the board. Pads from left to right: TXD0, RXD0, TXD1, BOOT, GND, 3.3V">

From left to right: **TXD0, RXD0, TXD1, BOOT, GND, 3.3V**. TXD1 is not used. Keep USB unplugged while you work on the wires.

| Yamato board | ESP32 |
|---|---|
| GND | GND |
| BOOT | GND |
| TXD0 | GPIO16 (RX2) |
| RXD0 | GPIO17 (TX2) |
| 3.3V | 3V3 (**not** 5V/VIN) |

Before you plug in USB:

- Gently tug each wire. None of them should move. Wires that are only pushed into the holes don't make reliable contact.
- Check that no solder joins neighbouring pads, especially 3.3V and GND.
- Tape the wires to the table so they don't pull on the solder joints.

**BOOT only matters at the moment the module gets power.** If you connect it later, unplug USB and plug it back in.

The BOOT button on the ESP32 does not replace this wire. It puts the ESP32 in flashing mode, not the Yamato module.

## 3. Back up the original firmware

Plug USB into the computer and run:

```
python tools/yamato_flash.py backup
```

For 2 MB this takes 10-15 minutes. Don't touch anything during this time and don't let the computer go to sleep.

If the module freezes, the program asks you to unplug and replug USB, then continues where it left off. Every piece is checked against its MD5 checksum.

The backup is saved as `backup/<module address>/original.bin`. **Keep a second copy somewhere else**, but don't publish it.

The LED on the Yamato board is off in flashing mode. This is normal.

## 4. Compile ESPHome

1. Download the component:
   ```
   python tools/get_component.py
   ```
2. Copy `esphome/secrets.example.yaml` to `esphome/secrets.yaml` and fill in your network. It must be a **2.4 GHz** network.
3. Compile:
   ```
   cd esphome
   esphome compile yamato-ac.yaml
   ```

You need the `firmware.bin` file, which ESPHome saves inside `esphome/.esphome/build/yamato-ac/`.

## 5. Write the new firmware

From the project folder:

```
python tools/yamato_flash.py write path/to/firmware.bin
```

The program refuses to write if there is no complete backup of **this** module. Writing takes about 1-2 minutes. Wait for the message **DONE: written and verified**.

An interrupted write does not damage the module: flashing mode is built into the chip, not stored in the memory being erased. Restart it and try again.

## 6. First start

1. Unplug USB.
2. Disconnect **BOOT from GND**.
3. Plug USB back in and wait up to 2 minutes.

If the details in `secrets.yaml` are correct, the module connects by itself. Otherwise:

1. Connect your phone to the **Yamato-AC** network, using the password from `ap_password`.
2. Open <http://192.168.4.1>.
3. Choose your 2.4 GHz network and enter its password.

In Home Assistant: **Settings > Devices & services > Yamato AC > Add**.

## 7. Put the module back

1. Make sure the AC is off at the breaker and unplug USB.
2. Remove the wires and check that no solder is left between the pads.
3. Refit the module, close the AC, then switch the breaker back on.
4. Try a command from Home Assistant.

From now on you can update over Wi-Fi:

```
cd esphome
esphome run yamato-ac.yaml
```

## Going back to the original firmware

Connect the wires again as in step 2 and run:

```
python tools/yamato_flash.py restore
```

You need the `backup/` folder created in step 3.
