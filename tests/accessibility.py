"""Wireless ADB is simulated here. No live device settings are changed."""

import json
from pathlib import Path
import tempfile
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
    if name == "policy" and "deny" in value:
        assert link.CLAIM_SHORTCUT + "_policy" in box.log
box = Box()
assert "expired" in box.check(-1) and not box.writes()
box.no_write = True
assert "Unverified" in box.check()
assert "Repair once" in box.check() and box.writes() == 1
print(
    "PASS existing services, one-use restore, missing approval, blocked and expired requests, concurrent changes, readback, invalid output"
)

# The administrator reviews the package gate before opting in.


class Review:
    def __init__(self):
        self.mode = "deny"
        self.user = "0"
        self.apk = next(iter(link.APK_VERSIONS))
        self.writes = []
        self.fail = False
        self.keep = False

    def shell(self, cmd, **kw):
        if cmd == link.CHECK_POLICY:
            return "ACCESS_RESTRICTED_SETTINGS: " + self.mode + "; rejectTime=+7m"
        if cmd == link.APK_DIGEST:
            return self.apk + "  -"
        if cmd == "am get-current-user":
            return self.user
        for new, expected in link.POLICY_COMMANDS.items():
            if cmd == expected:
                self.writes.append(new)
                if self.fail:
                    raise TimeoutError
                if not self.keep:
                    self.mode = new
                return ""
        raise AssertionError(cmd)


with tempfile.TemporaryDirectory() as folder:
    path = Path(folder) / "box"

    def review(box, op="allow", seconds=14):
        record = json.loads(path.read_text()) if path.exists() else {}
        return link.shortcut_access(
            box, "shortcut_" + op, time.monotonic() + seconds, path, record
        )

    for bad in (
        "",
        "No operations.",
        "Uid mode: allow\nACCESS_RESTRICTED_SETTINGS: deny",
        "ACCESS_RESTRICTED_SETTINGS: unknown",
        "Denied",
    ):
        assert link.policy_mode(bad) == "unknown"
    for key, value in [
        ("apk", "ab" * 32),
        ("user", "10"),
        ("mode", "default"),
        ("mode", "allow"),
    ]:
        b = Review()
        setattr(b, key, value)
        review(b)
        assert not b.writes
    for denied in ("deny", "ignore"):
        b = Review()
        b.mode = denied
        assert denied in review(b, "inspect") and not b.writes
        assert "expired" in review(b, seconds=-2) and not b.writes
        assert "allowed" in review(b)
        assert "Already" in review(b) and b.writes == ["allow"]
        assert json.loads(path.read_text())["shortcut_previous"] == denied
        assert "Restored" in review(b, "restore") and b.writes == ["allow", denied]
        assert "No saved" in review(b, "restore") and len(b.writes) == 2
    for key in ("fail", "keep"):
        b = Review()
        setattr(b, key, True)
        assert "unconfirmed" in review(b) and len(b.writes) == 1
print(
    "PASS inspect, user, APK, deny/ignore, confirmation readback, restore, expiry and no replay"
)


class UpdatedBox(Box):
    def __init__(self):
        super().__init__()
        self.digest = link.AGENT_DIGEST
        self.policy = "ACCESS_RESTRICTED_SETTINGS: deny"
        self.timeout = False
        self.changed_apk = False
        self.reads = 0

    def shell(self, command, **kwargs):
        if command == link.APK_DIGEST:
            self.reads += 1
            return (
                "other" if self.changed_apk and self.reads > 1 else self.digest + "  -"
            )
        if command == link.POLICY_COMMANDS["allow"]:
            self.log.append(command)
            if self.timeout:
                raise TimeoutError
            self.policy = "ACCESS_RESTRICTED_SETTINGS: allow"
            return ""
        return super().shell(command, **kwargs)

    def approvals(self):
        return self.log.count(link.POLICY_COMMANDS["allow"])


with tempfile.TemporaryDirectory() as folder:
    path = Path(folder) / "box"
    older = next(d for d, v in link.APK_VERSIONS.items() if v == "0.11.2")

    def reset(digest=older):
        link.store(path, dict(serial="fixture", shortcut_updates=digest))

    def repair(box, seconds=14):
        return link.ensure_accessibility(
            box, time.monotonic() + seconds, path, json.loads(path.read_text())
        )

    for mode in ("deny", "allow"):
        link.store(path, {"serial": "fixture"})
        tv = UpdatedBox()
        tv.policy = "ACCESS_RESTRICTED_SETTINGS: " + mode
        tv.digest = older
        assert not link.shortcut_updates(path)
        assert "approval on" in review(tv, "remember")
        assert tv.approvals() == int(mode == "deny") and link.shortcut_updates(path)
        assert not tv.writes()
        link.forget_updates(path)
        assert not link.shortcut_updates(path)
        tv = UpdatedBox()
        assert "Restricted" in repair(tv) and not tv.approvals()

    for field, value in [
        ("digest", "alien"),
        ("digest", older),
        ("changed_apk", True),
        ("changed", True),
        ("user", "10"),
        ("claim", "Row: 0 verdict=NO_APPROVAL"),
        ("policy", "No operations."),
    ]:
        reset()
        tv = UpdatedBox()
        setattr(tv, field, value)
        repair(tv)
        assert not tv.approvals() and not tv.writes(), field
    reset(link.AGENT_DIGEST)
    tv = UpdatedBox()
    tv.digest = older
    assert "Restricted" in repair(tv) and not tv.approvals()
    reset()
    tv = UpdatedBox()
    assert "expired" in repair(tv, -1) and not tv.approvals()
    for mode in ("deny", "ignore", "allow"):
        reset()
        tv = UpdatedBox()
        tv.policy = "ACCESS_RESTRICTED_SETTINGS: " + mode
        assert "Restored" in repair(tv)
        assert tv.approvals() == int(mode != "allow")
        assert tv.value == tv.before + ":" + link.SHORTCUT
        assert json.loads(path.read_text())["shortcut_updates"] == link.AGENT_DIGEST
        same = UpdatedBox()
        assert (
            "Restricted" in repair(same) and not same.approvals() and not same.writes()
        )
    reset()
    tv = UpdatedBox()
    tv.timeout = True
    assert "unconfirmed" in repair(tv) and tv.approvals() == 1 and not tv.writes()
    same = UpdatedBox()
    assert "Restricted" in repair(same) and not same.approvals()
    reset()
    tv = UpdatedBox()
    tv.value = link.SHORT
    assert "Approval restored" in repair(tv) and tv.approvals() == 1 and not tv.writes()
    print(
        "PASS room opt-in, strict upgrade, local grant, policy reset, opt-out, unknown and stale builds, races and replay"
    )
