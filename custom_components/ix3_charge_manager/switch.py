"""Explicit, non-restored arming of the local charge controller."""

from homeassistant.components.switch import SwitchEntity
from .const import DOMAIN
from .entity import ChargeEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([ChargeControl(hass.data[DOMAIN][entry.entry_id], "control")])


class ChargeControl(ChargeEntity, SwitchEntity):
    _entity_domain = "switch"
    _attr_icon = "mdi:robot"

    @property
    def is_on(self):
        return self.coordinator.enabled

    async def async_turn_on(self, **kwargs):
        await self.coordinator.async_enable(True)

    async def async_turn_off(self, **kwargs):
        # Disarming stops issuing commands; it doesn't resume or pause the EVSE.
        await self.coordinator.async_enable(False)
