# Pair Eddie TV with Home Assistant

See [0.14.0 room setup](rooms.md) for Agent installation, MQTT routing and second-room setup.

## Before you start

Back up your current setup. If you used the old Eddie TV MQTT restart or controls automations, disable them before enabling direct ADB. Leave the original Bluetooth remote paired. Keep Android TV Remote paired for navigation. Wake the box and enable **Developer options → Wireless debugging** on a trusted private LAN. Note the IP and connect port on the main screen.

[Install with HACS](../README.md) or copy only `custom_components/eddie_tv` into the Home Assistant custom_components directory and restart. Use one installation method going forward. Keep your existing room entry when updating. For a programmable node, install [the wake package](../esphome/README.md) once.

## Connect a room

1. Go to **Settings → Devices & services → Add integration → Eddie TV**. For an existing room use **Configure**. Choose the Android TV Remote and optionally the ESPHome wake button belonging to the same room. Select the matching MQTT uptime sensor if available. Leave ADB media player and wake script empty for direct control.
2. For a new pairing, open **Pair device with pairing code** and keep it open. For a paired box, stay on the main Wireless debugging screen. Enable **Use direct ADB and search for an Android TV device** in Eddie TV and submit. Discovery looks for Android wireless debugging advertisements. Other Android devices may appear. Match the IP and temporary pairing port on your TV.
3. Select the box or **Search again**. If multicast is blocked choose manual entry. Enable ESP32 programming only if the correct **Eddie wake target** was found. For existing static firmware leave it off.
4. Eddie checks the saved pairing automatically when programming wake for the same room and IP. If a form appears, verify the connect port from the main screen. Leave both temporary fields blank to reuse the key. Only enter a temporary pairing port and six-digit code for a new pairing. For upgrades from 0.11.1, use **Configure** once to associate your existing key with the chosen address. If the pairing was deleted on the TV, use a fresh code.
5. Confirm the verified box and target. If several Bluetooth remotes are bonded, match the address suffix. The ESP32 restarts after an assignment change. Allow up to 45 seconds. If confirmation fails, check that the selected ESP32 is online and retry. An interrupted setup can leave a pairing on Android or a saved assignment on the ESP32.
6. Refresh the dashboard. Add a **Manual card** using the room connection sensor from the integration. Replace the example entity ID if different.

```yaml
type: custom:eddie-tv-room
entity: sensor.eddie_tv_media_room_connection
```

## Recover an existing room

1. Wake the device with the original remote. Check that **Developer options → Wireless debugging** is on and the TV is connected to your trusted home network. Check the current **IP address & Port**. The port may change after Wireless debugging restarts.
2. Run **Connection & diagnostics → ADB check** on the Eddie TV card. If the IP changed or the check fails, open **Configure** on the existing room. Match the current IP. A saved room can still appear when discovery misses it. Use manual entry for a new address if needed.
3. If **EddieTV@HomeAssistant** is still paired, retry with the current connect port and leave both temporary fields blank. Keep the existing room and physical remote. If Eddie is missing from the Android paired devices list, use a new pairing code. A serial mismatch requires checking which box you selected.
4. Once Eddie verifies the box, check the selected ESP32 and remote suffix before confirming. If the Bluetooth read fails, check the box’s Bluetooth and paired remote. A programmed node retains its assignment when ADB is offline.

## Check operation

Try navigation and the dashboard ADB check while the box is awake. Put it in standby and test one wake press. Check the display, remote and Android TV Remote status. Verify HDMI-CEC if only the box wakes. A green ESP32 assignment check cannot confirm the physical wake. A restart interrupts playback.

Android 0.13.0 routes controls by the selected Agent uptime sensor. Android 0.11.1 uses the fixed eddie_tv/media_room MQTT topics. The first direct room subscribes. Additional rooms can use wake, navigation and direct admin actions independently. Removing the first room does not automatically promote another. Use Configure on the intended primary room.

## How it works

Short-lived TLS sessions check the last verified port first. When needed Eddie looks for wireless debugging connect advertisements for the pinned IP and tries the configured fallback. If multicast is filtered, update the port manually in Configure. A remote-on transition schedules a check after four seconds. While awake, checks run every five minutes with failed checks retried after 8, 25, 60 and then 180 seconds. No scheduled probes during standby. A manual check or a TV request can still trigger a connection attempt. No background action wakes the room or reboots it.

Admin actions are **eddie_tv.check**, **eddie_tv.ensure_accessibility** and **eddie_tv.restart**. Restart requires an awake room and explicit confirmation. The three MQTT requests only ask Eddie to retrieve an unexpired local approval from the Android app. Retained requests and unexpected payloads are ignored. No arbitrary shell commands are accepted. The four approved apps remain PatchWall, Gallery, Play Games and Instagram. The app can disable a package for user 0 or restore its earlier enabled setting. Eddie never automatically repeats a command after an uncertain result.

Use a trusted LAN and protect Home Assistant backups. The client key, last successful port and device serial are saved under **/config/.storage/eddie_tv/** with private file permissions. The pairing code is not saved by Eddie. The wireless ADB library uses Android's client authorization and a self-signed server certificate. Device metadata checks help prevent mistakes when selecting a box. They cannot authenticate a network peer. Keep wireless debugging local. Never expose it to the internet.

## Stop or undo

Turn off direct ADB in the room settings to keep the remote and BLE wake without ADB. To revoke the key, forget EddieTV@HomeAssistant in Wireless debugging. Removing the Eddie TV room entry also deletes its local pairing file. Reverting to a previous ADB integration would require its own fresh pairing. Leave the Android launcher installed while it is the active Home app.

## Validation

Tested locally using Home Assistant Core 2026.12.3 and Python 3.14 with simulated devices, mocked MQTT and enrollment, plus Chromium and a real TLS 1.3 client against a loopback ADB fixture. This build needs its first physical device pairing and live LAN test. Home Assistant installs the experimental adb-shell-wifi Wi-Fi extra at 0.5.0. No Python wheels or private keys are bundled.

Tests live in **tests/**. From there run **python core.py**, **python transport.py**, **python accessibility.py**, **python loopback.py** and **CHROME=/path/to/chromium python browser.py** with the Home Assistant, frontend, MQTT, ADB Wi-Fi, PyYAML, Playwright and OpenSSL dependencies available. The YAML under tests supplies synthetic card inputs for legacy regression tests. Use the root card YAML for installation.
