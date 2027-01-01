"""Room display names and reversible labels for assigned ESPHome buttons."""

from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from .discovery import slot_suffix

MANAGED = "managed_wake_name"


def display_name(hass, entry, sensor_id):
    """Prefer explicit HA names. Keep the entry title as the stable fallback."""
    registry = er.async_get(hass)
    devices = dr.async_get(hass)
    for entity_id in (sensor_id, entry.options["remote"]):
        entity = registry.async_get(entity_id)
        if not entity:
            continue
        device = devices.async_get(entity.device_id) if entity.device_id else None
        if device and device.name_by_user:
            return device.name_by_user
        if entity_id != sensor_id and entity.name:
            return entity.name
        if entity_id != sensor_id and device and device.name:
            return device.name
    return entry.title


def release(hass, entry):
    """Clear only our own unchanged label, even if the entity ID was renamed."""
    old = entry.data.get(MANAGED)
    if old:
        registry = er.async_get(hass)
        button = registry.async_get(old["id"])
        if button and button.name == old["name"]:
            registry.async_update_entity(button.entity_id, name=None)


def sync_button(hass, entry, name):
    """Track ownership by registry UUID, never by the number in a display name."""
    registry = er.async_get(hass)
    old = entry.data.get(MANAGED)
    target = entry.options.get("wake_button")
    button = registry.async_get(target) if target else None
    if button and (
        button.platform != "esphome"
        or button.domain != "button"
        or slot_suffix(button) is None
    ):
        button = None
    if old and (not button or button.id != old["id"]):
        release(hass, entry)
    managed = None
    if button and (
        button.name is None or old == {"id": button.id, "name": button.name}
    ):
        label = f"Wake {name}"
        if button.name != label:
            registry.async_update_entity(button.entity_id, name=label)
        managed = {"id": button.id, "name": label}
    if managed != old:
        data = dict(entry.data)
        data.pop(MANAGED, None)
        if managed:
            data[MANAGED] = managed
        hass.config_entries.async_update_entry(entry, data=data)
