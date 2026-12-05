"""Diagnostic export omits source identifiers, credentials, VIN and location."""

from .const import DOMAIN, VERSION


async def async_get_config_entry_diagnostics(hass, entry):
    c = hass.data[DOMAIN][entry.entry_id]
    return {
        "version": VERSION,
        "status": c.plan.status,
        "control_enabled": c.enabled,
        "target": c.settings["target"],
        "mode": c.settings["mode"],
        "timestamp_source_configured": bool(
            c.config.get("soc_timestamp_entity") or c.config.get("soc_timestamp_attribute")
        ),
        "has_soc_anchor": c.session.anchor is not None,
        "samples_per_band": {k: len(v) for k, v in c.curve.bins.items()},
        "fault": c.fault or c.session.fault,
    }
