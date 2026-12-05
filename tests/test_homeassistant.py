"""Exercise the adapter against a real Home Assistant 2025.12 runtime."""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from custom_components.ix3_charge_manager.coordinator import ChargeCoordinator, parse_timestamp, read_quantity
from custom_components.ix3_charge_manager.config_flow import schema, errors_for
from custom_components.ix3_charge_manager.const import DEFAULTS
from custom_components.ix3_charge_manager.sensor import ChargeSensor

T = datetime(2026, 12, 5, 20, tzinfo=timezone.utc)
DATA = {
    **DEFAULTS,
    "soc_entity": "sensor.bmw_soc",
    "power_entity": "sensor.v2c_power",
    "energy_entity": "sensor.v2c_energy",
    "connected_entity": "binary_sensor.v2c_connected",
    "pause_entity": "switch.v2c_pause",
    "dedicated_charger": True,
}


@pytest.fixture
async def rig(tmp_path, monkeypatch):
    hass = HomeAssistant(str(tmp_path))
    monkeypatch.setattr("homeassistant.util.dt.utcnow", lambda: T)
    entry = SimpleNamespace(
        entry_id="test", title="iX3 Charge Manager", data=DATA, options={}, async_on_unload=MagicMock()
    )
    c = ChargeCoordinator(hass, entry)
    c.store = SimpleNamespace(
        async_load=AsyncMock(return_value=None), async_delay_save=MagicMock(), async_save=AsyncMock()
    )
    hass.states.async_set("sensor.bmw_soc", "50", {"unit_of_measurement": "%", "timestamp": T.isoformat()})
    hass.states.async_set("sensor.v2c_power", "7400", {"unit_of_measurement": "W"})
    hass.states.async_set("sensor.v2c_energy", "1", {"unit_of_measurement": "kWh"})
    hass.states.async_set("binary_sensor.v2c_connected", "on")
    hass.states.async_set("switch.v2c_pause", "off")
    calls = []

    async def turn_on(call):
        calls.append("on")
        hass.states.async_set("switch.v2c_pause", "on")

    async def turn_off(call):
        calls.append("off")
        hass.states.async_set("switch.v2c_pause", "off")

    hass.services.async_register("switch", "turn_on", turn_on)
    hass.services.async_register("switch", "turn_off", turn_off)
    yield hass, c, calls
    c.closed = True
    if c.cancel_debounce:
        c.cancel_debounce()
    await hass.async_stop(force=True)


async def test_no_device_writes_in_observation(rig):
    _, c, calls = rig
    c.settings["target"] = 40
    await c.async_tick()
    assert calls == []
    assert c.plan.status == "observation"


async def test_target_calls_pause_and_never_resumes_when_latched(rig):
    hass, c, calls = rig
    c.settings["target"] = 50
    await c.async_enable(True)
    assert calls == ["on"]
    assert c.plan.status == "target_reached"
    await c.async_tick()
    assert calls == ["on"]
    await c.async_enable(False)
    assert hass.states.get("switch.v2c_pause").state == "on"
    assert calls == ["on"]


async def test_inverse_charging_enabled_switch_polarity(rig):
    hass, c, calls = rig
    c.config["pause_when_on"] = False
    hass.states.async_set("switch.v2c_pause", "on")
    c.settings["target"] = 50
    await c.async_enable(True)
    assert calls == ["off"]


async def test_unknown_connection_requests_pause_not_resume(rig):
    hass, c, calls = rig
    hass.states.async_set("binary_sensor.v2c_connected", "unavailable")
    await c.async_enable(True)
    assert calls == ["on"]
    assert c.plan.status == "connection_unknown"


async def test_missing_timestamp_blocks_charge(rig):
    hass, c, calls = rig
    hass.states.async_set("sensor.bmw_soc", "50", {"unit_of_measurement": "%"})
    await c.async_enable(True)
    assert calls == ["on"]
    assert c.plan.status == "measurement_timestamp_missing"


async def test_missing_power_blocks_charge_and_no_estimate(rig):
    hass, c, calls = rig
    hass.states.async_set("sensor.v2c_power", "unavailable", {"unit_of_measurement": "W"})
    await c.async_enable(True)
    assert calls == ["on"]
    assert c.session.estimate() is None


async def test_unavailable_pause_does_not_resume(rig):
    hass, c, calls = rig
    hass.states.async_set("switch.v2c_pause", "unavailable")
    await c.async_enable(True)
    assert calls == ["on"]  # best effort pause, never turn_off


async def test_freshness_uses_last_reported_not_last_changed(rig, monkeypatch):
    hass, c, calls = rig
    stale_now = hass.states.get("sensor.v2c_power").last_reported + timedelta(minutes=5)
    monkeypatch.setattr("homeassistant.util.dt.utcnow", lambda: stale_now)
    await c.async_enable(True)
    assert calls == ["on"]
    assert c.plan.status == "telemetry_stale"


async def test_control_requires_dedicated_charger(rig):
    _, c, calls = rig
    c.config["dedicated_charger"] = False
    with pytest.raises(HomeAssistantError):
        await c.async_enable(True)
    assert calls == []


async def test_restart_never_restores_control(rig):
    _, c, calls = rig
    c.store.async_load.return_value = {"settings": {"target": 90}, "enabled": True}
    await c.async_initialize()
    assert not c.enabled
    assert c.settings["target"] == 90
    assert calls == []
    assert "enabled" not in c._snapshot()
    await c.async_close()


async def test_command_error_is_reported_and_throttled(rig):
    hass, c, calls = rig

    async def broken(call):
        calls.append("failed")
        raise HomeAssistantError("simulated")

    hass.services.async_register("switch", "turn_on", broken)
    c.settings["target"] = 40
    await c.async_enable(True)
    await c.async_tick()
    assert calls == ["failed"]
    assert c.plan.status == "command_failed"


async def test_same_charger_entities_schema_and_missing_entities(rig):
    hass, _, _ = rig
    assert schema(DEFAULTS)({k: v for k, v in DATA.items() if k != "name"})["capacity_kwh"] == 74
    assert not errors_for(hass, DATA)
    assert errors_for(hass, {**DATA, "power_entity": "sensor.missing"})
    assert errors_for(hass, {**DATA, "power_entity": "sensor.bmw_soc"})


async def test_sensor_properties_are_valid_in_ha(rig):
    _, c, _ = rig
    await c.async_tick()
    for key in [
        "status",
        "estimated_soc",
        "remaining_minutes",
        "planned_start",
        "planned_end",
        "learning_coverage",
        "measurement_age",
        "prediction_error",
        "eta_70",
        "eta_100",
    ]:
        entity = ChargeSensor(c, key)
        assert entity.unique_id
        _ = entity.native_value
        _ = entity.extra_state_attributes


@pytest.mark.parametrize("value", [T.isoformat(), T, T.timestamp(), T.timestamp() * 1000])
def test_source_timestamp_formats(value):
    assert parse_timestamp(value) == T


@pytest.mark.parametrize("value", ["unknown", "2026-12-05T20:00:00", "nan", None, 1e100])
def test_untrustworthy_timestamp_rejected(value):
    assert parse_timestamp(value) is None


def test_units_are_not_silently_guessed():
    assert (
        read_quantity(SimpleNamespace(state="7400", attributes={"unit_of_measurement": "W"}), {"W": 0.001})
        == 7.4
    )
    assert read_quantity(SimpleNamespace(state="7400", attributes={}), {"W": 0.001}) is None
