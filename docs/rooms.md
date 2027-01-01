# Eddie TV 0.14.0 · Room setup

Direct ADB checks Android TV support during new pairing and pins the model, device code and serial for Android user 0. Keep the original remote paired. Each room uses its own Android TV Remote and Agent uptime sensor. ESP32 wake is optional.

## Prepare the Android installer

Save the signed **Eddie-TV-0.14.0.apk** in the root of the Home Assistant configuration directory alongside configuration.yaml. On Home Assistant OS this is typically `/config/Eddie-TV-0.14.0.apk`. Keep it outside the public www folder. One copy serves all rooms. The integration checks the [pinned digest](VERIFY.md) and refuses any other file. The same APK can be sideloaded directly. Never publish a signing key.

For TV button recovery with integration 0.13.1 or later, follow [the per-room approval steps](installation.md#remember-approval-on-the-room-card). The Android Agent version remains 0.14.0.

## Upgrade the first room

1. Back up Home Assistant and the ESPHome node YAML. Update Eddie TV through HACS and restart Home Assistant. Reload the dashboard. Verify v0.14.0 or later on the card. Keep your existing integration entry and card.
2. With the box awake, run **ADB check**. If it fails, check the main Wireless debugging switch and current port. See [connection recovery](Home-Assistant.md#recover-an-existing-room). Verify that **Eddie TV uptime via MQTT** in the room settings belongs to this box before installing the new Agent.
3. As an administrator, open **Connection & diagnostics → Install Agent 0.14.0** and confirm the room. The same action is available under **Developer Tools → Actions → Eddie TV → Install or update Android Agent**. Select the room Connection sensor and confirm. The action uses a fixed APK and verifies SHA-256 before and after transfer and after installation. Android verifies its signature. The launcher can restart during installation. If interrupted, inspect the version before retrying. Never uninstall an active launcher.
4. Open Eddie TV on the box. Check **Device controls** for the MQTT ID and debugging state. Check MQTT setup, enable start on boot if desired, and check **Home & remote**. Press the physical TV key and Home. Check the card for Agent 0.14.0 and **Remote shortcuts**. Test the connection from Device controls before trying any reboot.
5. For radio diagnostics, rebuild the [ESPHome package](../esphome/README.md) from this revision and install it to this room's existing node. Keep the same node identity, secrets and flash contents. Existing programmable targets are preserved. Verify **Ready**. Test one wake after normal standby. Verify the display separately.

## Add another box

1. Set up Android TV Remote for this device. Enable Wireless debugging on the new box on a trusted network. Leave the factory launcher installed.
2. Add another Eddie TV entry with a different room name. Pick the new remote. Leave wake blank for network control or choose an unused button. Leave the MQTT uptime field empty until the new Agent is running. Enable direct ADB. Match the new box IP, pair and confirm the model. Only program the ESP target if testing Bluetooth. Check [pairing instructions](Home-Assistant.md).
3. Add a new Eddie TV room card using the new Connection sensor. Run **ADB check** and install Agent as above. Open the Agent and connect it to your MQTT broker. Use separate credentials for each room. Allow each box to publish its own state, availability, discovery and approval requests and subscribe to its refresh and Home Assistant birth topics.
4. Find the MQTT sensor whose unique ID is `eddie_<12-digit hex MQTT ID>_uptime`. Match the device to the ID on the box. Select this uptime sensor in **Eddie TV → Configure**. Reuse the existing pairing. Leave ESP programming off if already assigned. No extra ADB integration or MQTT control automation is required.
5. Run the connection test on the new box. Only that room's Last control should change. Check navigation, BLE wake, app launches, MQTT refresh and the physical remote before changing the default launcher. Keep a working fallback until you verify Home after a reboot.

## What the diagnostics mean

- Each 0.14.0 Agent publishes requests under `eddie_tv/<id>/`. Only the primary room also listens to the old Media Room topics for migration. Older Agents cannot independently route approval requests in a second room. The protocol still requires a current local approval for device changes.
- While Android TV Remote is on, Eddie checks ADB periodically and retries failed probes with port discovery. If Android disables Wireless debugging, an authorized user must switch it back on. The Agent reports **Unknown** when Android blocks reading the setting. ADB cannot restore its own disabled listener.
- MQTT reconnects count successful reconnections during the Agent transport's lifetime. Last MQTT error is the latest observed reason code or exception type. A network loss, standby or a broker restart can produce similar symptoms. Compare timestamps with the broker log. Historical counts cannot establish a cause.
- Every 30 seconds the integration checks room health. Persistent Home Assistant notifications appear after an issue lasts at least 90 seconds. ADB requires three failed operations first. TV-side alerts are suppressed during standby. A recovery clears the alert. Notifications are in Home Assistant, with no phone automation required.
- ESP32 Wi-Fi is the node's Wi-Fi RSSI. BLE starts are successful radio advertising-start events during a wake script since boot. An unconfirmed broadcast lacks a positive start event. The TV does not acknowledge these advertisements. Wake history measures Home Assistant requests and remote reconnection, independently of BLE starts.
