"""Shared entity identity and device grouping."""

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .const import DOMAIN, VERSION
from .frontend import panel_path


class ChargeEntity(CoordinatorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, key):
        super().__init__(coordinator)
        self.key = key
        self._attr_unique_id = f"{coordinator.entry.entry_id}_{key}"
        # Stable initial IDs keep the bundled YAML usable in any HA language.
        # The entity registry still honours user renames and handles collisions.
        self.entity_id = f"{self._entity_domain}.ix3_charge_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.entry.entry_id)},
            name=coordinator.entry.title,
            manufacturer="Community",
            model="Superviseur BMW / V2C",
            sw_version=VERSION,
            configuration_url=f"homeassistant://{panel_path(coordinator.entry.entry_id)}",
        )
