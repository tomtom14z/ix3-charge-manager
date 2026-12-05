"""Persistent charge target and immediate reserve."""

from homeassistant.components.number import NumberEntity, NumberMode
from .const import DOMAIN
from .entity import ChargeEntity


async def async_setup_entry(hass, entry, async_add_entities):
    c = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([ChargeNumber(c, "target"), ChargeNumber(c, "reserve")])


class ChargeNumber(ChargeEntity, NumberEntity):
    _entity_domain = "number"
    _attr_native_min_value = 10
    _attr_native_step = 1
    _attr_native_unit_of_measurement = "%"
    _attr_mode = NumberMode.SLIDER
    _attr_icon = "mdi:battery-charging"

    def __init__(self, coordinator, key):
        super().__init__(coordinator, key)
        self._attr_native_max_value = 100 if key == "target" else 90

    @property
    def native_value(self):
        return self.coordinator.settings[self.key]

    async def async_set_native_value(self, value):
        await self.coordinator.async_setting(self.key, value)
