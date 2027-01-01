"""Run short verified operations without retaining an ADB session."""

import asyncio
import logging
import re
import time
from pathlib import Path

from homeassistant.components import mqtt
from homeassistant.core import SupportsResponse, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_call_later, async_track_state_change_event
from homeassistant.helpers.service import async_register_admin_service
from homeassistant.util import dt as dt_util

try:
    import probatio as vol
except ImportError:
    import voluptuous as vol

from . import link

_LOGGER = logging.getLogger(__name__)
DOMAIN = "eddie_tv"


def keyfile(hass, entry):
    return Path(
        hass.config.path(
            ".storage", DOMAIN, entry.data.get("key_id", entry.entry_id) + ".json"
        )
    )


def install(hass):
    async def service(call):
        units = hass.data["eddie_tv_units"]
        unit = next(
            (
                u
                for u in units.values()
                if u.sensor is not None and u.sensor.entity_id == call.data["entity_id"]
            ),
            None,
        )
        if unit is None:
            raise HomeAssistantError("Select the Eddie TV room with direct ADB enabled")
        if call.service == "restart" and (
            call.data["confirm"] is not True or not unit.awake()
        ):
            raise HomeAssistantError("Restart requires an awake room and confirmation")
        action = call.service
        if action == "install_agent" and (
            not call.context.user_id
            or call.context.parent_id is not None
            or call.data.get("confirm") is not True
            or not unit.awake()
        ):
            raise HomeAssistantError(
                "Wake the box and confirm the Agent install directly as an administrator"
            )
        if action == "launcher":
            mode = call.data["mode"]
            if mode != "inspect" and (
                not call.context.user_id
                or call.context.parent_id is not None
                or not call.data.get("confirm")
                or (mode != "restore" and not unit.awake())
            ):
                raise HomeAssistantError(
                    "Confirm this Home change as an administrator with the device awake"
                )
            action = "home_" + mode
        if action == "shortcut_access":
            mode = call.data["mode"]
            if mode != "inspect" and (
                not call.context.user_id
                or call.context.parent_id is not None
                or call.data.get("confirm") is not True
                or (mode != "forget" and not unit.awake())
            ):
                raise HomeAssistantError(
                    "Wake the device and confirm this change directly as an administrator"
                )
            if mode == "forget":
                if unit.busy or unit.closed:
                    raise HomeAssistantError(
                        "Eddie TV is busy. Retry when the current operation finishes."
                    )
                unit.busy = True
                try:
                    result = await hass.async_add_executor_job(
                        link.forget_updates, unit.path
                    )
                    unit.update(shortcut_updates=False, last_action=result)
                    if call.return_response:
                        return {"result": result}
                    return None
                finally:
                    unit.busy = False
                    unit.schedule(2)
            action = "shortcut_" + mode
        result = await unit.execute(action)
        if call.service != "restart" and call.return_response:
            return {"result": result, "port": unit.info["port"]}

    for name in (
        "install_agent",
        "check",
        "restart",
        "ensure_accessibility",
        "shortcut_access",
        "launcher",
    ):
        fields = {vol.Required("entity_id"): cv.entity_id}
        if name in ("restart", "install_agent"):
            fields[vol.Required("confirm")] = bool
        if name == "launcher":
            fields[vol.Optional("mode", default="inspect")] = vol.In(
                ["inspect", "preview", "apply", "restore"]
            )
            fields[vol.Optional("confirm", default=False)] = bool
        if name == "shortcut_access":
            fields[vol.Optional("mode", default="inspect")] = vol.In(
                ["inspect", "allow", "restore", "remember", "forget"]
            )
            fields[vol.Optional("confirm", default=False)] = bool
        async_register_admin_service(
            hass,
            DOMAIN,
            name,
            service,
            schema=vol.Schema(fields),
            supports_response=SupportsResponse.OPTIONAL
            if name != "restart"
            else SupportsResponse.NONE,
        )


def room_topics(uid, legacy):
    topics = dict(link.TOPICS) if legacy else {}
    match = re.fullmatch(r"eddie_([a-f0-9]{12})_uptime", uid or "")
    if match:
        topics.update(
            {
                topic.replace("/media_room/", "/" + match[1] + "/"): rule
                for topic, rule in link.TOPICS.items()
            }
        )
    return topics


