"""Run the actual Android shell transaction against simulated package commands."""

import subprocess
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from custom_components.eddie_tv import launcher as home
from custom_components.eddie_tv import link

fake = """
google=on
recovery=on
current_home() {
 if [ "$google" = on ]; then echo STOCK
 elif [ "$recovery" = on ]; then echo FALLBACK
 else echo EDDIE
 fi
}
cmd() { current_home; }
am() {
 if [ "$1" = get-current-user ]; then echo 0; return; fi
 echo 'Status: ok'
 echo "Activity: $(current_home)"
}
pm() {
 echo "$1 $4"
 case "$1:$4" in
 disable-user:GOOGLE) google=off;;
 enable:GOOGLE) google=on;;
 disable-user:BACKUP) recovery=off;;
 enable:BACKUP) recovery=on;;
 esac
}
sleep() { :; }
content() { echo "Row: 0 verdict=ETV_HOME_READY"; }
"""
for key in ("STOCK", "FALLBACK", "EDDIE", "GOOGLE", "BACKUP"):
    fake = fake.replace(key, getattr(home, key, home.RECOVERY))


def simulate(code, recovery=True, focused=True, extra=""):
    prefix = fake
    if not recovery:
        prefix += "\nrecovery=off\n"
    if not focused:
        prefix += "\ncontent() { echo other; }\n"
    return subprocess.run(
        ["sh", "-c", prefix + extra + code], capture_output=True, text=True, check=False
    ).stdout


assert "EDDIE_ACTIVE_no" in simulate(home.script(True, False), False)
assert "EDDIE_ACTIVE_yes" in simulate(home.script(True, True))
failed = simulate(home.script(True, True), True, False)
assert "GOOGLE_RESTORED" in failed and "ETV_FAILURE_FOCUS" in failed
delayed = simulate(
    home.script(True, True),
    extra="""
ticks=0
sleep() { ticks=$((ticks+1)); }
content() { if [ "$ticks" -ge 5 ]; then echo "Row: 0 verdict=ETV_HOME_READY"; fi; }
""",
)
assert "EDDIE_ACTIVE_yes" in delayed and delayed.count("disable-user") == 2
refused = simulate(home.script(True, True), extra="pm() { :; }\n")
assert "ETV_FAILURE_STILL_GOOGLE" in refused and "GOOGLE_RESTORED" in refused
assert "GOOGLE_RESTORED" in simulate(home.script(True, False))
assert "disable-user" not in simulate(home.script(False, True))


def shell(command, **kwargs):
    if command.startswith("current()"):
        return simulate(command)
    return {
        home.RESOLVE: home.STOCK,
        "pm list packages -d --user 0": "package:" + home.RECOVERY,
        "pm list packages -e --user 0": "package:" + home.GOOGLE,
        home.OPTIONS: f"{home.STOCK}\n{home.EDDIE}\n{home.FALLBACK}",
        link.APK_DIGEST: link.AGENT_DIGEST,
        home.START + " -n " + home.EDDIE: "Status: ok\nActivity: " + home.EDDIE,
        "settings get secure user_setup_complete": "1",
        "settings get global device_provisioned": "1",
    }[command]


with tempfile.TemporaryDirectory() as folder:
    client = Mock()
    client.shell.side_effect = shell
    record = {}

    def change(mode):
        return home.change(
            client, mode, time.monotonic() + 15, Path(folder) / "pair", record
        )

    status = change("inspect")
    assert (
        home.STOCK in status
        and "Google TV enabled" in status
        and "Setup recovery disabled" in status
    )
    assert "Preview Eddie" in change("apply")
    assert "Preview opened" in change("preview")
    record["home_preview"][0] -= 301
    assert "Preview Eddie" in change("apply")
    assert "Preview opened" in change("preview")
    assert "Eddie is Home" in change("apply")
    assert "Preview Eddie" in change("apply")
    assert "Google TV restored" in change("restore")
    assert "No Google" in change("restore")
print(
    "PASS Home preview, expiry, apply, conditional fallback, failed focus rollback, restore"
)
