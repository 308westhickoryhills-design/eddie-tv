"""Room connections and local Android TV pairing."""

try:
    import probatio as vol
except ImportError:
    import voluptuous as vol
import logging
import uuid
from pathlib import Path

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import selector

from . import DOMAIN, discovery, link
from .controller import keyfile

_LOGGER = logging.getLogger(__name__)
FIELDS = {
    "remote": ("remote", ["androidtv_remote"]),
    "wake_button": ("button", ["esphome"]),
    "adb_entity": ("media_player", ["androidtv", "adb_mdns"]),
    "mqtt_uptime": ("sensor", ["mqtt"]),
    "volume_entity": ("media_player", []),
    "wake_script": ("script", []),
}
REQUIRED = ("remote",)


def source(hass, entity_id):
    record = er.async_get(hass).async_get(entity_id) if entity_id else None
    return record.platform if record else None


def valid(hass, key, entity_id):
    domain, providers = FIELDS[key]
    return (
        entity_id.startswith(domain + ".")
        and (not providers or source(hass, entity_id) in providers)
        and (
            source(hass, entity_id) is not None
            or hass.states.get(entity_id) is not None
        )
    )


def schema(hass, initial, values):
    fields = {}
    if initial:
        fields[vol.Required("room", default=values.get("room", ""))] = str
    for key, (domain, providers) in FIELDS.items():
        filters = [{"domain": domain, "integration": p} for p in providers]
        sel = selector.EntitySelector({"filter": filters or [{"domain": domain}]})
        marker = vol.Required if key in REQUIRED else vol.Optional
        fields[
            marker(
                key,
                description={"suggested_value": values[key]} if values.get(key) else {},
            )
        ] = sel
    fields[vol.Required("auto_launch", default=values.get("auto_launch", True))] = (
        selector.BooleanSelector()
    )
    fields[vol.Optional("native_adb", default=values.get("native_adb", initial))] = (
        selector.BooleanSelector()
    )
    return vol.Schema(fields)


def errors_for(hass, values, current=None):
    errors = {}
    for key in FIELDS:
        if (key in REQUIRED or values.get(key)) and not valid(
            hass, key, values.get(key, "")
        ):
            errors[key] = "wrong_entity"
    for item in hass.config_entries.async_entries(DOMAIN):
        if item.entry_id == current:
            continue
        if (
            "room" in values
            and values["room"].strip().casefold() == item.title.casefold()
        ):
            errors["room"] = "duplicate"
        for key in (
            *REQUIRED,
            "wake_button",
            "adb_entity",
            "mqtt_uptime",
            "wake_script",
        ):
            if values.get(key) and item.options.get(key) == values[key]:
                errors[key] = "duplicate"
    return errors


