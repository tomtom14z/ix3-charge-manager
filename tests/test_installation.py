"""Install the custom component in an isolated HA configuration directory."""

from pathlib import Path
import shutil
from unittest.mock import AsyncMock

from homeassistant import loader
from homeassistant.auth import auth_manager_from_config
from homeassistant.components.frontend import DATA_PANELS, DATA_EXTRA_MODULE_URL
from homeassistant.config_entries import ConfigEntries
from homeassistant.core import HomeAssistant
from homeassistant.helpers import frame
from homeassistant.helpers import (
    entity_registry,
    device_registry,
    area_registry,
    floor_registry,
    label_registry,
)

from custom_components.ix3_charge_manager.const import DEFAULTS, DOMAIN
from custom_components.ix3_charge_manager.frontend import MODULE_URL, panel_path


async def test_ui_install_entities_reload_and_unload(tmp_path, monkeypatch):
    monkeypatch.setattr("homeassistant.components.http.async_get_source_ip", AsyncMock(return_value="127.0.0.1"))
    root = Path(__file__).parents[1]
    shutil.copytree(
        root / "custom_components",
        tmp_path / "custom_components",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    hass = HomeAssistant(str(tmp_path))
    loader.async_setup(hass)
    frame.async_setup(hass)
    hass.config_entries = ConfigEntries(hass, {})
    await hass.config_entries.async_initialize()
    for registry in (floor_registry, label_registry, area_registry, device_registry, entity_registry):
        await registry.async_load(hass)
    hass.auth = await auth_manager_from_config(hass, [{"type": "homeassistant"}], [])
    states = {
        "sensor.bmw_soc": ("50", {"unit_of_measurement": "%"}),
        "sensor.v2c_power": ("0", {"unit_of_measurement": "W"}),
        "sensor.v2c_energy": ("0", {"unit_of_measurement": "kWh"}),
        "binary_sensor.v2c_connected": ("off", {}),
        "switch.v2c_pause": ("off", {}),
    }
    for key, (state, attributes) in states.items():
        hass.states.async_set(key, state, attributes)
    try:
        form = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
        assert form["type"] == "form", form
        data = {k: v for k, v in DEFAULTS.items() if k != "name"}
        data.update(
            soc_entity="sensor.bmw_soc",
            power_entity="sensor.v2c_power",
            energy_entity="sensor.v2c_energy",
            connected_entity="binary_sensor.v2c_connected",
            pause_entity="switch.v2c_pause",
        )
        result = await hass.config_entries.flow.async_configure(form["flow_id"], data)
        assert result["type"] == "create_entry", result
        await hass.async_block_till_done()
        entry = result["result"]
        assert entry.state.value == "loaded"
        own = [
            s
            for s in hass.states.async_all()
            if s.entity_id.startswith(
                (
                    "sensor.ix3_charge_",
                    "number.ix3_charge_",
                    "switch.ix3_charge_",
                    "select.ix3_charge_",
                    "datetime.ix3_charge_",
                )
            )
        ]
        assert len(own) == 17, [s.entity_id for s in own]
        assert hass.states.get("switch.ix3_charge_control").state == "off"
        assert hass.states.get("number.ix3_charge_target").state == "80.0"
        sidebar_path = panel_path(entry.entry_id)
        panel = hass.data[DATA_PANELS][sidebar_path]
        assert panel.sidebar_title == "iX3 Recharge"
        assert panel.config["entry_id"] == entry.entry_id
        assert MODULE_URL in hass.data[DATA_EXTRA_MODULE_URL].urls
        status = hass.states.get("sensor.ix3_charge_status")
        assert len(status.attributes["ui_entities"]) == 17
        assert status.attributes["actual_charging"] is False
        assert status.attributes["estimate_valid"] is False
        registry = entity_registry.async_get(hass)
        registry.async_update_entity("number.ix3_charge_target", new_entity_id="number.renamed_target")
        await hass.async_block_till_done()
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()
        assert hass.states.get("switch.ix3_charge_control").state == "off"
        assert hass.states.get("sensor.ix3_charge_status").attributes["ui_entities"]["target"] == "number.renamed_target"
        assert sidebar_path in hass.data[DATA_PANELS]
        assert await hass.config_entries.async_unload(entry.entry_id)
        assert sidebar_path not in hass.data[DATA_PANELS]
    finally:
        await hass.async_stop(force=True)
