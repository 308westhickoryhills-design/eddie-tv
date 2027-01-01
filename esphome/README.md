# Shared ESP32 wake

Use one package per WROOM-32. Back up the node YAML first. Keep the existing node name, encrypted API, OTA, Wi-Fi and ESP-IDF configuration. Replace the previous package import with this one for three buttons.

```yaml
packages:
  eddie_tv: github://308westhickoryhills-design/eddie-tv/esphome/eddie-tv-wake-3.yaml@main
```

Install wirelessly. In each Eddie TV room, select **Configure** and choose **Wake device 1**, **2** or **3**. Slot 1 uses the previous programmable storage key. Check that the room still points to the correct button after the rename. Reassign static configurations. Only enable programming for the intended slot. Check the target number before confirming. Slot 1 has no suffix on the target text entity.

Changing active devices restarts the ESP32 once to load a different Bluetooth identity. Wait for the node to return before using another button. Requests during restart or a broadcast can be missed. The radio uses the original vendor-specific advertising format for all three slots. A successful setup confirms the address assignment only. Chromecast HD reception is unverified. Test nearby first and keep the original remote available. To use network wake, clear the room’s button and wake script.

## Single-device option

## Upgrade an existing ESPHome node

1. Wake the box and keep the physical remote handy. Back up the **entire working node YAML** privately. Keep its name, friendly name, board, ESP-IDF framework, encrypted API, Wi-Fi, OTA and logger. The upgrade starts **Unassigned** unless a programmable target is already saved. The old static addresses are not transferred.
2. Replace the old BLE wake block with the following top-level package. In the standalone eight-second block, remove from `external_components:` through the button's `script.execute: wake_once`. If the node has other components, remove only the device external component, the dedicated BLE declaration, `xiaomi_ble_wake`, `wake_once` and the corresponding button. Merge into any existing `packages:` section.

```yaml
packages:
  eddie_tv: github://308westhickoryhills-design/eddie-tv/esphome/eddie-tv-wake.yaml@main
```

3. Validate and install wirelessly from Device Builder. Keep the real API key and OTA password local. The import tracks the default branch when building. Replace `main` with a full Git commit ID to pin a revision. For a local copy instead, save [eddie-tv-wake.yaml](eddie-tv-wake.yaml) as `packages/eddie-tv-wake.yaml` under your node directory and use `eddie_tv: !include packages/eddie-tv-wake.yaml`. The external BLE component is fetched separately.
4. Open the node in Home Assistant. Check for **Wake device 1**, **Eddie wake target** (managed by Eddie TV) and **Eddie wake status** (read-only). Reselect the renamed button in room settings and any automations. Verify the button entity before assigning the room.

## Assign or move the box

1. In Home Assistant go to **Settings → Devices & services → Eddie TV → Configure** for your existing room. Confirm the **Wake device 1** button belongs to the correct node. Keep direct ADB enabled.
2. Select the awake device by IP. Check the detected ESP32 target before enabling **Program ESP32 wake using the TV and its paired remote**. Select the correct paired Bluetooth remote by suffix if prompted.
3. For the same box, keep Wireless debugging on. Eddie checks the saved pairing automatically in 0.12.2. If prompted, leave both temporary fields blank and use the current connect port. For a different box, use a fresh code from that box. See [pairing instructions](../docs/Home-Assistant.md). Do not remove the physical remote.
4. Confirm. The ESP32 saves the pair together and restarts only if the target changed. Allow 45 seconds for the matching acknowledgement. Avoid pressing wake during assignment. If the ESP32 is still reconnecting, wait for the device to come online before retrying the confirmation.

## Live test and recovery

- **Unassigned** means no usable pair was loaded. Wake is blocked until configuration finishes.
- **Ready** confirms the target loaded and the radio started. Put the box into standby, wait for the display to enter standby, then press power once in Eddie TV. Check the actual display and the dashboard wake history. The brief **Wake requested** state and the count show local requests since boot. They cannot confirm that the TV received a packet.
- The ten-second lockout overlaps the eight-second broadcast. The node does not automatically retry. Test the physical remote and restart the ESP32 once to confirm it comes back assigned.
- If the TV wakes alone, check HDMI-CEC. If the node reports a storage or radio error, leave the box awake and check the ESPHome logs locally. Keep logs private as some log levels include addresses.
- To roll back, restore the saved node YAML and install it wirelessly. The static firmware ignores the programmable assignment. Leave programming off in Home Assistant. A later programmable installation can recover the stored target, so verify the room before using a repurposed node.

## New room

Start with [wroom32.example.yaml](wroom32.example.yaml). Give each node a unique name and friendly name. Supply the four referenced secrets in your own ESPHome environment, using a unique API encryption key and OTA password per device. The example uses ESP-IDF on `esp32dev` and was compiled with ESPHome 2026.12.3. A first install normally uses USB. Avoid sharing the Bluetooth controller with a proxy.