class Setup:
    existing = None
    staged = None
    ready = None
    bt = None
    target_id = None

    def finish(self):
        if self.existing:
            return self.async_create_entry(data=self.pending)
        return self.async_create_entry(
            title=self.room, data={"key_id": self.key_id}, options=self.pending
        )

    async def start(self, values):
        self.pending = dict(values)
        if not self.existing:
            self.key_id = uuid.uuid4().hex
        self.room = self.pending.pop("room", "").strip()
        if not self.pending.get("native_adb"):
            return self.finish()
        self.pending.pop("adb_entity", None)
        self.target_id = discovery.target(
            self.hass, self.pending.get("wake_button", "")
        )
        if self.existing:
            self.path = keyfile(self.hass, self.existing)
        else:
            self.path = Path(
                self.hass.config.path(".storage", DOMAIN, self.key_id + ".json")
            )
        return await self.async_step_discover()

    def conflict(self):
        for other in self.hass.config_entries.async_entries(DOMAIN):
            if other == self.existing or not other.options.get("native_adb"):
                continue
            if other.options.get("adb_host") == self.host:
                return True
        return False

    async def async_step_discover(self, user_input=None):
        errors = {}
        if user_input and user_input["box"] != "again":
            picked = user_input["box"]
            new_host = picked if picked in self.found else ""
            if new_host != getattr(self, "host", None):
                self.staged = None
            self.host = new_host
            self.pairing, self.connect = self.found.get(picked, (0, 0))
            self.use_wake = bool(user_input.get("configure_wake", False))
            if self.host and self.conflict():
                errors["box"] = "host_used"
            elif self.use_wake and not self.target_id:
                errors["configure_wake"] = "missing_esp"
            elif (
                self.host
                and self.host == self.saved_host
                and self.use_wake
                and not self.staged
            ):
                # Read-only until the user confirms the verified box and remote.
                return await self.async_step_pair({"connect_port": self.connect})
            else:
                return await self.async_step_pair()
        try:
            self.found = await self.hass.async_add_executor_job(discovery.discover)
        except Exception as error:  # noqa: BLE001
            _LOGGER.debug("Discovery failed (%s)", type(error).__name__)
            self.found = {}
        self.target_id = discovery.target(
            self.hass, self.pending.get("wake_button", "")
        )
        self.saved_host = (
            self.existing.options.get("adb_host")
            if self.existing and self.existing.options.get("native_adb")
            else None
        )
        saved_only = (
            link.local_host(self.saved_host) and self.saved_host not in self.found
        )
        if saved_only:
            self.found[self.saved_host] = (0, 0)
        choices = {
            host: f"{host}  ·  "
            + (f"pairing on {ports[0]}" if ports[0] else "wireless debugging")
            for host, ports in self.found.items()
        }
        if saved_only:
            choices[self.saved_host] = (
                f"{self.saved_host}  ·  saved room, not discovered"
            )
        choices.update(again="Search again", manual="Enter IP and ports manually")
        return self.async_show_form(
            step_id="discover",
            errors=errors,
            data_schema=vol.Schema(
                {
                    vol.Required("box"): vol.In(choices),
                    vol.Required(
                        "configure_wake", default=False
                    ): selector.BooleanSelector(),
                }
            ),
            description_placeholders={
                "button": self.pending.get("wake_button") or "None",
                "status": self.target_id or "No programmable target found",
            },
        )

    async def async_step_pair(self, user_input=None):
        errors = {}
        if user_input is not None:
            if user_input.get("search_again"):
                return await self.async_step_discover()
            host = user_input.get("host", self.host).strip()
            if not link.local_host(host):
                errors["host"] = "local_ip"
            else:
                self.host = host
            pin = user_input.get("code", "").strip()
            port = int(user_input.get("connect_port") or 0)
            pairing = int(user_input.get("pairing_port") or 0)
            if not errors and self.conflict():
                errors["base"] = "host_used"
            if port and not link.valid_port(port):
                errors["connect_port"] = "port"
            if not errors and pin:
                if not link.valid_port(pairing) or port == pairing:
                    errors["pairing_port"] = "port"
                elif len(pin) != 6 or not pin.isascii() or not pin.isdigit():
                    errors["code"] = "code"
                else:
                    try:
                        self.staged = await self.hass.async_add_executor_job(
                            discovery.enroll, host, pairing, pin
                        )
                        self.pairing = 0
                    except Exception as error:  # noqa: BLE001
                        _LOGGER.warning("Pairing failed (%s)", type(error).__name__)
                        errors["base"] = "pair_failed"
            if (
                not errors
                and not self.staged
                and not await self.hass.async_add_executor_job(self.path.exists)
            ):
                errors["base"] = "need_pair"
            if not errors:
                try:
                    (
                        self.ready,
                        self.connect,
                        self.bt,
                    ) = await self.hass.async_add_executor_job(
                        discovery.verify,
                        self.path,
                        self.staged,
                        host,
                        port,
                        self.use_wake,
                    )
                except Exception as error:  # noqa: BLE001
                    reason = "verify_failed"
                    if isinstance(error, link.Refused):
                        if error.reason:
                            reason = error.reason
                        elif str(error) in ("no_remote", "adapter", "need_pair"):
                            reason = str(error)
                    _LOGGER.warning(
                        "Verification failed (%s, %s)",
                        reason,
                        type(error.__cause__ or error).__name__,
                    )
                    errors["base"] = reason
                    self.pairing = 0
                    self.connect = port
                else:
                    return await self.async_step_confirm()
        number = selector.NumberSelector(
            {"min": 1024, "max": 65535, "mode": "box", "step": 1}
        )
        fields = {}
        if not self.host:
            fields[vol.Required("host")] = str
        for key, value in [
            ("connect_port", self.connect),
            ("pairing_port", self.pairing),
        ]:
            fields[vol.Optional(key, **({"default": value} if value else {}))] = number
        fields[vol.Optional("code")] = selector.TextSelector({"type": "password"})
        fields[vol.Optional("search_again", default=False)] = selector.BooleanSelector()
        return self.async_show_form(
            step_id="pair",
            data_schema=vol.Schema(fields),
            errors=errors,
            description_placeholders={"host": self.host or "Manual setup"},
        )

    async def async_step_confirm(self, user_input=None):
        errors = {}
        fields = {}
        note = "Keep current ESP32 settings"
        if self.bt:
            tv, remotes = self.bt
            note = f"Experimental BLE wake. Device ending in {tv[-5:]} → {self.pending['wake_button']}. The ESP32 restarts when its assignment changes."
            if len(remotes) > 1:
                fields[vol.Required("remote")] = vol.In(
                    {
                        str(i): f"Bluetooth remote {i + 1} · {r[-8:]}"
                        for i, r in enumerate(remotes)
                    }
                )
            else:
                note += f" Remote ending in {remotes[0][-5:]}."
        if user_input is not None:
            if self.conflict() or errors_for(
                self.hass,
                self.pending,
                self.existing.entry_id if self.existing else None,
            ):
                return self.async_abort(reason="already_configured")
            if self.bt:
                try:
                    ok = await discovery.assign(
                        self.hass,
                        self.pending.get("wake_button", ""),
                        self.target_id,
                        tv,
                        remotes[int(user_input.get("remote", "0"))],
                    )
                except Exception as error:  # noqa: BLE001
                    _LOGGER.warning("ESPHome setup failed (%s)", type(error).__name__)
                    ok = False
                if not ok:
                    errors["base"] = "assign_failed"
            if not errors:
                primary = not any(
                    e != self.existing
                    and e.options.get("native_adb")
                    and e.options.get("mqtt_controls", True)
                    for e in self.hass.config_entries.async_entries(DOMAIN)
                )
                self.pending.update(
                    connect_port=self.connect, adb_host=self.host, mqtt_controls=primary
                )
                await self.hass.async_add_executor_job(
                    discovery.persist, self.path, self.ready
                )
                return self.finish()
        return self.async_show_form(
            step_id="confirm",
            data_schema=vol.Schema(fields),
            errors=errors,
            description_placeholders={
                "host": self.host,
                "target": f"{self.ready.get('product', ['Android TV'])[0]} · {note}",
            },
        )


