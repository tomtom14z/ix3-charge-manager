"""Serve the bundled card and add a sidebar page, without editing user YAML."""

import asyncio
from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN, VERSION

ASSET_URL = f"/{DOMAIN}/assets"
MODULE_URL = f"{ASSET_URL}/ix3-charge-card.js?v={VERSION}"
FRONTEND_KEY = f"{DOMAIN}_frontend"
ENTITY_DOMAINS = {
    **dict.fromkeys(
        (
            "status",
            "estimated_soc",
            "remaining_minutes",
            "planned_start",
            "planned_end",
            "learning_coverage",
            "measurement_age",
            "prediction_error",
            "eta_70",
            "eta_80",
            "eta_90",
            "eta_100",
        ),
        "sensor",
    ),
    "target": "number",
    "reserve": "number",
    "mode": "select",
    "control": "switch",
    "departure": "datetime",
}


def panel_path(entry_id):
    return f"ix3-charge-{entry_id}"


def entity_map(hass, entry_id):
    """Use registry identity so entity renames and multiple cars remain safe."""
    registry = er.async_get(hass)
    return {
        key: entity_id
        for key, domain in ENTITY_DOMAINS.items()
        if (entity_id := registry.async_get_entity_id(domain, DOMAIN, f"{entry_id}_{key}"))
    }


async def async_setup_frontend(hass, entry):
    state = hass.data.setdefault(FRONTEND_KEY, {"lock": asyncio.Lock(), "registered": False})
    async with state["lock"]:
        if not state["registered"]:
            await hass.http.async_register_static_paths(
                [
                    StaticPathConfig(ASSET_URL, str(Path(__file__).parent / "frontend"), True),
                ]
            )
            frontend.add_extra_js_url(hass, MODULE_URL)
            state["registered"] = True
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=panel_path(entry.entry_id),
        webcomponent_name="ix3-charge-panel",
        sidebar_title="iX3 Recharge",
        sidebar_icon="mdi:car-electric",
        module_url=MODULE_URL,
        config={"entry_id": entry.entry_id},
        require_admin=False,
    )


def async_remove_frontend(hass, entry):
    # Routes and the shared module stay registered until HA stops. This avoids
    # duplicate HTTP routes on reload; only the entry-specific sidebar is removed.
    frontend.async_remove_panel(hass, panel_path(entry.entry_id), warn_if_unknown=False)
