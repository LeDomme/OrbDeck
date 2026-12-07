# Development and hardware bring-up

## Toolchain

ESPHome 2026.11.0, native ESP-IDF. Run from the repository root in Linux/WSL:
```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp firmware/secrets.example.yaml firmware/secrets.yaml
```
Replace ALL dummy secrets before flashing. Generate a unique API key (32 random bytes, base64) and a unique OTA password. Do not copy real credentials into CI or Git.

```sh
esphome config firmware/orbdeck-test.yaml
esphome compile firmware/orbdeck-test.yaml
```
Alternatively use the pinned image:
```sh
docker run --rm -v "$PWD:/config" ghcr.io/esphome/esphome:2026.11.0 config firmware/orbdeck-test.yaml
docker run --rm -v "$PWD:/config" ghcr.io/esphome/esphome:2026.11.0 compile firmware/orbdeck-test.yaml
```

## Verified CI baseline

[Build 47721578103](https://github.com/LeDomme/OrbDeck/actions/runs/47721578103) passed validation and compilation for commit 05f859e70d541e35400e6e6ffe4b1d7b0fd12238 with ESPHome 2026.11.0 and native ESP-IDF. Reported image size: 784315 bytes (42.7% of 1835008); static DRAM: 46164 bytes (25.5% of 180736); IRAM: 79355 bytes (60.54% of 131072). The initial on-device test confirmed 14,400 bytes per panel (72,000 bytes total) and 124,416 bytes of free internal heap after the first redraw, before Wi-Fi association.

CI uses public dummy credentials and does not upload binaries. Compile locally with private secrets before flashing. The native toolchain generated the initial USB image at `firmware/.esphome/build/orbdeck-test/build/firmware.factory.bin` and the OTA image at `firmware/.esphome/build/orbdeck-test/build/firmware.ota.bin`. For the first USB installation with ESPHome Web on Windows, select the factory image, not the OTA image, after making a complete backup.

## Backup before any upload

Use a spare unit. Identify the serial port, verify flash size with esptool and back up the entire flash before writing anything. A full backup can contain Wi-Fi credentials: keep it private. Do not erase flash or use the original firmware's OTA mechanism. The original partitions differ from ESPHome's standard OTA layout; perform the first installation over USB using the ESPHome-generated initial install image.

Example with esptool v5 in the local environment, assuming the device reports 4 MB:
```sh
esptool --chip esp32 --port /dev/ttyUSB0 flash-id
mkdir -p backups
esptool --chip esp32 --port /dev/ttyUSB0 read-flash 0 0x400000 backups/info-orbs-original.bin
```
Check the backup size and hash, then keep a second copy. Adjust size/port to match hardware. If USB passthrough in WSL is not available, use ESPHome Web or esptool on Windows for the USB step. To restore a verified matching full dump, use esptool write-flash at offset 0; never restore to a different device without checking compatibility.

Only after validation, compilation and backup:
```sh
esphome run firmware/orbdeck-test.yaml --device /dev/ttyUSB0
```

## Hardware bring-up: display startup and diagnostics

The first hardware test verified all five panel addresses, BGR order, required color inversion, Wi-Fi, encrypted API and an authenticated OTA upload. The unit reported ESP32 revision 3.1 and 4 MB flash. The OTA upload succeeded after retries and a switch to UDP; weak Wi-Fi and roaming were observed, but the root cause of the transfer timeouts is not established.

The next experimental build keeps the same register sequence from the pinned ESPHome GC9A01A model, but substitutes display-off for display-on. After the first complete redraw it enables each panel over the existing SPI device. There is no separate backlight GPIO on the original PCB. The new startup sequence and 20 MHz SPI default require physical verification. The pinned initialization table must be reviewed on ESPHome upgrades.

The SPI data rate is a substitution, so a conservative fallback does not require editing tracked files:

```sh
esphome -s display_data_rate 10MHz run firmware/orbdeck-test.yaml --device DEVICE_IP
```

Once 20 MHz is confirmed, test 40 MHz using the same substitution with 40MHz. Compare the Full Redraw Duration sensor after pressing Redraw Test Pattern. The duration includes drawing and SPI transfer, not just wire time. Inspect Free Internal Heap, Minimum Free Internal Heap, Largest Free Internal Block, WiFi Signal and Uptime after the device has connected; these are diagnostic entities in Home Assistant and in the ESPHome logs. Heap sensors update every 30 seconds.

## Acceptance criteria

- Cold boot and reset: all five screens show colors (red, green, blue, amber, purple) and 1–5 white dots respectively; no blank panel or duplicated pattern.
- Test redraw from Home Assistant and confirm all panels remain independent.
- Three physical buttons report correct states/labels; note inverted installation if applicable.
- Logs show no display allocation errors, boot loops or watchdog resets; record free internal heap and Wi-Fi/HA connectivity.
- Disconnect HA and Wi-Fi and verify device does not reboot repeatedly. Reconnect and verify control resumes.
- Only after a successful USB install test the authenticated OTA path.
- Record ESPHome version, board, detected flash size, logs and observed display orientation. No real secrets in issues.
