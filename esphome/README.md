# Eddie TV Wake • ESP32-WROOM-32

One dedicated BLE-capable ESP32 per room. The ESP32 sends the same eight-second Xiaomi wake advertisement as the static setup. Home Assistant selects the target after installation. Android TV Remote still handles the keys. The original Xiaomi remote stays bonded to the box.

## Upgrade an existing ESPHome node

1. Wake the box and keep the physical remote handy. Back up the **entire working node YAML** privately. Keep its name, friendly name, board, ESP-IDF framework, encrypted API, Wi-Fi, OTA and logger. The upgrade starts **Unassigned** unless a programmable target is already saved. The old static addresses are not transferred.
2. Replace the old Xiaomi wake block with the following top-level package. In the standalone eight-second block, remove from `external_components:` through the button's `script.execute: wake_once`. If the node has other components, remove only the Xiaomi external component, the dedicated BLE declaration, `xiaomi_ble_wake`, `wake_once` and the corresponding button. Merge into any existing `packages:` section.

```yaml
packages:
  eddie_tv: github://308westhickoryhills-design/eddie-tv/esphome/eddie-tv-wake.yaml@main
```

3. Validate and install wirelessly from Device Builder. Keep the real API key and OTA password local. The import tracks the default branch when building. Replace `main` with a full Git commit ID to pin a revision. For a local copy instead, save [eddie-tv-wake.yaml](eddie-tv-wake.yaml) as `packages/eddie-tv-wake.yaml` under your node directory and use `eddie_tv: !include packages/eddie-tv-wake.yaml`. The external BLE component is fetched separately.
4. Open the node in Home Assistant. Check for **Wake Xiaomi BLE**, **Eddie wake target** (managed by Eddie TV) and **Eddie wake status** (read-only). Existing dashboards should keep their button when the node identity and button name stay the same. Verify the button entity before assigning the room.

## Assign or move the box

1. In Home Assistant go to **Settings → Devices & services → Eddie TV → Configure** for your existing room. Confirm the **Wake Xiaomi BLE** button belongs to the correct node. Keep direct ADB enabled.
2. Select the awake Xiaomi by IP. Check the detected ESP32 target before enabling **Program ESP32 wake using the TV and its paired remote**. Select the correct paired Xiaomi remote by suffix if prompted.
3. For the same box, keep Wireless debugging on. Eddie checks the saved pairing automatically in 0.12.2. If prompted, leave both temporary fields blank and use the current connect port. For a different box, use a fresh code from that box. See [pairing instructions](../docs/Home-Assistant.md). Do not remove the physical remote.
4. Confirm. The ESP32 saves the pair together and restarts only if the target changed. Allow 45 seconds for the matching acknowledgement. Avoid pressing wake during assignment. If the ESP32 is still reconnecting, wait for the device to come online before retrying the confirmation.

## Live test and recovery

- **Unassigned** means no usable pair was loaded. Wake is blocked until configuration finishes.
- **Ready** confirms the target loaded and the radio started. Put the box into standby, let the projector shut down and finish cooling, then press power once in Eddie TV. Check the actual display and the dashboard wake history. The brief **Wake requested** state and the count show local requests since boot. They cannot confirm that the TV received a packet.
- The ten-second lockout overlaps the eight-second broadcast. The node does not automatically retry. Test the physical remote and restart the ESP32 once to confirm it comes back assigned.
- If the TV wakes alone, check HDMI-CEC. If the node reports a storage or radio error, leave the box awake and check the ESPHome logs locally. Keep logs private as some log levels include addresses.
- To roll back, restore the saved node YAML and install it wirelessly. The static firmware ignores the programmable assignment. Leave programming off in Home Assistant. A later programmable installation can recover the stored target, so verify the room before using a repurposed node.

## New room

Start with [wroom32.example.yaml](wroom32.example.yaml). Give each node a unique name and friendly name. Supply the four referenced secrets in your own ESPHome environment, using a unique API encryption key and OTA password per device. The example uses ESP-IDF on `esp32dev` and was compiled with ESPHome 2026.12.3. A first install normally uses USB. Avoid sharing the Bluetooth controller with a proxy.
