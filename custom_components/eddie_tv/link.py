"""Short-lived wireless debugging sessions for the selected Xiaomi."""

import hashlib
import json
import logging
import os
import re
import shlex
import tempfile
import time
import uuid
from ipaddress import IPv4Address, IPv4Network
from pathlib import Path

from adb_shell_wifi.adb_device import AdbDevice
from adb_shell_wifi.auth.keygen import keygen
from adb_shell_wifi.mdns import discover_connect_services
from adb_shell_wifi.pairing import pair
from adb_shell_wifi.transport.tls_transport import TlsTransport

_LOGGER = logging.getLogger(__name__)
LAN = tuple(IPv4Network(r) for r in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))


def local_host(value):
    try:
        ip = IPv4Address(value)
        return isinstance(value, str) and any(
            ip in network
            and ip not in (network.network_address, network.broadcast_address)
            for network in LAN
        )
    except ValueError:
        return False


IDENTIFY = "getprop ro.product.model; getprop ro.product.device; am get-current-user; getprop ro.serialno"
APPS = (
    "com.mitv.tvhome.atv",
    "com.mitv.gallery",
    "com.google.android.play.games",
    "com.instagram.airwave",
)
VERBS = {"OFF": "disable-user", "ON": "enable", "DEFAULT": "default-state"}
TOPICS = {
    "eddie_tv/media_room/shortcut_request": (
        "CHECK_SHORTCUT_APPROVAL",
        "ensure_accessibility",
    ),
    "eddie_tv/media_room/apps_request": ("CHECK_APP_APPROVAL", "apps"),
    "eddie_tv/media_room/restart_request": ("CHECK_LOCAL_APPROVAL", "claim"),
}


class Refused(Exception):
    """No matching unit, missing key or unusable connection."""

    def __init__(self, message, *, reason=None):
        super().__init__(message)
        self.reason = reason


def valid_port(p):
    return type(p) is int and 1024 <= p <= 65535 and p != 5555


def store(path, record):
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as f:
        try:
            json.dump(record, f)
            f.flush()
            os.fsync(f.fileno())
            os.replace(f.name, path)
        finally:
            Path(f.name).unlink(missing_ok=True)


def enroll(path, port, code, host):
    if not local_host(host):
        raise Refused("Select a local address")
    if not valid_port(port) or not re.fullmatch("[0-9]{6}", code):
        raise Refused("Invalid pairing details")
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as folder:
        key = Path(folder) / "client"
        keygen(str(key))
        public = (
            key.with_suffix(".pub").read_bytes().split()[0] + b" EddieTV@HomeAssistant"
        )
        private = key.read_bytes()
        pair(
            host=host,
            port=port,
            pairing_code=code,
            private_key_pem=private,
            public_key=public,
            timeout_s=8,
        )
        store(path, {"key": private.decode("ascii"), "host": host})


class ShortTLS(TlsTransport):
    def tls_upgrade(self, cert_pem, key_pem, handshake_timeout_s=2.5):
        super().tls_upgrade(cert_pem, key_pem, min(2.5, handshake_timeout_s))


def connect(port, private, host):
    transport = ShortTLS(host, port)
    client = AdbDevice(transport, default_transport_timeout_s=2.5, banner=b"eddie-tv")
    try:
        ok = client.connect(
            rsa_keys=[],
            tls_priv_pem=private,
            transport_timeout_s=2.5,
            auth_timeout_s=2.5,
            read_timeout_s=3,
        )
        if not (
            ok
            and transport._is_tls
            and transport._connection.getpeercert(binary_form=True)
        ):
            raise Refused("Wireless debugging TLS required", reason="tls_failed")
        return client
    except Exception:
        client.close()
        raise


def run(client, cmd):
    return client.shell(
        cmd, transport_timeout_s=2.5, read_timeout_s=3, timeout_s=4
    ).strip()


def candidates(last, fallback, host):
    seen = set()
    if valid_port(last):
        seen.add(last)
        yield last
    try:
        services = discover_connect_services(timeout_s=1.7)
    except Exception as error:  # noqa: BLE001
        _LOGGER.debug("mDNS lookup failed (%s)", type(error).__name__)
        services = []
    ports = [s.port for s in services if s.host == host and valid_port(s.port)]
    for port in [*ports[:3], fallback]:
        if valid_port(port) and port not in seen:
            seen.add(port)
            yield port


