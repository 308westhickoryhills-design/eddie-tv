"""One local dashboard module shared by all configured rooms."""

from pathlib import Path

from homeassistant.components import frontend
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import Platform
from homeassistant.helpers import config_validation as cv

DOMAIN = "eddie_tv"
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
PLATFORMS = [Platform.SENSOR]
PATH = "/eddie_tv_assets/room.js"
URL = PATH + "?v=0150"


async def async_setup(hass, config):
    path = Path(__file__).parent / "www" / "room.js"
    await hass.http.async_register_static_paths(
        [StaticPathConfig(PATH, str(path), False)]
    )
    from .controller import install

    hass.data[DOMAIN] = set()
    hass.data["eddie_tv_units"] = {}
    install(hass)
    return True


async def async_setup_entry(hass, entry):
    from .controller import Unit

    if entry.options.get("native_adb"):
        unit = Unit(hass, entry)
        hass.data["eddie_tv_units"][entry.entry_id] = unit

        def remove_unit():
            unit.close()
            hass.data["eddie_tv_units"].pop(entry.entry_id, None)

        entry.async_on_unload(remove_unit)
        await unit.start()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    active = hass.data[DOMAIN]
    if not active:
        frontend.add_extra_js_url(hass, URL)
    active.add(entry.entry_id)
    return True


async def async_unload_entry(hass, entry):
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    active = hass.data[DOMAIN]
    active.discard(entry.entry_id)
    if not active:
        frontend.remove_extra_js_url(hass, URL)
    return True


async def async_remove_entry(hass, entry):
    from .controller import keyfile
    from .names import release

    release(hass, entry)
    await hass.async_add_executor_job(keyfile(hass, entry).unlink, True)
