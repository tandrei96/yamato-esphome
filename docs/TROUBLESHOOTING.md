# Troubleshooting

Technical details of every run are saved in `yamato_flash.log`, in the project folder. Check the file for private data before sharing it.

For a quick connection check that doesn't back up or write anything:

```
python tools/yamato_flash.py check
```

## No ESP32 found on USB

- Try another port and another cable. Some cables only charge.
- Install the CP210x or CH340 driver, depending on your board.
- If you have several adapters, choose the right one: `--port COM5` on Windows or `--port /dev/ttyUSB0` on Linux.
- Close any program that is using the port, such as a serial monitor.

If the ESP32 disappears when you connect 3V3, unplug USB and look for a short between 3.3V and GND.

## The module does not answer in flashing mode

Check these in order:

1. **The LED on the Yamato board is on:** the original firmware started. BOOT was not at GND when the module powered up. Check the solder joint and replug USB.
2. **The LED is off:** this is normal in flashing mode, but it can also mean there is no power. Measure 3.3 V between 3.3V and GND, directly on the Yamato board.
3. **TXD0 and RXD0:** TXD0 goes to 16 and RXD0 to 17. Don't use the ESP32's TX/RX pins.
4. **GND and TXD0:** a poor joint here corrupts the replies even though the module receives the commands.

Replug USB after any change to the wires. The module sets its speed from the first signals it receives, so touching a wire after power-up can confuse it.

If it still doesn't work, leave USB plugged in and disconnect only the 3V3 wire at the ESP32. Wait 3 seconds and reconnect it.

## The backup stops partway

- The pieces already read are kept. Replug USB when asked.
- Shorten the wires and redo the GND, 3.3V and TXD0 joints.
- Add a 100-470 µF capacitor between 3.3V and GND on the Yamato board, with the striped side to GND.
- Try a lower speed: `--baud 28800`. The default is already reduced to 38400, because short pulses on TXD0 were being lost at 115200.

## Writing stops partway

Replug USB when asked and let the program start over. The module is not damaged. Don't put it back in the AC until you see **DONE: written and verified**.

## The Yamato-AC network doesn't appear

- Wait 2 minutes and check that BOOT is disconnected from GND.
- The module may already be on your network. Look for it in Home Assistant or in your router's device list.
- If the network keeps appearing and disappearing, the ESP32 can't supply enough current for Wi-Fi. Use the capacitor described above, or a separate 3.3 V supply (at least 500 mA) with a shared GND.

## It shows up in Home Assistant, but the AC doesn't respond

- On the table this is normal: sensors and commands only work with the module plugged into the AC.
- In the AC, check that the module's connector is fully seated.
- Compare your module's label with the one in the [README](../README.md#supported-module).

## Compile errors

- `components` doesn't exist: run `python tools/get_component.py`.
- `secrets.yaml` is missing: copy `secrets.example.yaml` and fill it in.
- An error about `bit` in `bb_protocol.cpp`: the component was copied by hand, without the fix. Run `get_component.py` again.