class Unit:
    sensor = None
    cancel = None
    closed = False
    busy = False
    checking = False
    pending = False
    failures = 0

    def __init__(self, hass, entry):
        self.hass = hass
        self.entry = entry
        self.path = keyfile(hass, entry)
        self.cleanups = []
        self.info = {
            "status": "waiting",
            "port": None,
            "last_verified": None,
            "mqtt": "waiting",
            "last_action": "None",
            "result": "Waiting for device",
        }

    def awake(self):
        return self.hass.states.is_state(self.entry.options["remote"], "on")

    def update(self, **changes):
        self.info.update(changes, probe_failures=self.failures)
        if self.sensor and not self.closed:
            self.sensor.async_write_ha_state()

    async def start(self):
        self.info["shortcut_updates"] = await self.hass.async_add_executor_job(
            link.shortcut_updates, self.path
        )
        self.cleanups.append(
            async_track_state_change_event(
                self.hass, [self.entry.options["remote"]], self.changed
            )
        )
        self.schedule(2)
        uptime = self.entry.options.get("mqtt_uptime")
        anchor = er.async_get(self.hass).async_get(uptime) if uptime else None
        self.topics = room_topics(
            anchor.unique_id if anchor and anchor.platform == "mqtt" else None,
            self.entry.options.get("mqtt_controls", True),
        )
        if not self.topics:
            self.update(mqtt="Controls disabled")
            return
        self.entry.async_create_background_task(
            self.hass, self.subscribe(), "Eddie TV MQTT"
        )

    async def subscribe(self):
        while not self.closed:
            subs = []
            try:
                if await mqtt.async_wait_for_mqtt_client(self.hass):
                    for topic in self.topics:
                        subs.append(
                            await mqtt.async_subscribe(
                                self.hass, topic, self.receive, qos=0
                            )
                        )
                    if not self.closed:
                        self.cleanups.extend(subs)
                        self.update(mqtt="Subscribed")
                        return
            except Exception as error:  # noqa: BLE001
                _LOGGER.debug("MQTT subscription pending (%s)", type(error).__name__)
            for unsub in subs:
                unsub()
            if not self.closed:
                self.update(mqtt="Waiting for MQTT")
                await asyncio.sleep(60)

    @callback
    def receive(self, msg):
        rule = self.topics.get(msg.topic)
        if self.closed or msg.retain or not rule or msg.payload != rule[0]:
            return
        self.entry.async_create_background_task(
            self.hass, self.request(rule[1], time.monotonic() + 14), "Eddie TV approval"
        )

    async def request(self, action, expires):
        if self.pending or self.closed:
            return
        self.pending = True
        try:
            # The updated Agent may reconnect before the install action returns.
            # Keep its original deadline and never replay a consumed grant.
            while (
                (self.checking or (action == "ensure_accessibility" and self.busy))
                and not self.closed
                and time.monotonic() < expires
            ):
                await asyncio.sleep(0.1)
            if not self.closed and time.monotonic() < expires:
                await self.execute(action, expires)
        except HomeAssistantError:
            pass
        finally:
            self.pending = False

    @callback
    def changed(self, event):
        old, new = event.data["old_state"], event.data["new_state"]
        if old and new and old.state == new.state:
            return
        self.failures = 0
        self.update(status="waiting" if self.awake() else "standby")
        self.schedule(4)

    def schedule(self, delay):
        if self.cancel:
            self.cancel()
            self.cancel = None
        if not self.closed and self.awake():
            self.cancel = async_call_later(self.hass, delay, self.probe)

    async def probe(self, _):
        self.cancel = None
        if self.awake() and not self.busy and not self.closed:
            try:
                await self.execute("check")
            except HomeAssistantError:
                pass

    async def execute(self, action, expires=None):
        if self.closed or self.busy:
            raise HomeAssistantError("Eddie TV is busy. Retry after the current check.")
        self.busy = True
        self.checking = action == "check"
        expires = expires or time.monotonic() + (
            60 if action == "install_agent" else 14
        )
        try:
            port, result = await self.hass.async_add_executor_job(
                link.operate,
                self.path,
                self.info["port"],
                self.entry.options["connect_port"],
                action,
                expires,
            )
            if action.startswith("shortcut_"):
                self.info["shortcut_updates"] = await self.hass.async_add_executor_job(
                    link.shortcut_updates, self.path
                )
            self.failures = 0
            self.update(
                status="online" if self.awake() else "standby",
                port=port,
                last_verified=dt_util.now().isoformat(timespec="seconds"),
                **({"last_action": result} if action != "check" else {}),
                result=result,
            )
            if action == "restart" and result != "Restart requested":
                raise HomeAssistantError(result)
            return result
        except HomeAssistantError:
            raise
        except Exception as err:  # noqa: BLE001
            self.failures += 1
            message = (
                str(err)
                if isinstance(err, link.Refused)
                else "ADB operation interrupted. Check the device before retrying."
            )
            self.update(
                status="offline" if self.awake() else "standby",
                result=message,
                **({"last_action": message} if action != "check" else {}),
            )
            raise HomeAssistantError(message) from None
        finally:
            self.busy = False
            self.checking = False
            self.schedule((300, 8, 25, 60, 180)[min(self.failures, 4)])

    def close(self):
        self.closed = True
        self.schedule(0)
        for f in self.cleanups:
            f()
        self.cleanups.clear()
        self.sensor = None
