# Eddie TV

**0.15.0** enlarges launcher artwork and labels in Favorites and All Apps. Update Home Assistant first, restart, then place the signed Eddie-TV-0.15.0.apk in /config/ and choose Install Agent on each room card.

**Home Assistant 0.14.5** chooses wake by Android TV Remote state. When off, the power button sends one network wake even with a Bluetooth button assigned. When unavailable, it uses the assigned ESP32 button or an explicit wake script. Unknown or missing remote states wait for a valid reading. A slow network request never triggers Bluetooth. No firmware changes required.

**Home Assistant 0.14.4** checks Home resolution and both Google package states separately. During a switch it waits for Android to settle and asks the signed Agent to verify focus and layout. Rollback messages now identify the failed check.

**Home Assistant 0.14.3** adds [Home launcher controls](docs/installation.md#home-launcher) for paired Android TV devices with the signed 0.14.0 Agent. Preview on the selected TV before changing its launcher.

**Home Assistant 0.14.2** uses your custom Eddie TV device name in the room selector and on the assigned ESPHome wake button. Without that override, it uses the Android TV Remote device or entity name, then the room title. Set a name under Settings → Devices & services → Devices. Labels follow later renames. A custom wake button name takes precedence until you clear it. Entity IDs and Bluetooth assignments stay unchanged. If an old button is missing after a firmware upgrade, select the matching slot in Eddie TV → Configure once.

**Home Assistant 0.14.1** adds a room dropdown to the remote. Choose a default room in the editor, then switch between enrolled rooms from the card header. Each card keeps its selection until reloaded. Switching clears pending confirmations and stops outstanding card retries. Commands already sent can still complete. No Android or ESP32 update is needed.

Local Android TV and Google TV launcher, Home Assistant remote and optional Bluetooth wake.

**0.14.0** adds [multi-room enrollment](docs/rooms.md) and [three wake buttons on one ESP32](esphome/README.md). Pair the Android TV Remote first. Network wake works with or without an ESPHome button. Bluetooth compatibility depends on the receiving device and requires a physical test. Administrator shortcut recovery is described in [TV shortcut access](docs/installation.md).

## Get started

1. Pair the box with Home Assistant's **Android TV Remote** integration for navigation and typing.
2. Add `https://github.com/308westhickoryhills-design/eddie-tv` to **HACS → Custom repositories** as **Integration**. Download Eddie TV and restart Home Assistant. Back up an existing manual installation before switching.
3. Install the [programmable ESP32 package](esphome/README.md) for programmable wake. You can keep a working static wake button and skip programming.
4. Follow the [pairing and dashboard guide](docs/Home-Assistant.md). The dashboard module loads with the integration. No separate ADB mDNS integration is required.
5. The existing Android **0.11.1** works. **0.11.2** adds live TV shortcut repair feedback. [Android setup](docs/installation.md) covers shortcut recovery.

HACS manages the integration and card. The ESP32 and Android app have separate installation steps. Test wake and the physical remote before deploying to another room. HDMI-CEC controls whether the connected display wakes.

## Scope

- Each room uses a separate Android TV Remote, ESP32 wake button and direct pairing. Up to three rooms can share a dedicated Bluetooth ESP32.
- Only the first direct room handles Android 0.11.x MQTT control requests. Agents 0.13.0 and later route requests by MQTT ID.
- Direct ADB is optional for normal navigation and required for automatic ESP32 assignment. It uses temporary TLS connections while the box is reachable. Keep wireless debugging on a trusted local network.
- The wake component targets a vendor-specific wake format. No root access or device owner enrollment is required.

## Development

See [development and tests](docs/development.md), [Android source](android/src), [HA integration](custom_components/eddie_tv) and [ESPHome](esphome). Keep signing keys, pairing records, local configuration, logs and backups outside Git. Redact addresses in troubleshooting reports.

Project code uses the [MIT license](LICENSE). Eclipse Paho Java 1.2.5 has [separate notices](android/Paho-about.html). The ESPHome package references [xiaomi_ble_wake](https://github.com/dckiller51/esphome-xiaomi-ble-wake).
