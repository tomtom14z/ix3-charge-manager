"""UI configuration: source entity selection, no BMW credentials required."""

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector
from .const import DEFAULTS, DOMAIN, ENTITY_KEYS


def schema(defaults):
    def entity(key, domains, required=True):
        field = vol.Required if required else vol.Optional
        opts = {"default": defaults[key]} if defaults.get(key) else {}
        return field(key, **opts), selector.EntitySelector(selector.EntitySelectorConfig(domain=domains))

    fields = {}
    for key, domains, required in (
        ("soc_entity", ["sensor"], True),
        ("power_entity", ["sensor"], True),
        ("energy_entity", ["sensor"], True),
        ("connected_entity", ["binary_sensor"], True),
        ("pause_entity", ["switch"], True),
        ("soc_timestamp_entity", ["sensor"], False),
    ):
        marker, field = entity(key, domains, required)
        fields[marker] = field
    fields[
        vol.Optional("soc_timestamp_attribute", default=defaults.get("soc_timestamp_attribute", "timestamp"))
    ] = str
    for key in ("pause_when_on", "dedicated_charger"):
        fields[vol.Required(key, default=defaults.get(key, DEFAULTS[key]))] = bool
    for key, lo, hi, step in (
        ("capacity_kwh", 20, 120, 0.1),
        ("efficiency", 0.5, 1, 0.01),
        ("planning_power_kw", 1, 11, 0.1),
        ("margin_minutes", 0, 120, 1),
        ("max_estimation_minutes", 5, 240, 1),
        ("telemetry_timeout_seconds", 30, 600, 1),
    ):
        fields[vol.Required(key, default=defaults.get(key, DEFAULTS[key]))] = selector.NumberSelector(
            selector.NumberSelectorConfig(min=lo, max=hi, step=step, mode=selector.NumberSelectorMode.BOX)
        )
    return vol.Schema(fields)


def errors_for(hass, data):
    for key in ENTITY_KEYS:
        if data.get(key) and hass.states.get(data[key]) is None:
            return {"base": "entity_missing"}
    values = [data[k] for k in ENTITY_KEYS if data.get(k)]
    if len(set(values)) != len(values):
        return {"base": "duplicate_entity"}
    return {}


class ChargeConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = errors_for(self.hass, user_input) if user_input is not None else {}
        if user_input is not None and not errors:
            for entry in self._async_current_entries():
                if {**entry.data, **entry.options}.get("pause_entity") == user_input["pause_entity"]:
                    return self.async_abort(reason="already_configured")
            return self.async_create_entry(title=DEFAULTS["name"], data=user_input)
        return self.async_show_form(step_id="user", data_schema=schema(user_input or DEFAULTS), errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return ChargeOptionsFlow()


class ChargeOptionsFlow(config_entries.OptionsFlow):
    async def async_step_init(self, user_input=None):
        errors = errors_for(self.hass, user_input) if user_input is not None else {}
        if user_input is not None and not errors:
            for entry in self.hass.config_entries.async_entries(DOMAIN):
                if (
                    entry.entry_id != self.config_entry.entry_id
                    and {**entry.data, **entry.options}.get("pause_entity") == user_input["pause_entity"]
                ):
                    errors = {"base": "charger_in_use"}
                    break
            if not errors:
                return self.async_create_entry(title="", data=user_input)
        defaults = {**DEFAULTS, **self.config_entry.data, **self.config_entry.options, **(user_input or {})}
        return self.async_show_form(step_id="init", data_schema=schema(defaults), errors=errors)
