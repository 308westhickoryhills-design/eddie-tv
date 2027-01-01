"""Passively observe Home Assistant state changes. Never send a wake or key."""

from datetime import timedelta

from homeassistant.components import persistent_notification
from homeassistant.components.sensor import RestoreSensor
from homeassistant.core import callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.event import (
    async_call_later,
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.util import dt as dt_util

from . import DOMAIN, discovery, names
from .config_flow import FIELDS, source

WINDOW = 90
SETTLE = 2


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([Room(entry)])


class Room(RestoreSensor):
    _attr_should_poll = False
    _attr_icon = "mdi:television"
    _attr_has_entity_name = True
    _attr_name = "Connection"

    def __init__(self, entry):
        self.entry = entry
        self.cfg = {
            k: v for k, v in entry.options.items() if k in FIELDS or k == "auto_launch"
        }
        self.room = entry.title
        self._attr_unique_id = entry.entry_id + "_room"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Eddie TV " + self.room,
            manufacturer="Eddie TV",
            model="Room controller",
            sw_version="0.15.0",
        )
        self.health = {}
        self.issue = None
        self.since = None
        self.notified = None
        self.history = []
        self.start = None
        self.deadline = self.settling = None
        self.presses = 0

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.unit = self.hass.data["eddie_tv_units"].get(self.entry.entry_id)
        if self.unit:
            self.unit.sensor = self
        last = await self.async_get_last_state()
        if (
            last
            and last.attributes.get("bindings", {}).get("remote") == self.cfg["remote"]
            and (
                last.attributes["bindings"].get("wake_button")
                == self.cfg.get("wake_button")
            )
        ):
            self.history = list(last.attributes.get("recent_wakes", []))[:10]
        ids = [v for v in self.cfg.values() if isinstance(v, str)]
        self.async_on_remove(
            async_track_state_change_event(self.hass, ids, self.changed)
        )
        self.async_on_remove(self.cancel_timers)
        self.async_on_remove(
            async_track_time_interval(self.hass, self.monitor, timedelta(seconds=30))
        )
        for event_type in (
            dr.EVENT_DEVICE_REGISTRY_UPDATED,
            er.EVENT_ENTITY_REGISTRY_UPDATED,
        ):
            self.async_on_remove(
                self.hass.bus.async_listen(event_type, self.names_changed)
            )
        self.monitor(dt_util.utcnow())
        self.async_on_remove(self.dismiss_health)

    @callback
    def dismiss_health(self):
        if self.notified:
            persistent_notification.async_dismiss(
                self.hass, "eddie_tv_" + self.entry.entry_id
            )

    @callback
    def names_changed(self, event):
        data = event.data
        if event.event_type == er.EVENT_ENTITY_REGISTRY_UPDATED:
            if data.get("entity_id") not in (
                self.cfg["remote"],
                self.cfg.get("wake_button"),
            ):
                return
        elif "name_by_user" not in data.get("changes", {}):
            return
        if self.sync_names():
            self.async_write_ha_state()

    @callback
    def sync_names(self):
        name = names.display_name(self.hass, self.entry, self.entity_id)
        changed = name != self.room
        self.room = name
        names.sync_button(self.hass, self.entry, name)
        return changed

    @callback
    def monitor(self, now):
        renamed = self.sync_names()
        registry = er.async_get(self.hass)
        health = {}
        for anchor, labels in (
            (
                "wake_button",
                {
                    "Eddie wake status": "ESP32 assignment",
                    "Eddie wake WiFi": "ESP32 Wi-Fi",
                    "Eddie BLE starts": "BLE starts since boot",
                    "Eddie last broadcast": "Last BLE broadcast",
                },
            ),
            (
                "mqtt_uptime",
                {
                    "Wireless debugging": "Debug switch",
                    "Remote shortcuts": "Shortcut service",
                    "Last MQTT error": "Last broker error",
                },
            ),
        ):
            entity = (
                registry.async_get(self.cfg[anchor]) if self.cfg.get(anchor) else None
            )
            if not entity or not entity.device_id:
                continue
            if anchor == "wake_button":
                suffix = discovery.slot_suffix(entity) or ""
                labels = {
                    k if k == "Eddie wake WiFi" else k + suffix: v
                    for k, v in labels.items()
                }
            for item in er.async_entries_for_device(registry, entity.device_id):
                if item.platform != entity.platform or item.original_name not in labels:
                    continue
                state = self.hass.states.get(item.entity_id)
                if state:
                    health[labels[item.original_name]] = state.state + (
                        " dBm"
                        if item.original_name == "Eddie wake WiFi"
                        and state.state not in ("unknown", "unavailable")
                        else ""
                    )
        issue = None
        if self.cfg.get("wake_button") and self.value("wake_button") == "missing":
            issue = "Wake button missing. Select the assigned ESPHome button in Eddie TV → Configure."
        elif self.cfg.get("wake_button") and self.value("wake_button") == "unavailable":
            issue = "ESP32 offline. Check power and Wi-Fi."
        elif health.get("ESP32 assignment") in (
            "Unassigned",
            "Storage error",
            "Bluetooth unavailable",
            "BLE setup failed",
            "Target mismatch or BLE setup failed",
        ):
            issue = "Check ESP32 assignment and Bluetooth in ESPHome."
        elif health.get("Last BLE broadcast") in ("Failed", "Unconfirmed"):
            issue = "ESP32 did not confirm advertising. Check its log."
        elif self.value("remote") == "on":
            if self.unit and self.unit.failures >= 3:
                issue = (
                    "ADB unavailable. Check Wireless debugging and the current port."
                )
                if health.get("Debug switch") == "Off":
                    issue = "Agent reports Wireless debugging off. Enable it in Developer options."
            elif self.cfg.get("mqtt_uptime") and self.value("mqtt_uptime") in (
                "missing",
                "unknown",
                "unavailable",
            ):
                issue = "MQTT uptime offline. Check the Agent and broker."
            elif health.get("Shortcut service") == "Disconnected":
                issue = "Remote shortcuts disconnected. Check TV shortcut access on the Eddie TV card, then Accessibility on the TV."
        if issue != self.issue:
            self.since = now
            self.issue = issue
        key = "eddie_tv_" + self.entry.entry_id
        if self.notified != issue and (
            not issue or (now - self.since).total_seconds() >= 90
        ):
            if issue:
                persistent_notification.async_create(
                    self.hass,
                    issue,
                    title="Eddie TV · " + self.room,
                    notification_id=key,
                )
            else:
                persistent_notification.async_dismiss(self.hass, key)
            self.notified = issue
        health["Room health"] = issue or (
            "Monitoring" if self.value("remote") == "on" else "Standby or offline"
        )
        if renamed or health != self.health:
            self.health = health
            self.async_write_ha_state()

    def value(self, key):
        entity_id = self.cfg.get(key)
        s = self.hass.states.get(entity_id) if entity_id else None
        return s.state if s else "missing"

    @property
    def native_value(self):
        if self.start is not None:
            return "waking"
        if self.value("remote") == "on":
            return "connected"
        if self.value("remote") == "off":
            return "standby"
        if self.cfg.get("wake_button") and self.value("wake_button") in (
            "unavailable",
            "missing",
        ):
            return "wake_offline"
        return "remote_offline"

    @property
    def extra_state_attributes(self):
        a = self.cfg.get("adb_entity")
        return {
            "eddie_tv_room": True,
            "health": dict(self.health),
            "room": self.room,
            "bindings": self.cfg,
            "direct": dict(self.unit.info) if self.unit else None,
            "adb_provider": DOMAIN
            if self.unit
            else source(self.hass, a)
            if a
            else None,
            "recent_wakes": self.history,
            "pending_presses": self.presses,
            "pending_since": self.start.isoformat() if self.start else None,
        }

    @callback
    def cancel_timers(self):
        if self.deadline:
            self.deadline()
        if self.settling:
            self.settling()
        self.deadline = self.settling = None

    @callback
    def finish(self, result):
        if self.start is None:
            return
        elapsed = round(max(0, (dt_util.utcnow() - self.start).total_seconds()), 1)
        row = {
            "at": self.start.isoformat(),
            "result": result,
            "requests": self.presses,
            "seconds": elapsed,
        }
        self.history = [row, *self.history[:9]]
        self.cancel_timers()
        self.start = None
        self.presses = 0
        self.async_write_ha_state()

    @callback
    def timed_out(self, _now):
        self.deadline = None
        self.finish("unconfirmed")

    @callback
    def ready(self, _now):
        self.settling = None
        if self.value("remote") == "on":
            self.finish("connected")

    @callback
    def changed(self, event):
        old, new = event.data["old_state"], event.data["new_state"]
        key = event.data["entity_id"]
        if old and new and old.state == new.state:
            return
        if (
            key == self.cfg.get("wake_button")
            and old
            and new
            and old.state != "unavailable"
        ):
            # Ignore restored timestamps, disconnects and button attribute updates.
            stamp = dt_util.parse_datetime(new.state) if "T" in new.state else None
            if (
                stamp
                and stamp.tzinfo
                and abs((dt_util.utcnow() - stamp).total_seconds()) < 5
                and self.value("remote") != "on"
            ):
                if self.start is None:
                    self.start = dt_util.utcnow()
                    self.deadline = async_call_later(self.hass, WINDOW, self.timed_out)
                self.presses += 1
        if self.start is not None and key == self.cfg["remote"]:
            if self.value("remote") == "on" and not self.settling:
                self.settling = async_call_later(self.hass, SETTLE, self.ready)
            elif self.value("remote") != "on" and self.settling:
                self.settling()
                self.settling = None
        if key in (
            self.cfg["remote"],
            self.cfg.get("wake_button"),
            self.cfg.get("adb_entity"),
        ):
            self.async_write_ha_state()