class EddieFlow(Setup, config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return EddieOptions()

    async def async_step_user(self, user_input=None):
        values = dict(user_input or {})
        errors = {}
        if user_input is not None:
            errors = errors_for(self.hass, values)
            if not values.get("room", "").strip():
                errors["room"] = "blank"
            if not errors:
                return await self.start(values)
        elif not self._async_current_entries():
            for key in ("remote", "wake_button", "mqtt_uptime"):
                domain = FIELDS[key][0]
                ids = [
                    s.entity_id
                    for s in self.hass.states.async_all(domain)
                    if valid(self.hass, key, s.entity_id)
                    and (
                        key == "remote"
                        or s.entity_id.endswith(
                            "wake_xiaomi_ble"
                            if key == "wake_button"
                            else "eddie_tv_xiaomi_uptime"
                        )
                    )
                ]
                if len(ids) == 1:
                    values[key] = ids[0]
        else:
            values["room"] = ""
        return self.async_show_form(
            step_id="user", data_schema=schema(self.hass, True, values), errors=errors
        )


class EddieOptions(Setup, config_entries.OptionsFlowWithReload):
    async def async_step_init(self, user_input=None):
        self.existing = self.config_entry
        errors = {}
        if user_input is not None:
            values = dict(user_input)
            if values.get("native_adb"):
                values.pop("adb_entity", None)
            errors = errors_for(self.hass, values, self.existing.entry_id)
            if not errors:
                return await self.start(values)
        return self.async_show_form(
            step_id="init",
            errors=errors,
            data_schema=schema(
                self.hass, False, user_input or self.config_entry.options
            ),
        )