SHORTCUT = "home.eddie.tv.pilot/home.eddie.tv.pilot.Shortcut"
SHORT = "home.eddie.tv.pilot/.Shortcut"
GET_LIST = 'v=$(settings --user 0 get secure enabled_accessibility_services) && echo "services=$v"'
CHECK_POLICY = "cmd appops get --user 0 home.eddie.tv.pilot ACCESS_RESTRICTED_SETTINGS"
CLAIM_SHORTCUT = (
    "content query --user 0 --uri content://home.eddie.tv.pilot.local/shortcut"
)
SET_LIST = "settings --user 0 put secure enabled_accessibility_services "
COMPONENT = re.compile(r"[a-zA-Z_][a-zA-Z0-9_.]*/[.]?[a-zA-Z_][a-zA-Z0-9_.$]*")


# A separate, explicit HA admin action. MQTT and Repair once cannot invoke this.
AGENT_DIGEST = "da08ebde7fcd72fe1ea35cbcd1c761f86d5a7b82dda890be13db13c45533e4d1"
APK_VERSIONS = {
    AGENT_DIGEST: "0.13.0",
    "49dc3a4ea6dbbdc5a7958dc6df312465cc8696f3c11a6feea99e7b206e9dbe2f": "0.11.1",
    "7d27104bae9aff0d1f4d5202a317c45bf492b68c1d41726c3328f6229c3d590f": "0.11.2",
}
APK_DIGEST = (
    "p=$(pm path --user 0 home.eddie.tv.pilot) && "
    'case "$p" in package:/data/app/*/base.apk) sha256sum < "${p#package:}" ;; esac'
)
POLICY_COMMANDS = {
    mode: "cmd appops set --user 0 home.eddie.tv.pilot ACCESS_RESTRICTED_SETTINGS "
    + mode
    for mode in ("deny", "ignore", "allow")
}


def policy_mode(output):
    # Never treat an absent, UID-level or ambiguous result as an explicit denial.
    hit = re.fullmatch(
        r"ACCESS_RESTRICTED_SETTINGS:\s*(allow|deny|ignore)(?:;[^\r\n]*)?",
        output.strip(),
    )
    return hit[1] if hit else "unknown"


def shortcut_access(client, action, expires, path, record):
    """Review the package-specific gate. Never grant accessibility here."""
    mode = policy_mode(run(client, CHECK_POLICY))
    digest = run(client, APK_DIGEST).split()
    version = APK_VERSIONS.get(digest[0] if digest else "")
    if not version:
        return f"Access: {mode} · Could not verify the installed Eddie APK. No change."
    if mode == "unknown":
        return f"Eddie {version} · Android did not report an explicit mode. No change."
    previous = record.get("shortcut_previous")
    if action == "shortcut_inspect":
        return f"Eddie {version} · Restricted settings: {mode} · Saved prior mode: {previous or 'none'}"
    if action == "shortcut_allow":
        if mode == "allow":
            return "Already allowed · Enable Eddie TV shortcut in Accessibility"
        desired = "allow"
    elif action == "shortcut_restore":
        if previous not in ("deny", "ignore") or mode != "allow":
            return "No saved change to restore"
        desired = previous
    else:
        raise Refused("Invalid review action")
    if (
        run(client, "am get-current-user") != "0"
        or run(client, APK_DIGEST).split() != digest
        or policy_mode(run(client, CHECK_POLICY)) != mode
        or time.monotonic() >= expires
    ):
        return "Review expired or device changed · No change"
    if desired == "allow":
        record["shortcut_previous"] = mode
        store(path, record)
    if time.monotonic() >= expires:
        return "Review expired · No change"
    try:
        reply = run(client, POLICY_COMMANDS[desired])
        after = policy_mode(run(client, CHECK_POLICY))
    except Exception:  # noqa: BLE001 - never retry a write with uncertain outcome
        return "Update unconfirmed · Run Inspect before retrying"
    if after != desired or reply:
        return f"Android reports {after} · Change unconfirmed. Run Inspect."
    if desired == "allow":
        return f"Eddie {version} allowed · Enable Eddie TV shortcut in Accessibility"
    record.pop("shortcut_previous", None)
    store(path, record)
    return f"Restored {desired} · Review the shortcut separately in Accessibility"


def services(raw):
    if not raw.startswith("services="):
        return None
    raw = raw[len("services=") :]
    if raw in ("", "null"):
        return []
    parts = raw.split(":")
    if not all(COMPONENT.fullmatch(s) for s in parts):
        return None
    return parts


