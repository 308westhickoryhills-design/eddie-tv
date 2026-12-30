"""Wireless ADB is simulated here. No live device settings are changed."""

import shlex
import time
from transport import link


class Box:
    def __init__(self):
        self.before = "org.reader/.Reader:org.audio/org.audio.Listen"
        self.value = self.before
        self.log = []
        self.policy = "ACCESS_RESTRICTED_SETTINGS: allow; time=+1m ago"
        self.claim = "Row: 0 verdict=ETV_SHORTCUT_ONCE"
        self.user = "0"
        self.changed = False
        self.no_write = False
        self.truncated = False

    def shell(self, command, **kwargs):
        self.log.append(command)
        if command == link.GET_LIST:
            if self.truncated:
                return ""
            if self.changed and self.log.count(link.GET_LIST) > 1:
                return "services=another/.Service"
            return "services=" + self.value
        if command == link.CHECK_POLICY:
            return self.policy
        if command == link.CLAIM_SHORTCUT:
            token = self.claim
            self.claim = "Row: 0 verdict=NO_APPROVAL"
            return token
        if command in [
            link.CLAIM_SHORTCUT + "_policy",
            link.CLAIM_SHORTCUT + "_listed",
        ]:
            return "Row: 0 verdict=ETV_NOTED"
        if command == "am get-current-user":
            return self.user
        if command.startswith(link.SET_LIST):
            if not self.no_write:
                self.value = shlex.split(command)[-1]
            return ""
        raise AssertionError(command)

    def check(self, expiration=12):
        return link.ensure_accessibility(self, time.monotonic() + expiration)

    def writes(self):
        return sum(cmd.startswith(link.SET_LIST) for cmd in self.log)


for existing in ("null", "", Box().before, "com.read/.Outer$Inner"):
    box = Box()
    box.value = existing
    assert "Restored" in box.check()
    assert (
        box.value
        == ("" if existing in ("null", "") else existing + ":") + link.SHORTCUT
    )
    assert "Listed" in box.check()
    assert box.writes() == 1
for name, value in [
    ("policy", "ACCESS_RESTRICTED_SETTINGS: deny; rejectTime=+7m"),
    ("policy", "No operations."),
    ("user", "10"),
    ("claim", "Row: 0 verdict=ETV_RESTART_ONCE"),
    ("claim", "Row: 0 verdict=NO_APPROVAL"),
    ("changed", True),
    ("truncated", True),
    ("value", "org.test/.Service;reboot"),
    ("value", link.SHORT),
    ("value", link.SHORTCUT),
]:
    box = Box()
    setattr(box, name, value)
    box.check()
    assert box.writes() == 0
    if name == "policy":
        assert link.CLAIM_SHORTCUT + "_policy" in box.log
box = Box()
assert "expired" in box.check(-1) and not box.writes()
box.no_write = True
assert "Unverified" in box.check()
assert "Repair once" in box.check() and box.writes() == 1
print(
    "PASS existing services, one-use restore, missing approval, blocked and expired requests, concurrent changes, readback, invalid output"
)
