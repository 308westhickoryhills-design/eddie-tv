# Programmable wake for ESP32-WROOM-32

For an existing installation, save the working node YAML first. Keep the device name, board, ESP-IDF framework, encrypted native API, Wi-Fi, OTA and logger. Keep a working physical remote handy and the TV awake during setup.

1. Copy [eddie-tv-wake.yaml](eddie-tv-wake.yaml) beside the node YAML in ESPHome Device Builder.
2. Replace the previous Xiaomi wake block or package include. Remove duplicate declarations for the BLE stack, external component, wake button and wake script. Add this to the node YAML, merging it with any existing packages.

```yaml
packages:
  eddie_tv: !include eddie-tv-wake.yaml
```

3. Install the firmware. A new node starts **Unassigned**. The previous static addresses do not transfer. Check that Home Assistant sees **Wake Xiaomi BLE** and **Eddie wake target** on the same device.
4. Follow [room setup](../docs/Home-Assistant.md). The ESP32 saves the assignment and restarts. Wait until Home Assistant confirms it. To change the TV or remote later, reconfigure the room without reflashing.

The package was compiled with ESPHome 2026.12.3 on the `esp32dev` target using ESP-IDF. It requires a dedicated BLE-capable ESP32. Avoid sharing its Bluetooth controller with a proxy. The external wake component uses the paired remote's Bluetooth address and advertises for eight seconds. Button presses during the ten-second lockout are ignored. A ready state confirms the assignment only. Test wake from standby separately.

ESPHome logs can show Bluetooth addresses. Keep logs private. If setup fails, leave the box awake, check both entities and retry. To roll back, reinstall the saved node configuration and leave wake programming off in Eddie TV.
