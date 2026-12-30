# Android 0.11.2 · TV shortcut recovery

HA 0.12.0 works with Android 0.11.1 and 0.11.2. Keep it installed as your launcher. For independent builds, see [development](development.md). Android requires the original signing key for an in-place update. Never uninstall an active launcher without first restoring and verifying a working alternative.

1. Complete [Home Assistant setup](Home-Assistant.md) for direct control.
2. Check MQTT setup on the Xiaomi and configure the broker locally.
3. On the TV go to **Cog → Home & remote**. Check for **Service connected**. If disconnected, select **Check TV shortcut**. Once connected, select **Restore after updates → Allow after updates** to authorize one automatic repair request after each future version increase. This setting starts off. Disable it before intentionally switching off the shortcut in Android.
4. Test with the physical TV button. Expect TiviMate. Press Home to return to Eddie TV.

## Check a repair

In 0.11.2 stay on **Home & remote** after selecting **Check TV shortcut → Repair once**. A countdown runs for up to 20 seconds. **HA responded** means the controller retrieved the one-time approval. **Service connected** confirms the TV shortcut service is running. The Android app asks MQTT to refresh on connection and disconnection.

If the countdown expires, check **Last control** in the dashboard. If Android lists the service but it stays disconnected, open **Accessibility**, toggle only **Eddie TV shortcut** off and back on and check for **Service connected**. If Home Assistant cannot confirm Android approval, the active repair screen offers **App info** for Eddie TV Agent. Look for **More → Allow restricted settings** if available and review the request. Return to Accessibility and enable Eddie TV shortcut. The app cannot grant the permission itself. Keep native Home enabled throughout. Once connected, test the physical TV button and enable automatic restore if desired.

## What the TV tells you

When the shortcut is disconnected, a warning appears below Media Room after about five seconds on the home screen. Press Up from Favorites and OK on the warning. Press Up again to reach the cog. The warning does not take focus or interrupt playback. It clears when Android actually connects the service. The warning and settings route work even without Home Assistant.

- **Repair once** asks Home Assistant to restore just Eddie TV shortcut. This requires the HA integration, direct ADB, MQTT and an existing Android authorization. A one-time request expires in 20 seconds and is never retained.
- **Open Accessibility** opens Android settings. Select Eddie TV shortcut and enable it. If it is already enabled but disconnected, toggle only that service off and on. Android can still require manual approval after an update. If the warning says Android needs approval, review the app info for Eddie TV Agent and then return to Accessibility. Some firmware omits the restricted settings menu.
- **MQTT offline** means the TV cannot send a repair request. The manual settings route remains available. If the request times out, check the ADB status and last control in the HA card.
- **Restore after updates** waits for the launcher to be in focus for about 12 seconds and MQTT to be available. It sends at most one automatic request per newer Android app build if the service remains disconnected. Ordinary boots, a same-version reinstall, a manual switch-off on the current build and Home Assistant updates do not trigger automatic restoration. If Android rejects the change, the warning stays visible.

## Command and scope

The TV publishes a fixed request on eddie_tv/media_room/shortcut_request. The controller verifies the paired Media Room Xiaomi and foreground user 0, checks the existing list and Android policy, and requires a fresh single-use grant from the app before writing. It adds only home.eddie.tv.pilot/.Shortcut, preserves the other entries and reads the list again. It stops if the list changes before the final check. It never changes restricted-settings authorization or toggles the global accessibility switch. The Android service connection is the final confirmation. Remote shortcuts on the HA dashboard follow the existing MQTT diagnostic updates, which can lag by a minute.

The normal UI sends the command automatically. An HA administrator can also inspect the setting with Developer Tools → Actions in YAML mode. Without a live TV approval this cannot enable a service.

```yaml
action: eddie_tv.ensure_accessibility
data:
  entity_id: sensor.eddie_tv_media_room_connection
```