def ensure_accessibility(client, expires):
    """Only Eddie can grant one restoration, and only Android can confirm binding."""
    current = run(client, GET_LIST)
    before = services(current)
    if before is None:
        return "Cannot read Accessibility safely"
    if SHORT in before or SHORTCUT in before:
        run(client, CLAIM_SHORTCUT + "_listed")
        return "Listed · check Remote shortcuts for connection"
    policy = policy_mode(run(client, CHECK_POLICY))
    if policy != "allow":
        if policy == "unknown":
            return "Could not verify Android approval · Run shortcut access Inspect"
        run(client, CLAIM_SHORTCUT + "_policy")
        return f"Restricted settings: {policy} · Review Eddie TV shortcut access"
    if time.monotonic() >= expires:
        return "Shortcut request expired"
    if run(client, CLAIM_SHORTCUT) != "Row: 0 verdict=ETV_SHORTCUT_ONCE":
        return "Choose Repair once on the Xiaomi"
    # Check the foreground user and existing list again just before the one write.
    # Reject unexpected formatting and preserve existing service names and order.
    if (
        run(client, "am get-current-user") != "0"
        or run(client, GET_LIST) != current
        or time.monotonic() >= expires
    ):
        return "Settings changed · check the TV"
    target = ":".join([*before, SHORTCUT])
    if run(client, SET_LIST + shlex.quote(target)):
        return "Android refused · open Accessibility"
    after = services(run(client, GET_LIST))
    if (
        after is None
        or not (SHORT in after or SHORTCUT in after)
        or any(x not in after for x in before)
    ):
        return "Unverified · open Accessibility"
    return "Restored setting · check TV for connection"


def approved(client, action, expires):
    if action == "restart":
        return "svc power reboot"
    if action not in ("apps", "claim") or time.monotonic() >= expires:
        return None
    reply = run(
        client,
        "content query --user 0 --uri content://home.eddie.tv.pilot.local/" + action,
    )
    match = re.fullmatch(r"Row: 0 verdict=([A-Z_0-9]+)", reply)
    if not match:
        return None
    verdict = match[1]
    if verdict == {"apps": "ETV_APPS_TEST", "claim": "ETV_TEST_OK"}[action]:
        return "test"
    if action == "claim":
        return "svc power reboot" if verdict == "ETV_RESTART_ONCE" else None
    result = re.fullmatch(r"ETV_APP_([0-3])_(OFF|ON|DEFAULT)", verdict)
    if result:
        return f"pm {VERBS[result[2]]} --user 0 {APPS[int(result[1])]}"
    return None


def install_agent(client, expires, config_dir=None):
    """Only the pinned APK. No uninstalls, downgrades, user paths or URL inputs."""
    apk = Path(__file__).with_name("agent.apk")
    if not apk.is_file() and config_dir:
        apk = config_dir / "Eddie-TV-0.13.0.apk"
    if not apk.is_file():
        raise Refused(
            "Place Eddie-TV-0.13.0.apk in the Home Assistant configuration folder"
        )
    if (
        apk.stat().st_size != 379331
        or hashlib.sha256(apk.read_bytes()).hexdigest() != AGENT_DIGEST
    ):
        raise Refused("Agent APK failed verification")

    def installed():
        parts = run(client, APK_DIGEST).split()
        return parts[0] if parts else None

    current = installed()
    if current == AGENT_DIGEST:
        return "Agent 0.13.0 already installed"
    if current is not None and current not in APK_VERSIONS:
        raise Refused(
            "Unrecognized installed Agent. Check its version before updating."
        )
    tmp = "/data/local/tmp/eddie-" + uuid.uuid4().hex + ".apk"
    try:
        client.push(str(apk), tmp, transport_timeout_s=6, read_timeout_s=8)
        if (
            run(client, "sha256sum < " + tmp).split()[:1] != [AGENT_DIGEST]
            or run(client, "am get-current-user") != "0"
            or time.monotonic() >= expires
        ):
            raise Refused("Transfer or user check failed. Installation cancelled.")
        try:
            result = client.shell(
                "pm install -r --user 0 " + tmp,
                transport_timeout_s=35,
                read_timeout_s=36,
                timeout_s=40,
            )
            if installed() == AGENT_DIGEST:
                return "Verified Agent 0.13.0 · check MQTT and remote shortcuts"
            if "Failure" in result:
                raise Refused(
                    "Android declined installation. Keep the current launcher installed."
                )
        except Refused:
            raise
        except Exception as error:  # noqa: BLE001
            _LOGGER.warning("Agent update reply interrupted (%s)", type(error).__name__)
        raise Refused(
            "Install unconfirmed. Check Agent version on the TV before retrying."
        )
    finally:
        try:
            run(client, "rm -f " + tmp)
        except Exception as error:  # noqa: BLE001
            _LOGGER.warning("Unable to remove temporary APK (%s)", type(error).__name__)


