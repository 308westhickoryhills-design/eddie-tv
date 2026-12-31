# Eddie TV

Local launcher, dashboard remote and Bluetooth wake for the Xiaomi TV Box S (3rd Gen). Direct control currently recognizes **MiTV-AFMU0 / twilight** on Android user 0. Tested development target is Android 14.

**Home Assistant 0.13.1** adds [TV shortcut access on the room card](docs/installation.md#remember-approval-on-the-room-card). Administrators can opt in once per pairing to renew approval after verified Eddie Agent upgrades. Keep Android Agent 0.13.0 and the existing ESP32 firmware.

**0.13.0** adds room-specific MQTT requests, confirmed Agent installation, health notifications, wireless debugging status and ESP32 radio diagnostics. [Upgrade or add a second room](docs/rooms.md).

**Home Assistant 0.12.2** reuses the saved box and last working port during ESP32 setup. If setup fails, Eddie now distinguishes an ADB connection problem from a box identity mismatch or a failed Bluetooth read. [Recover an existing room](docs/Home-Assistant.md#recover-an-existing-room).

**Home Assistant 0.12.1** includes [manual shortcut access review](docs/installation.md#review-restricted-settings) for Xiaomi boxes missing the approval menu. This is optional and defaults to inspection. No Android or ESPHome upgrade is required for a box running the signed Android 0.11.1 or 0.11.2 build.

**Home Assistant 0.12.0** adds setup-time discovery and pairing. Use the same ESPHome package for each room. Choose the box during setup and Eddie will read its Bluetooth address and paired Xiaomi remote, then program the selected ESP32. The physical remote stays paired to the box.

## Get started

1. Pair the box with Home Assistant's **Android TV Remote** integration for navigation and typing.
2. Add `https://github.com/308westhickoryhills-design/eddie-tv` to **HACS → Custom repositories** as **Integration**. Download Eddie TV and restart Home Assistant. Back up an existing manual installation before switching.
3. Install the [programmable ESP32 package](esphome/README.md) for programmable wake. You can keep a working static wake button and skip programming.
4. Follow the [pairing and dashboard guide](docs/Home-Assistant.md). The dashboard module loads with the integration. No separate ADB mDNS integration is required.
5. The existing Android **0.11.1** works. **0.11.2** adds live TV shortcut repair feedback. [Android setup](docs/installation.md) covers shortcut recovery.

HACS manages the integration and card. The ESP32 and Android app have separate installation steps. Test wake and the physical remote before deploying to another room. HDMI-CEC controls whether the connected display wakes.

## Scope

- Each room uses a separate Android TV Remote, ESP32 wake button and direct pairing. Choose a dedicated ESP32 with Bluetooth for each box.
- Only the first direct room handles Android 0.11.x MQTT control requests. The Android app still uses fixed MQTT topics. Avoid multiple copies of this agent on the same broker until per-room topics are supported.
- Direct ADB is optional for normal navigation and required for automatic ESP32 assignment. It uses temporary TLS connections while the box is reachable. Keep wireless debugging on a trusted local network.
- The wake component targets compatible Xiaomi firmware. No root access or device owner enrollment is required.

## Development

See [development and tests](docs/development.md), [Android source](android/src), [HA integration](custom_components/eddie_tv) and [ESPHome](esphome). Keep signing keys, pairing records, local configuration, logs and backups outside Git. Redact addresses in troubleshooting reports.

Project code uses the [MIT license](LICENSE). Eclipse Paho Java 1.2.5 has [separate notices](android/Paho-about.html). The ESPHome package references [xiaomi_ble_wake](https://github.com/dckiller51/esphome-xiaomi-ble-wake).
