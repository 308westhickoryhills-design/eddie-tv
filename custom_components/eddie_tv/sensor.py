"""Passively observe Home Assistant state changes. Never send a wake or key."""

from homeassistant.components.sensor import RestoreSensor
from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.event import async_call_later, async_track_state_change_event
from homeassistant.util import dt as dt_util

from . import DOMAIN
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
            sw_version="0.12.1",
        )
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
                == self.cfg["wake_button"]
            )
        ):
            self.history = list(last.attributes.get("recent_wakes", []))[:10]
        ids = [v for v in self.cfg.values() if isinstance(v, str)]
        self.async_on_remove(
            async_track_state_change_event(self.hass, ids, self.changed)
        )
        self.async_on_remove(self.cancel_timers)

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
        if self.value("wake_button") in ("unavailable", "missing"):
            return "wake_offline"
        if self.value("remote") == "off":
            return "standby"
        return "remote_offline"

    @property
    def extra_state_attributes(self):
        a = self.cfg.get("adb_entity")
        return {
            "eddie_tv_room": True,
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
            key == self.cfg["wake_button"]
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
            self.cfg["wake_button"],
            self.cfg.get("adb_entity"),
        ):
            self.async_write_ha_state()
