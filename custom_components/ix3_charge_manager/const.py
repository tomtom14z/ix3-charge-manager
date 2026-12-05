"""Constants for the local charge supervisor."""

DOMAIN = "ix3_charge_manager"
VERSION = "0.1.1"
PLATFORMS = ["sensor", "number", "select", "switch", "datetime"]
DEFAULTS = {
    "name": "iX3 Charge Manager",
    "capacity_kwh": 74.0,
    "efficiency": 0.90,
    "planning_power_kw": 7.4,
    "margin_minutes": 20,
    "max_estimation_minutes": 120,
    "telemetry_timeout_seconds": 180,
    "pause_when_on": True,
    "dedicated_charger": False,
    "soc_timestamp_attribute": "timestamp",
}
ENTITY_KEYS = (
    "soc_entity",
    "soc_timestamp_entity",
    "power_entity",
    "energy_entity",
    "connected_entity",
    "pause_entity",
)
MODES = ["immediate", "departure", "paused"]
