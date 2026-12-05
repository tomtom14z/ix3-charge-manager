"""Read existing HA entities, persist learning and supervise the EVSE."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
import logging

from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import (
    async_call_later,
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .const import DEFAULTS, DOMAIN, ENTITY_KEYS
from .model import ChargeCurve, Plan, Session, finite_number, plan_charge

_LOGGER = logging.getLogger(__name__)


def parse_timestamp(value):
    """Accept timezone-aware ISO timestamps and epoch seconds/milliseconds."""
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc) if value.tzinfo else None
    number = finite_number(value)
    if number is not None:
        try:
            return datetime.fromtimestamp(number / 1000 if number > 1e11 else number, timezone.utc)
        except (ValueError, OSError, OverflowError):
            return None
    if isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return parsed.astimezone(timezone.utc) if parsed.tzinfo else None
        except ValueError:
            pass
    return None


def read_quantity(state, unit_map):
    if state is None:
        return None
    number = finite_number(state.state)
    factor = unit_map.get(state.attributes.get("unit_of_measurement"))
    return number * factor if number is not None and factor is not None else None


class ChargeCoordinator(DataUpdateCoordinator):
    def __init__(self, hass, entry):
        super().__init__(hass, _LOGGER, name=DOMAIN, config_entry=entry)
        self.entry = entry
        self.config = {**DEFAULTS, **entry.data, **entry.options}
        self.store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}", serialize_in_event_loop=True)
        self.settings = {"target": 80.0, "reserve": 40.0, "mode": "immediate", "departure": None}
        self.forecast_power = self.config["planning_power_kw"]
        self.enabled = False  # Deliberately never restored from disk.
        self.curve = ChargeCurve(self.config["capacity_kwh"], self.config["efficiency"])
        self.session = Session(self.curve)
        self.plan = Plan(None, "observation")
        self.fault = None
        self.power_kw = None
        self.measured_soc = None
        self.measured_at = None
        self.telemetry_ok = False
        self.last_command = None
        self.last_command_at = None
        self.command_failed = False
        self.pause_verified_at = None
        self.last_event_signature = None
        self.lock = asyncio.Lock()
        self.cancel_debounce = None
        self.closed = False

    async def async_initialize(self):
        saved = await self.store.async_load() or {}
        self.settings.update(saved.get("settings", {}))
        self.settings["target"] = max(10, min(100, float(self.settings["target"])))
        self.settings["reserve"] = max(10, min(90, float(self.settings["reserve"])))
        if self.settings["mode"] not in ("immediate", "departure", "paused"):
            self.settings["mode"] = "paused"
        self.curve = ChargeCurve(self.config["capacity_kwh"], self.config["efficiency"], saved.get("curve"))
        self.session = Session(self.curve)
        entities = [self.config[k] for k in ENTITY_KEYS if self.config.get(k)]
        self.entry.async_on_unload(async_track_state_change_event(self.hass, entities, self._source_event))
        self.entry.async_on_unload(async_track_time_interval(self.hass, self._timer, timedelta(seconds=15)))
        await self.async_tick()

    @callback
    def _source_event(self, event):
        # Coalesce source entity updates produced by one BMW/V2C refresh.
        if self.cancel_debounce:
            self.cancel_debounce()
        self.cancel_debounce = async_call_later(self.hass, 0.5, self._timer)

    async def _timer(self, _now):
        self.cancel_debounce = None
        if not self.closed:
            await self.async_tick()

    def _snapshot(self):
        return {"settings": dict(self.settings), "curve": self.curve.export()}

    async def async_close(self):
        self.closed = True
        if self.cancel_debounce:
            self.cancel_debounce()
        async with self.lock:
            await self.store.async_save(self._snapshot())

    async def async_setting(self, key, value):
        if key == "target" and value != self.settings[key]:
            self.session.reached = False
        self.settings[key] = value
        self.store.async_delay_save(self._snapshot, 5)
        await self.async_tick()

    async def async_enable(self, enabled):
        if enabled:
            if not self.config["dedicated_charger"]:
                raise HomeAssistantError("Confirmer la borne dédiée à cette iX3 dans les options.")
            if not (self.config.get("soc_timestamp_entity") or self.config.get("soc_timestamp_attribute")):
                raise HomeAssistantError("Configurer un horodatage de mesure BMW avant le pilotage.")
        self.enabled = enabled
        await self.async_tick()

    def _state(self, key):
        entity_id = self.config.get(key)
        return self.hass.states.get(entity_id) if entity_id else None

    def _source_timestamp(self, soc_state):
        timestamp_state = self._state("soc_timestamp_entity")
        if self.config.get("soc_timestamp_entity"):
            return parse_timestamp(timestamp_state.state) if timestamp_state else None
        return (
            parse_timestamp(soc_state.attributes.get(self.config.get("soc_timestamp_attribute", "")))
            if soc_state
            else None
        )

    async def async_tick(self):
        async with self.lock:
            if self.closed:
                return
            now = dt_util.utcnow()
            connected = self._state("connected_entity")
            power = self._state("power_entity")
            energy = self._state("energy_entity")
            soc = self._state("soc_entity")
            pause = self._state("pause_entity")
            self.power_kw = read_quantity(power, {"W": 0.001, "kW": 1})
            energy_kwh = read_quantity(energy, {"Wh": 0.001, "kWh": 1})
            self.measured_soc = finite_number(soc.state) if soc else None
            self.measured_at = self._source_timestamp(soc)
            self.fault = None
            is_connected = connected is not None and connected.state == "on"
            if connected is None or connected.state not in ("on", "off"):
                self.fault = "connection_unknown"
            elif is_connected:
                if self.power_kw is None or energy_kwh is None:
                    self.fault = "invalid_meter"
                else:
                    for state in (power, energy):
                        reported = getattr(state, "last_reported", state.last_updated)
                        if (now - reported).total_seconds() > self.config["telemetry_timeout_seconds"]:
                            self.fault = "telemetry_stale"
                if pause is None or pause.state not in ("on", "off"):
                    self.fault = "pause_unavailable"

            self.telemetry_ok = self.fault is None and is_connected
            if self.fault:
                # Retain physical connection knowledge when only meter data failed,
                # so the planner can request a pause rather than do nothing.
                self.session.invalidate(self.fault)
                self.session.connected = is_connected or self.fault == "connection_unknown"
            else:
                self.session.add_meter(now, is_connected, energy_kwh, self.power_kw)
                if is_connected:
                    self.session.accept_soc(self.measured_soc, self.measured_at, now)
                    if self.measured_at is None:
                        self.fault = "measurement_timestamp_missing"

            # A paused session uses the configured expected power; an active one
            # uses an EMA so transient household loads don't move the ETA wildly.
            if self.power_kw is not None and self.power_kw > 0.5 and is_connected:
                self.smoothed_power = (
                    0.85 * getattr(self, "smoothed_power", self.power_kw) + 0.15 * self.power_kw
                )
            elif not is_connected:
                self.smoothed_power = self.config["planning_power_kw"]
            forecast_power = (
                getattr(self, "smoothed_power", self.config["planning_power_kw"])
                if self.power_kw and self.power_kw > 0.5
                else self.config["planning_power_kw"]
            )
            estimated_soc = self.session.estimate()
            if self.power_kw and self.power_kw > 0.5 and estimated_soc is not None:
                # The learned tail factor describes power relative to the session
                # peak; recover a base power to avoid applying taper twice.
                forecast_power /= self.curve.power_factor(estimated_soc)
            self.forecast_power = max(0.5, min(11.0, forecast_power))
            self.plan = plan_charge(
                now=now,
                session=self.session,
                enabled=self.enabled,
                mode=self.settings["mode"],
                target=self.settings["target"],
                reserve=self.settings["reserve"],
                departure=parse_timestamp(self.settings["departure"]),
                power_kw=self.forecast_power,
                margin_minutes=self.config["margin_minutes"],
                max_estimation_minutes=self.config["max_estimation_minutes"],
                fault=self.fault,
            )
            if self.plan.action:
                await self._apply(self.plan.action, now, pause)
            if self.command_failed:
                self.plan.status = "command_failed"
            self.store.async_delay_save(self._snapshot, 30)
            self.async_set_updated_data({"updated_at": now.isoformat()})
            # State transitions are also available for user-written notifications.
            signature = (self.plan.status, self.enabled)
            if signature != self.last_event_signature:
                self.hass.bus.async_fire(
                    f"{DOMAIN}_state",
                    {
                        "entry_id": self.entry.entry_id,
                        "status": self.plan.status,
                        "control_enabled": self.enabled,
                        "soc": self.session.estimate(),
                        "target": self.settings["target"],
                    },
                )
                self.last_event_signature = signature

    async def _apply(self, action, now, pause_state):
        wants_paused = action == "pause"
        desired_on = wants_paused == self.config["pause_when_on"]
        desired = "on" if desired_on else "off"
        # Never resume into a missing or unknown switch state.
        if action == "resume" and (pause_state is None or pause_state.state not in ("on", "off")):
            self.command_failed = True
            return
        if pause_state and pause_state.state == desired:
            self.command_failed = False
            if wants_paused and self.power_kw is not None and self.power_kw > 0.2:
                if self.pause_verified_at is None:
                    self.pause_verified_at = now
                elif (now - self.pause_verified_at).total_seconds() > 90:
                    self.command_failed = True
            else:
                self.pause_verified_at = None
            return
        self.pause_verified_at = None
        if (
            self.last_command == desired
            and self.last_command_at
            and (now - self.last_command_at).total_seconds() < 30
        ):
            return
        self.last_command, self.last_command_at = desired, now
        try:
            await self.hass.services.async_call(
                "switch",
                "turn_on" if desired_on else "turn_off",
                {"entity_id": self.config["pause_entity"]},
                blocking=True,
            )
            self.command_failed = False
        except (HomeAssistantError, TimeoutError):
            self.command_failed = True
            _LOGGER.warning("Échec de commande de la borne; nouvelle tentative limitée à 30 s")

    def eta(self, target):
        soc = self.session.estimate()
        if soc is None or not self.session.connected or self.fault or self.session.fault:
            return None
        now = dt_util.utcnow()
        if not self.session.extrapolation_valid(now, self.config["max_estimation_minutes"]):
            return None
        duration = self.curve.minutes(soc, target, self.forecast_power)
        # Milestones above the selected target are conditional projections only.
        start = max(now, self.plan.start_at) if self.plan.start_at else now
        return start + timedelta(minutes=duration)
