# TV shortcut recovery

## Remember approval on the room card

Home Assistant integration 0.13.1 works with the existing 0.13.0 Android Agent. Update the integration first, restart Home Assistant and refresh the card. No Agent reinstall or ESP32 flash is required. Leave the active launcher installed.

1. Wake the box. Check that the card shows ADB online and MQTT subscribed. Use your Home Assistant administrator account.
2. Open **Connection & diagnostics → TV shortcut access** on that room's card. **Check access** reads the installed version and Android restriction. **Allow & remember** asks for confirmation, allows restricted settings for the entire verified Eddie TV Agent package on user 0, and remembers that build for this pairing. This step is optional and only appropriate if you trust the Agent. The policy can affect access to sensitive Android features. The shortcut service handles remote key events.
3. On the box, turn on **Accessibility → Eddie TV shortcut** if needed. In **Cog → Home & remote**, verify **Service connected**, then turn on **Restore after updates**. This separate option lets the TV request a repair after an Agent upgrade. Press the physical TV button to check TiviMate.
4. For later Agent upgrades, install the matching integration first so it recognizes the new APK. Leave Eddie Home in focus with MQTT and direct ADB online for about 30 seconds. The Agent waits about 12 seconds before requesting repair. If a request expires, use **Check TV shortcut → Repair once** on the TV. Check **Last control** and **Remote shortcuts** on the room card.

The integration only reapplies the package approval for a strictly newer build whose SHA-256 it recognizes, after verifying the paired box, current user, restriction and a fresh one-use TV grant. It consumes eligibility before the first Android write. An MQTT message alone cannot change approval. An OS-only update, a reboot, a same-version reinstall or an unknown APK cannot automatically renew approval. If Android resets it on the same build, use the card again.

**Stop remembering** removes future approval for this pairing, even with the box asleep. Existing Android permissions stay unchanged. To turn off automatic service repair too, disable **Restore after updates** on the TV before manually disabling the shortcut. Replacing the pairing requires a new opt-in. See the optional administrator action below for returning to a saved earlier restriction.

## Check a repair

Stay on **Home & remote** after selecting **Check TV shortcut → Repair once**. A countdown runs for up to 20 seconds. **HA responded** means the controller retrieved the one-time approval. **Service connected** confirms the TV shortcut service is running. The Android app asks MQTT to refresh on connection and disconnection.

If the countdown expires, check **Last control** in the dashboard. If Android lists the service but it stays disconnected, open **Accessibility**, toggle only **Eddie TV shortcut** off and back on and check for **Service connected**. If Home Assistant cannot confirm Android approval, the active repair screen offers **App info** for Eddie TV Agent. Look for **More → Allow restricted settings** if available and review the request. Return to Accessibility and enable Eddie TV shortcut. The app cannot grant the permission itself. Keep native Home enabled throughout. Once connected, test the physical TV button and enable automatic restore if desired.

## Review restricted settings

If the device has no **Allow restricted settings** menu and the shortcut turns off immediately, update the Home Assistant integration to 0.12.1 or later and restart Home Assistant. Leave the box awake. This action is for an administrator of the paired box who trusts the installed agent.

1. In **Developer Tools → Actions**, select **Eddie TV: Review shortcut access** (`eddie_tv.shortcut_access`). Select the room's **Connection** sensor. Run **Inspect** with confirmation off. Read the result in the action response or the dashboard's **Last control** field.
2. For **allow**, go straight to Android Accessibility. For **deny** or **ignore** on a verified Eddie build, decide whether to change the restriction. **Allow** changes the Android restricted-settings policy for the entire Eddie TV Agent package on user 0. It persists until changed or reset. It does not enable the accessibility service. If you choose to proceed, select **Allow**, turn on **Confirm change** and perform the action once. Wait for a verified result.
3. On the device, open **Accessibility → Eddie TV shortcut**. Review the permission to receive remote key events. If you consent, turn it on. Check for **Service connected** in Home & remote. Test the physical TV button. On Android 0.11.1 use **Refresh MQTT** to update the card.
4. For an unknown result, an unrecognized APK or an unconfirmed change, stop and check the result before retrying. The card can remember approval for future verified upgrades as described above. The supported APK hashes are in [VERIFY.md](VERIFY.md).
5. To undo, turn off **Restore after updates** and the shortcut on the TV first. Choose **Restore prior restriction** with confirmation on in Home Assistant. This uses the restriction saved with this pairing. Removing or replacing the pairing may remove that record.

