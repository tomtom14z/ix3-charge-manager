"""Live charge estimates, milestones and transparent learning diagnostics."""

from homeassistant.components.sensor import SensorEntity, SensorDeviceClass, SensorStateClass
from homeassistant.const import EntityCategory
from homeassistant.util import dt as dt_util
from .const import DOMAIN
from .entity import ChargeEntity
from .frontend import entity_map

STATUS = [
    "observation",
    "disconnected",
    "charging",
    "charging_reserve",
    "scheduled",
    "target_reached",
    "manual_pause",
    "departure_missing",
    "departure_expired",
    "target_unreachable",
    "waiting_measurement",
    "measurement_too_old",
    "measurement_timestamp_missing",
    "connection_unknown",
    "telemetry_stale",
    "pause_unavailable",
    "invalid_meter",
    "meter_reset",
    "meter_jump",
    "telemetry_gap",
    "command_failed",
]


async def async_setup_entry(hass, entry, async_add_entities):
    c = hass.data[DOMAIN][entry.entry_id]
    keys = [
        "status",
        "estimated_soc",
        "remaining_minutes",
        "planned_start",
        "planned_end",
        "learning_coverage",
        "measurement_age",
        "prediction_error",
    ]
    async_add_entities(
        [ChargeSensor(c, key) for key in keys] + [ChargeSensor(c, f"eta_{pct}") for pct in (70, 80, 90, 100)]
    )


class ChargeSensor(ChargeEntity, SensorEntity):
    _entity_domain = "sensor"

    def __init__(self, coordinator, key):
        super().__init__(coordinator, key)
        if key in ("estimated_soc", "learning_coverage", "prediction_error"):
            self._attr_native_unit_of_measurement = "%"
            self._attr_suggested_display_precision = 1
        if key == "estimated_soc":
            self._attr_device_class = SensorDeviceClass.BATTERY
        if key in ("remaining_minutes", "measurement_age"):
            self._attr_native_unit_of_measurement = "min"
            self._attr_suggested_display_precision = 0
            self._attr_device_class = SensorDeviceClass.DURATION
        if key.startswith("eta_") or key in ("planned_start", "planned_end"):
            self._attr_device_class = SensorDeviceClass.TIMESTAMP
        elif key == "status":
            self._attr_device_class = SensorDeviceClass.ENUM
            self._attr_options = STATUS
        else:
            self._attr_state_class = SensorStateClass.MEASUREMENT
        if key in ("learning_coverage", "measurement_age", "prediction_error"):
            self._attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def native_value(self):
        c = self.coordinator
        soc = c.session.estimate()
        if self.key == "status":
            return c.plan.status
        if self.key == "estimated_soc":
            return round(soc, 1) if soc is not None else None
        if self.key == "remaining_minutes":
            return round(c.plan.remaining_minutes, 1) if c.plan.remaining_minutes is not None else None
        if self.key == "planned_start":
            return c.plan.start_at
        if self.key == "planned_end":
            return c.plan.end_at
        if self.key == "learning_coverage":
            return c.curve.coverage(soc, c.settings["target"]) if soc is not None else 0
        if self.key == "measurement_age":
            return (
                round((dt_util.utcnow() - c.measured_at).total_seconds() / 60, 1) if c.measured_at else None
            )
        if self.key == "prediction_error":
            return c.session.soc_error
        if self.key.startswith("eta_"):
            return c.eta(int(self.key.split("_")[1]))
        return None

    @property
    def extra_state_attributes(self):
        c = self.coordinator
        if self.key == "status":
            return {
                "charge_manager_entry_id": c.entry.entry_id,
                "ui_entities": entity_map(self.hass, c.entry.entry_id) if self.hass else {},
                "actual_charging": bool(
                    c.telemetry_ok
                    and c.power_kw
                    and c.power_kw > 0.2
                    and c._state("connected_entity").state == "on"
                ),
                "connected": c._state("connected_entity").state
                if c._state("connected_entity")
                else "unknown",
                "estimate_valid": bool(
                    not c.fault
                    and not c.session.fault
                    and c.session.extrapolation_valid(dt_util.utcnow(), c.config["max_estimation_minutes"])
                ),
                "control_enabled": c.enabled,
                "recommended_action": c.plan.action,
                "fault": c.fault or c.session.fault,
                "late_minutes": round(c.plan.late_minutes, 1),
                "restart_requires_rearming": True,
            }
        if self.key == "estimated_soc":
            return {
                "measured_soc": c.measured_soc,
                "measured_at": c.measured_at.isoformat() if c.measured_at else None,
                "source": "meter_model" if c.session.anchor else "waiting",
                "power_kw": c.power_kw,
                "target": c.settings["target"],
                "quality": "provisional"
                if c.curve.coverage(c.session.estimate() or 0, c.settings["target"]) < 100
                else "learned",
                "measurement_age_minutes": (dt_util.utcnow() - c.measured_at).total_seconds() / 60
                if c.measured_at
                else None,
            }
        if self.key == "learning_coverage":
            return {
                "samples_per_band": {k: len(v) for k, v in c.curve.bins.items()},
                "coverage_is_not_accuracy": True,
            }
        if self.key.startswith("eta_"):
            return {
                "conditional_continuous_charge": True,
                "above_selected_target": int(self.key.split("_")[1]) > c.settings["target"],
                "assumed_power_kw": getattr(c, "forecast_power", None),
                "includes_finish_margin": False,
                "tail_unlearned": int(self.key.split("_")[1]) == 100 and len(c.curve.bins["95"]) < 3,
            }
        return None
