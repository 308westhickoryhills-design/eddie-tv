"""No network required. Model the Xiaomi, wireless port changes and approvals."""

import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace as Obj
from unittest.mock import Mock, patch

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "custom_components" / "eddie_tv")
)
import link


def update_tests():
    old = next(k for k, v in link.APK_VERSIONS.items() if v == "0.11.2")
    for mode in ("new", "old", "same", "unknown", "corrupt", "wrong_user", "timeout"):
        client = Mock()
        before = {"new": "", "same": link.AGENT_DIGEST, "unknown": "other"}.get(
            mode, old
        )
        client.shell.return_value = "Success"
        if mode == "timeout":
            client.shell.side_effect = TimeoutError

        def run(c, cmd, client=client, before=before, mode=mode):
            if cmd == link.APK_DIGEST:
                return link.AGENT_DIGEST if client.shell.called else before
            if cmd == "am get-current-user":
                return "10" if mode == "wrong_user" else "0"
            if cmd.startswith("sha256sum < "):
                return "bad" if mode == "corrupt" else link.AGENT_DIGEST
            assert cmd.startswith("rm -f /data/local/tmp/eddie-")
            return ""

        with (
            patch.object(link, "run", run),
            patch.object(Path, "is_file", return_value=True),
            patch.object(Path, "stat", return_value=Obj(st_size=379331)),
            patch.object(
                link.hashlib,
                "sha256",
                return_value=Obj(hexdigest=lambda: link.AGENT_DIGEST),
            ),
            patch.object(Path, "read_bytes", return_value=b"fixture"),
        ):
            try:
                assert "0.15.0" in link.install_agent(client, time.monotonic() + 60)
                assert mode in ("new", "old", "same")
            except link.Refused:
                assert mode in ("unknown", "corrupt", "wrong_user", "timeout")
        assert client.shell.call_count == int(mode in ("new", "old", "timeout"))
        if client.shell.called:
            assert client.shell.call_args.args[0].startswith("pm install -r --user 0 ")
    print("Agent install, update, digest, wrong user and no replay passed")


def check():
    update_tests()
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "keys" / "box"
        with patch.object(link, "pair") as pair:
            link.enroll(path, 33819, "012345", "10.0.0.44")
            assert pair.call_args.kwargs["port"] == 33819
            assert pair.call_args.kwargs["public_key"].endswith(
                b"EddieTV@HomeAssistant"
            )
            assert path.stat().st_mode & 0o777 == 0o600
            assert "012345" not in path.read_text()
        ports = []
        commands = []
        closes = []
        fresh = path.read_bytes()
        features = ""
        ident = "MiTV-AFMU0\ntwilight\n0\nunit-one"
        token = "ETV_APPS_TEST"

        class Box:
            def shell(self, cmd, **kw):
                commands.append(cmd)
                if cmd == "pm list features":
                    return features
                if cmd == link.IDENTIFY:
                    return ident
                if "bluetooth_manager" in cmd:
                    raise TimeoutError()
                if cmd.startswith("content query"):
                    return "Row: 0 verdict=" + token
                if cmd == "svc power reboot":
                    raise ConnectionResetError()
                return "Package new state: disabled-user"

            def close(self):
                closes.append(True)

        def connect(port, key, host):
            assert host == "10.0.0.44"
            ports.append(port)
            if port != 41234:
                raise TimeoutError()
            return Box()

        def go(action, verify=False):
            return link.operate(
                path, None, 41235, action, time.monotonic() + 12, verify
            )

        services = [
            Obj(host="10.0.0.33", port=40123),
            Obj(host="10.0.0.44", port=5555),
            Obj(host="10.0.0.44", port=41234),
        ]
        with (
            patch.object(link, "discover_connect_services", return_value=services),
            patch.object(link, "connect", connect),
        ):
            assert go("check", True)[0] == 41234
            assert ports == [41234] and commands == [link.IDENTIFY]
            assert (
                link.operate(path, 41235, 41235, "apps", time.monotonic() + 10)[1]
                == "TV approval test passed"
            )
            assert ports[-2:] == [41235, 41234]
            for i, pkg in enumerate(link.APPS):
                for name, verb in link.VERBS.items():
                    token = f"ETV_APP_{i}_{name}"
                    assert go("apps")[1] == "App state sent"
                    assert commands[-1] == f"pm {verb} --user 0 {pkg}"
            for token in (
                "ETV_APP_4_OFF",
                "ETV_APP_1_OFF;reboot",
                "NO_APPROVAL",
                "ETV_RESTART_ONCE",
            ):
                assert go("apps")[1] == "No current TV approval"
            token = "ETV_TEST_OK"
            assert go("claim")[1] == "TV approval test passed"
            token = "ETV_RESTART_ONCE"
            assert "unknown" in go("claim")[1]
            assert commands.count("svc power reboot") == 1
            try:
                go("bluetooth")
            except link.Refused as exc:
                assert exc.reason == "bluetooth_failed"
            else:
                raise AssertionError("Bluetooth timeout missed")
            total = len(commands)
            for ident, reason in (
                ("MiTV-AFMU0\ntwilight\n10\nunit-one", "user_mismatch"),
                ("MiTV-AFMU0\ntwilight\n0\nunit-two", "serial_mismatch"),
                ("wrong\ntwilight\n0\nunit-one", "model_mismatch"),
                ("MiTV-AFMU0\ntwilight\n0", "identity_read"),
            ):
                try:
                    go("restart")
                except link.Refused as exc:
                    assert exc.reason == reason
                else:
                    raise AssertionError("wrong identity accepted")
            assert commands[total:] == [link.IDENTIFY] * 4
            assert len(closes) == ports.count(41234)
            path.write_bytes(fresh)
            ident = "Chromecast HD\nsample-device\n0\nunit-new"
            try:
                go("check", True)
            except link.Refused as exc:
                assert exc.reason == "model_mismatch"
            else:
                raise AssertionError("unverified TV accepted")
            features = "feature:android.software.leanback"
            assert go("check", True)[0] == 41234
            features = ""
            assert go("check")[0] == 41234
            ident = "Chromecast HD\nchanged\n0\nunit-new"
            try:
                go("restart")
            except link.Refused as exc:
                assert exc.reason == "model_mismatch"
            else:
                raise AssertionError("changed product accepted")
        print(
            "Pair form key generation, changing ports, identity, grants, all 12 app operations, no replay and socket close passed"
        )


if __name__ == "__main__":
    check()