## What the TV tells you

When the shortcut is disconnected, a warning appears below Media Room after about five seconds on the home screen. Press Up from Favorites and OK on the warning. Press Up again to reach the cog. The warning does not take focus or interrupt playback. It clears when Android actually connects the service. The warning and settings route work even without Home Assistant.

- **Repair once** asks Home Assistant to restore just Eddie TV shortcut. This requires the HA integration, direct ADB, MQTT and an existing Android authorization. A one-time request expires in 20 seconds and is never retained.
- **Open Accessibility** opens Android settings. Select Eddie TV shortcut and enable it. If it is already enabled but disconnected, toggle only that service off and on. Android can still require manual approval after an update. If the warning says Android needs approval, review the app info for Eddie TV Agent and then return to Accessibility. Some firmware omits the restricted settings menu.
- **MQTT offline** means the TV cannot send a repair request. The manual settings route remains available. If the request times out, check the ADB status and last control in the HA card.
- **Restore after updates** waits for the launcher to be in focus for about 12 seconds and MQTT to be available. It sends at most one automatic request per newer Android app build if the service remains disconnected. Ordinary boots, a same-version reinstall, a manual switch-off on the current build and Home Assistant updates do not trigger automatic restoration. If Android rejects the change, the warning stays visible.

## Command and scope

Agent 0.13.0 publishes a fixed request on `eddie_tv/<id>/shortcut_request`. The controller verifies the paired device for that room and foreground user 0, checks the existing list and Android policy, and requires a fresh single-use grant from the app before writing. It adds only home.eddie.tv.pilot/.Shortcut, preserves the other entries and reads the list again. It stops if the list changes before the final check. The repair never toggles the global accessibility switch. Only the verified upgrade case described above can renew restricted-settings approval automatically. The Android service connection is the final confirmation. Remote shortcuts on the HA dashboard follow the existing MQTT diagnostic updates, which can lag by a minute.

The room card supplies the correct Connection sensor automatically. For optional read-only inspection in Developer Tools, replace the example ID with the Connection sensor from the selected Eddie TV device.

```yaml
action: eddie_tv.shortcut_access
data:
  entity_id: sensor.eddie_tv_media_room_connection
  mode: inspect
  confirm: false
```

## Home launcher

Use an administrator account and select the correct room on the Eddie TV card. Keep the device awake, plugged in and connected to direct ADB. Keep the factory launcher installed and keep access to Wireless debugging. An Android Home role grant can coexist with a different resolved launcher.

1. Open **Connection & diagnostics → Home launcher → Check Home**. This reads Android's current Home resolution.
2. If Google TV Launcher is active, choose **Preview Eddie**. The verified Agent 0.14.0 Home activity must open on the intended TV. No launcher settings change during preview.
3. Only if Eddie works and you accept the package changes, choose **Use Eddie** within five minutes. This disables Google TV Launcher for user 0. If the listed Google setup recovery activity then takes over Home, its package is also disabled for that user. This may affect recommendations and setup recovery. Nothing is uninstalled.
4. Check the physical Home button from another app, then check again after restarting. The on-device command attempts rollback if resolution, launch or foreground verification fails. Power loss or an interrupted shell can prevent rollback.
5. Use **Restore Google** while still paired before removing the room, uninstalling Eddie, disabling its Home activity or changing launchers. If the dashboard loses contact, reconnect ADB. For manual recovery on the affected device only, use an authorized ADB shell to run the following commands. Only re-enable setup recovery if it had been disabled by this operation.

```sh
pm enable --user 0 com.google.android.apps.tv.launcherx
# Only when the switch disabled setup recovery
pm enable --user 0 com.google.android.tungsten.setupwraith
cmd package set-home-activity --user 0 com.google.android.apps.tv.launcherx/.home.HomeActivity
am start --user 0 -a android.intent.action.MAIN -c android.intent.category.HOME
```
