"""One-off departure date and time, retained across restarts."""

from homeassistant.components.datetime import DateTimeEntity
from homeassistant.util import dt as dt_util
from .const import DOMAIN
from .coordinator import parse_timestamp
from .entity import ChargeEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([ChargeDeparture(hass.data[DOMAIN][entry.entry_id], "departure")])


class ChargeDeparture(ChargeEntity, DateTimeEntity):
    _entity_domain = "datetime"
    _attr_icon = "mdi:calendar-clock"

    @property
    def native_value(self):
        return parse_timestamp(self.coordinator.settings["departure"])

    async def async_set_value(self, value):
        if value.tzinfo is None:
            value = value.replace(tzinfo=dt_util.DEFAULT_TIME_ZONE)
        await self.coordinator.async_setting("departure", dt_util.as_utc(value).isoformat())
