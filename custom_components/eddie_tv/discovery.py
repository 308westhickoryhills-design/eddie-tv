"""Discover advertised wireless debugging services. Enroll only the chosen host."""

import asyncio
import json
import re
import tempfile
import time
from pathlib import Path

from adb_shell_wifi.mdns import (
    SERVICE_TYPE_PAIRING,
    SERVICE_TYPE_TLS_CONNECT,
    discover_services,
)
from homeassistant.helpers import entity_registry as er

from . import link

MAC = r"(?:[0-9A-F]{2}:){5}[0-9A-F]{2}"
RESERVED = {"00:00:00:00:00:00", "02:00:00:00:00:00", "FF:FF:FF:FF:FF:FF"}


def discover():
    groups = {}
    for s in discover_services(
        [SERVICE_TYPE_PAIRING, SERVICE_TYPE_TLS_CONNECT], timeout_s=3
    ):
        if (
            not link.local_host(s.host)
            or not link.valid_port(s.port)
            or s.type not in (SERVICE_TYPE_PAIRING, SERVICE_TYPE_TLS_CONNECT)
        ):
            continue
        groups.setdefault(s.host, {}).setdefault(s.type, set()).add(s.port)
    choices = {}
    for host, types in sorted(groups.items()):

        def one(kind, types=types):
            ports = types.get(kind, set())
            return next(iter(ports)) if len(ports) == 1 else 0

        pairing, connect = one(SERVICE_TYPE_PAIRING), one(SERVICE_TYPE_TLS_CONNECT)
        if pairing or connect:
            choices[host] = (pairing, connect)
    return choices


def bluetooth(raw):
    """Read only the adapter address and matching LE remote entries, never the Wi-Fi MAC."""
    first = raw.splitlines()[0].strip().upper() if raw else ""
    addresses = (
        set(re.findall(r"(?im)^\s*address:\s*(" + MAC + r")\s*$", raw.upper()))
        - RESERVED
    )
    if re.fullmatch(MAC, first) and first not in RESERVED:
        addresses.add(first)
    if len(addresses) != 1:
        raise link.Refused("adapter")
    tv = next(iter(addresses))
    bonds = raw.upper().partition("BONDED DEVICES:")[2].split("\n\n")[0]
    pattern = (
        r"(?m)^[ \t]*("
        + MAC
        + r")[ \t]+\[\s*(?:LE|DUAL)\s*\]\s*(?:XIAOMI|MI)\s+(?:RC|REMOTE(?: CONTROL)?)\s*$"
    )
    remotes = sorted(set(re.findall(pattern, bonds)) - RESERVED - {tv})
    if not remotes:
        raise link.Refused("no_remote")
    return tv, remotes


def enroll(host, port, pin):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "key"
        link.enroll(path, port, pin, host)
        return json.loads(path.read_text())


def verify(live, staged, host, port, wake):
    # No live credential changes until confirmation. A reused key must still match the pinned serial.
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "key"
        record = staged if staged else json.loads(live.read_text())
        if not staged and not record.get("serial"):
            raise link.Refused("need_pair")
        if record.get("host") != host:
            record = record.copy()
            record.pop("port", None)
        link.store(path, {**record, "host": host})
        current, result = link.operate(
            path,
            port,
            record.get("port"),
            "bluetooth" if wake else "check",
            time.monotonic() + 16,
            True,
        )
        return (
            json.loads(path.read_text()),
            current,
            bluetooth(result) if wake else None,
        )


def target(hass, button):
    registry = er.async_get(hass)
    entry = registry.async_get(button)
    if not entry or entry.platform != "esphome" or not entry.device_id:
        return None
    matches = [
        e.entity_id
        for e in er.async_entries_for_device(registry, entry.device_id)
        if e.domain == "text"
        and e.platform == "esphome"
        and not e.disabled
        and (
            e.original_name == "Eddie wake target"
            or e.entity_id.endswith("_eddie_wake_target")
            or e.entity_id == "text.eddie_wake_target"
        )
    ]
    return matches[0] if len(matches) == 1 else None


def ready_value(value):
    token = 2166136261
    for b in value.encode("ascii"):
        token = ((token ^ b) * 16777619) & 0xFFFFFFFF
    return f"Ready {token:08X}"


async def assign(hass, button, target_id, tv, remote):
    if (
        not target_id
        or target(hass, button) != target_id
        or not hass.services.has_service("text", "set_value")
    ):
        return False
    value = tv + "|" + remote
    expected = ready_value(value)

    def state():
        s = hass.states.get(target_id)
        return s.state if s else "unavailable"

    if state() == expected:
        return True
    if state() in ("unavailable", "unknown"):
        return False
    await hass.services.async_call(
        "text", "set_value", {"entity_id": target_id, "value": value}, blocking=True
    )
    for _ in range(45):
        if state() == expected:
            return True
        if state() in ("Storage error", "BLE setup failed"):
            return False
        await asyncio.sleep(1)
    return False


def persist(path, record):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    # A reconfiguration can wait on the confirmation screen while consent changes.
    # Do not roll back a newer approval, a consumed update or an opt-out.
    if path.exists():
        live = json.loads(path.read_text())
        if live.get("key") == record.get("key") and live.get("serial") == record.get(
            "serial"
        ):
            record = record.copy()
            for field in ("shortcut_updates", "shortcut_previous"):
                record.pop(field, None)
                if field in live:
                    record[field] = live[field]
    link.store(path, record)