def operate(path, last, fallback, action, expires, verify=False):
    """Retry only a read-only probe. Never repeat a claim or a write."""
    try:
        record = json.loads(path.read_text())
        key = record["key"].encode("ascii")
    except (OSError, KeyError, ValueError, TypeError, AttributeError):
        raise Refused("Pair Eddie TV in Configure") from None
    if not verify and not record.get("serial"):
        raise Refused("Finish pairing in Configure")
    host = record.get("host")
    if not local_host(host):
        raise Refused("Select your box again in Configure")
    first = last or record.get("port")
    failed = None
    identity_started = False
    for port in candidates(first, fallback, host):
        if time.monotonic() >= expires:
            break
        client = None
        try:
            try:
                client = connect(port, key, host)
                identity_started = True
                identity = run(client, IDENTIFY).splitlines()
            except Refused:
                raise
            except Exception as error:  # noqa: BLE001
                failed = type(error).__name__
                _LOGGER.debug(
                    "Xiaomi %s on port %s failed (%s)",
                    "identity read" if client else "connection",
                    port,
                    failed,
                )
                continue
            if len(identity) != 4 or identity[3].lower() in ("", "unknown", "null"):
                raise Refused(
                    "ADB connected · incomplete identity", reason="identity_read"
                )
            if identity[:2] != ["MiTV-AFMU0", "twilight"]:
                raise Refused(
                    "Unsupported Xiaomi model · check the IP", reason="model_mismatch"
                )
            if identity[2] != "0":
                raise Refused("Switch to Android user 0", reason="user_mismatch")
            if record.get("serial", identity[3]) != identity[3]:
                raise Refused("Different box · check the IP", reason="serial_mismatch")
            if record.get("port") != port or not record.get("serial"):
                record.update(serial=identity[3], port=port)
                store(path, record)
            if action in ("shortcut_inspect", "shortcut_allow", "shortcut_restore"):
                return port, shortcut_access(client, action, expires, path, record)
            if action == "install_agent":
                return port, install_agent(client, expires, path.parents[2])
            if action == "bluetooth":
                try:
                    details = client.shell(
                        "settings --user 0 get secure bluetooth_address; "
                        "dumpsys -t 5 bluetooth_manager | sed -n '/^[[:space:]]*address:/p; /Bonded devices:/,/^ *$/p'",
                        transport_timeout_s=7,
                        read_timeout_s=7,
                        timeout_s=9,
                    ).strip()
                except Exception as error:
                    raise Refused(
                        "Verified Xiaomi · Bluetooth read failed",
                        reason="bluetooth_failed",
                    ) from error
                return port, details
            if action == "check":
                return port, "Verified Xiaomi · user 0"
            if action == "ensure_accessibility":
                return port, ensure_accessibility(client, expires)
            command = approved(client, action, expires)
            if command == "test":
                return port, "TV approval test passed"
            if not command or time.monotonic() >= expires:
                return port, "No current TV approval"
            try:
                output = run(client, command)
            except Exception as error:  # noqa: BLE001
                _LOGGER.debug("ADB reply interrupted (%s)", type(error).__name__)
                return port, "Result unknown · check TV before trying again"
            if command == "svc power reboot":
                return (
                    port,
                    "Restart requested" if not output else "Check restart on TV",
                )
            return (
                port,
                "App state sent" if "new state:" in output else "Check app state on TV",
            )
        finally:
            if client:
                client.close()
    if identity_started:
        raise Refused("ADB connected · could not read identity", reason="identity_read")
    if failed is None:
        raise Refused(
            "Check Wireless debugging is on · enter the current port in Configure",
            reason="no_port",
        )
    raise Refused(
        "Check Wireless debugging is on · verify IP and port (" + failed + ")",
        reason="connect_failed",
    )
