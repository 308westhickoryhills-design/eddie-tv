"""Fixed Android TV Home operations on an already verified user-0 connection."""

import time

from . import link

GOOGLE = "com.google.android.apps.tv.launcherx"
RECOVERY = "com.google.android.tungsten.setupwraith"
STOCK = GOOGLE + "/.home.HomeActivity"
FALLBACK = RECOVERY + "/.RecoveryActivity"
EDDIE = "home.eddie.tv.pilot/.Home"
INTENT = "-a android.intent.action.MAIN -c android.intent.category.HOME"
RESOLVE = "cmd package resolve-activity --brief --user 0 " + INTENT
OPTIONS = "cmd package query-activities --brief --user 0 " + INTENT
START = "am start -W --user 0 " + INTENT


def resolved(client):
    return link.run(client, RESOLVE).splitlines()[-1:]


def launch(client, explicit=False):
    output = link.run(client, START + (" -n " + EDDIE if explicit else ""))
    lines = {line.strip() for line in output.splitlines()}
    return "Status: ok" in lines and "Activity: " + EDDIE in lines


def restore_script(recovery, rollback=False):
    steps = [f"pm enable --user 0 {GOOGLE} || exit 1"]
    if rollback:
        steps.append(
            f'if [ "$changed" = yes ]; then pm enable --user 0 {RECOVERY} || exit 1; fi'
        )
    elif recovery:
        steps.append(f"pm enable --user 0 {RECOVERY} || exit 1")
    steps.extend(
        [
            "cmd package set-home-activity --user 0 " + STOCK,
            START,
            'test "$(current)" = "' + STOCK + '" && echo GOOGLE_RESTORED',
        ]
    )
    return "\n".join(steps)


def script(apply, recovery):
    # Run rollback on the device, even if the HA process stops waiting for ADB.
    code = f"""current() {{ {RESOLVE} | tail -n 1; }}
[ "$(am get-current-user)" = 0 ] || exit 1
"""
    if not apply:
        return code + restore_script(recovery)
    # Never disable setup recovery unless it actually takes over Home.
    return (
        code
        + f"""
[ "$(current)" = "{STOCK}" ] || exit 1
rollback() {{
  trap - EXIT HUP INT TERM
  {restore_script(recovery, rollback=True)}
}}
changed=no
trap 'rollback' EXIT
trap 'exit 1' HUP INT TERM
pm disable-user --user 0 {GOOGLE} || exit 1
if [ "$(current)" = "{FALLBACK}" ] && [ "{int(recovery)}" = 1 ]; then
  changed=yes
  pm disable-user --user 0 {RECOVERY} || exit 1
fi
[ "$(current)" = "{EDDIE}" ] || exit 1
result=$({START}) || exit 1
echo "$result" | grep -Fx 'Status: ok' >/dev/null || exit 1
echo "$result" | grep -Fx 'Activity: {EDDIE}' >/dev/null || exit 1
sleep 1
[ "$(current)" = "{EDDIE}" ] || exit 1
dumpsys activity activities | grep -E '(mResumedActivity|topResumedActivity).*home[.]eddie[.]tv[.]pilot/[.]Home ' >/dev/null || exit 1
trap - EXIT HUP INT TERM
echo EDDIE_ACTIVE_$changed
"""
    )


def change(client, mode, expires, path, record):
    if mode == "inspect":
        return "Resolved Home · " + next(iter(resolved(client)), "Unknown")
    if mode not in ("preview", "apply", "restore"):
        raise link.Refused("Unknown Home action")
    if mode == "restore":
        if "home_backup" not in record:
            return "No Google TV change saved for this pairing."
        recovery = record["home_backup"] is True
    else:
        current = resolved(client)
        if current == [EDDIE]:
            return "Eddie already resolves as Home."
        if current != [STOCK]:
            return "Unrecognized Home. No launcher settings changed."
        choices = {v.strip() for v in link.run(client, OPTIONS).splitlines()}
        if not {STOCK, EDDIE} <= choices:
            return "Enable Eddie Home in Home & remote, then preview again."
        if (
            link.run(client, "settings get secure user_setup_complete") != "1"
            or link.run(client, "settings get global device_provisioned") != "1"
        ):
            return "Finish Android setup before switching Home."
        if link.run(client, link.APK_DIGEST).split()[:1] != [link.AGENT_DIGEST]:
            return "Install the verified Eddie TV Agent 0.14.0 before changing Home."
        recovery = FALLBACK in choices
        if mode == "preview":
            if not launch(client, True):
                return "Eddie preview failed. No launcher settings changed."
            record["home_preview"] = [time.time(), recovery, link.AGENT_DIGEST]
            link.store(path, record)
            return "Preview opened. Check Eddie on the TV before choosing Use Eddie within 5 minutes."
        preview = record.pop("home_preview", [])
        if (
            not preview
            or preview[1:] != [recovery, link.AGENT_DIGEST]
            or not 0 <= time.time() - preview[0] <= 300
        ):
            return "Run Preview Eddie again. No launcher settings changed."
        if time.monotonic() >= expires or not launch(client, True):
            return "Preview expired or failed. No launcher settings changed."
        record["home_backup"] = recovery
        link.store(path, record)
    if time.monotonic() >= expires:
        return "Request expired. Check Home before trying again."
    try:
        result = (
            client.shell(
                script(mode == "apply", recovery),
                transport_timeout_s=8,
                read_timeout_s=22,
                timeout_s=25,
            )
            .strip()
            .splitlines()
        )
    except Exception:  # noqa: BLE001 - never replay a launcher change
        return "Home change unconfirmed. Check Home and use Restore Google if needed."
    if "GOOGLE_RESTORED" in result:
        record.pop("home_backup", None)
        record.pop("home_preview", None)
        link.store(path, record)
        return (
            "Google TV restored."
            if mode == "restore"
            else "Eddie could not take Home. Google TV restored."
        )
    if mode == "apply" and result[-1:] in (["EDDIE_ACTIVE_yes"], ["EDDIE_ACTIVE_no"]):
        record["home_backup"] = result[-1] == "EDDIE_ACTIVE_yes"
        link.store(path, record)
        return "Eddie is Home. Test the physical Home button now."
    return "Home unverified. Check Home and use Restore Google if needed."
