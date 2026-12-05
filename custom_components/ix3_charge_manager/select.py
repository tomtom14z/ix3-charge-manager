"""Charge mode selection."""

from homeassistant.components.select import SelectEntity
from .const import DOMAIN, MODES
from .entity import ChargeEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([ChargeMode(hass.data[DOMAIN][entry.entry_id], "mode")])


class ChargeMode(ChargeEntity, SelectEntity):
    _entity_domain = "select"
    _attr_options = MODES
    _attr_icon = "mdi:ev-station"

    @property
    def current_option(self):
        return self.coordinator.settings["mode"]

    async def async_select_option(self, option):
        await self.coordinator.async_setting("mode", option)
