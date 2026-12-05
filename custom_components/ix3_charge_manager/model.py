"""Pure, deterministic charging model. No Home Assistant or network dependency.

Meter samples are aligned to BMW *measurement* timestamps, not reception time.
Only real BMW readings train the model. Estimated SoC never trains itself.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from datetime import datetime, timedelta
import math
from statistics import median


def finite_number(value) -> float | None:
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (ValueError, TypeError):
        return None


@dataclass
class Sample:
    at: datetime
    energy: float
    active_seconds: float
    peak_kw: float


@dataclass
class Anchor:
    at: datetime
    soc: float
    energy: float
    active_seconds: float


class ChargeCurve:
    """Rolling local energy slopes and high-SoC delivered-power observations.

    Wide BMW reporting intervals cannot identify a detailed curve: only intervals
    of 3-10 points train bins. Each bin retains the latest 30 observations.
    The high-SoC power factor is empirical and can also reflect load shedding;
    it is a forecast aid, never a guaranteed battery acceptance limit.
    """

    def __init__(self, capacity=74.0, efficiency=0.90, saved=None):
        self.capacity = capacity
        self.efficiency = efficiency
        self.bins = {str(i): [] for i in range(0, 100, 5)}
        for key, rows in (saved or {}).get("bins", {}).items():
            if key in self.bins:
                self.bins[key] = [row for row in rows[-30:] if self._valid(row)]

    @staticmethod
    def _valid(row):
        return (
            isinstance(row, dict)
            and finite_number(row.get("kwh_per_point")) is not None
            and 0.1 < row["kwh_per_point"] < 3
            and finite_number(row.get("power_factor")) is not None
            and 0.1 <= row["power_factor"] <= 1
        )

    def learn(self, before: Anchor, after: Anchor, peak_kw: float):
        gain = after.soc - before.soc
        energy = after.energy - before.energy
        active = after.active_seconds - before.active_seconds
        elapsed = (after.at - before.at).total_seconds()
        if not (3 <= gain <= 10 and 120 <= elapsed <= 10800 and active >= 120):
            return False
        kwh_per_point = energy / gain
        fallback = self.capacity / (100 * self.efficiency)
        if not 0.45 * fallback <= kwh_per_point <= 2.2 * fallback:
            return False
        average_kw = energy * 3600 / active
        if not (0.5 <= average_kw <= 23 and peak_kw >= 0.5):
            return False
        row = {"kwh_per_point": kwh_per_point, "power_factor": max(0.1, min(1.0, average_kw / peak_kw))}
        # A segment informs each overlapping bin, but never invents independent
        # samples per percentage point. Confidence is based on row counts.
        for start in range(0, 100, 5):
            if min(after.soc, start + 5) > max(before.soc, start):
                self.bins[str(start)].append(dict(row))
                self.bins[str(start)] = self.bins[str(start)][-30:]
        return True

    def energy_slope(self, soc):
        rows = self.bins[str(min(95, max(0, int(soc // 5) * 5)))]
        fallback = self.capacity / (100 * self.efficiency)
        if not rows:
            return fallback
        # Blend toward observations so a single unusual segment has little sway.
        weight = min(1.0, len(rows) / 5)
        return fallback * (1 - weight) + median(r["kwh_per_point"] for r in rows) * weight

    def power_factor(self, soc):
        rows = self.bins[str(min(95, max(0, int(soc // 5) * 5)))]
        if soc < 90 or len(rows) < 3:
            return 1.0
        # Upper quartile reduces the effect of occasional household load limits.
        factors = sorted(r["power_factor"] for r in rows)
        return max(0.25, factors[int(0.75 * (len(factors) - 1))])

    def estimate_soc(self, start_soc, delta_kwh):
        soc = start_soc
        while soc < 100 and delta_kwh > 0:
            step = min(0.25, 100 - soc)
            required = self.energy_slope(soc) * step
            if delta_kwh < required:
                return min(100.0, soc + delta_kwh / self.energy_slope(soc))
            delta_kwh -= required
            soc += step
        return soc

    def minutes(self, current_soc, target_soc, power_kw):
        if power_kw <= 0:
            return None
        total, soc = 0.0, current_soc
        while soc < target_soc:
            step = min(0.25, target_soc - soc)
            total += 60 * self.energy_slope(soc) * step / (power_kw * self.power_factor(soc))
            soc += step
        return total

    def coverage(self, current_soc, target_soc):
        relevant = [
            self.bins[str(i)] for i in range(0, 100, 5) if min(target_soc, i + 5) > max(current_soc, i)
        ]
        return round(100 * sum(len(r) >= 3 for r in relevant) / len(relevant)) if relevant else 100

    def export(self):
        return {"bins": self.bins}


class Session:
    """Session telemetry, monotonic energy and timestamp-aligned SoC anchors."""

    def __init__(self, curve: ChargeCurve):
        self.curve = curve
        self.connected = False
        self.reset()

    def reset(self):
        self.samples = deque(maxlen=4000)
        self.anchor = None
        self.training_anchor = None
        self.last_source_time = None
        self.last_raw_energy = None
        self.total_energy = 0.0
        self.active_seconds = 0.0
        self.peak_kw = 0.0
        self.last_at = None
        self.last_power = 0.0
        self.soc_error = None
        self.fault = "waiting_measurement"
        self.reached = False

    def invalidate(self, reason):
        reached = self.reached
        self.reset()
        self.reached = reached
        self.fault = reason

    def add_meter(self, now, connected, raw_energy, power_kw):
        if not connected:
            self.reset()
            self.connected = False
            self.fault = "disconnected"
            return
        if not self.connected:
            self.reset()
            self.connected = True
        if (
            finite_number(raw_energy) is None
            or finite_number(power_kw) is None
            or raw_energy < 0
            or not 0 <= power_kw <= 23
        ):
            self.invalidate("invalid_meter")
            return
        if self.last_at is not None:
            seconds = (now - self.last_at).total_seconds()
            if seconds <= 0:
                return
            delta = raw_energy - self.last_raw_energy
            if delta < -0.001:
                self.invalidate("meter_reset")
            elif delta > 23 * seconds / 3600 + 0.08:
                self.invalidate("meter_jump")
            elif seconds > 180:
                # Never silently integrate a gap with an assumed power.
                self.invalidate("telemetry_gap")
            else:
                self.total_energy += max(0.0, delta)
                if self.last_power > 0.2 and power_kw > 0.2:
                    self.active_seconds += seconds
        self.last_at = now
        self.last_raw_energy = raw_energy
        self.last_power = power_kw
        self.peak_kw = max(self.peak_kw, power_kw)
        self.samples.append(Sample(now, self.total_energy, self.active_seconds, self.peak_kw))

    def at(self, when):
        if not self.samples or not self.samples[0].at <= when <= self.samples[-1].at:
            return None
        previous = self.samples[0]
        for following in self.samples:
            if following.at >= when:
                seconds = (following.at - previous.at).total_seconds()
                ratio = (when - previous.at).total_seconds() / seconds if seconds else 0
                return Sample(
                    when,
                    previous.energy + ratio * (following.energy - previous.energy),
                    previous.active_seconds + ratio * (following.active_seconds - previous.active_seconds),
                    following.peak_kw,
                )
            previous = following
        return None

    def accept_soc(self, soc, measured_at, now):
        if (
            not self.connected
            or finite_number(soc) is None
            or not 0 <= soc <= 100
            or measured_at is None
            or measured_at > now
            or (self.last_source_time and measured_at <= self.last_source_time)
        ):
            return False
        aligned = self.at(measured_at)
        if aligned is None:
            return False
        new = Anchor(measured_at, soc, aligned.energy, aligned.active_seconds)
        if self.anchor:
            predicted = self.curve.estimate_soc(self.anchor.soc, max(0, new.energy - self.anchor.energy))
            self.soc_error = round(predicted - soc, 2)
        if self.training_anchor:
            gain = soc - self.training_anchor.soc
            if gain >= 3:
                self.curve.learn(self.training_anchor, new, aligned.peak_kw)
                self.training_anchor = new
            elif gain < -1:
                self.training_anchor = new
        else:
            self.training_anchor = new
        self.anchor = new
        self.last_source_time = measured_at
        self.fault = None
        return True

    def estimate(self):
        if self.anchor is None:
            return None
        value = self.curve.estimate_soc(self.anchor.soc, max(0, self.total_energy - self.anchor.energy))
        # A model cannot certify that balancing/full-charge completion occurred.
        # At a 100% target let the car finish until BMW really reports 100%.
        return min(99.5, value) if self.anchor.soc < 100 else value

    def extrapolation_valid(self, now, max_active_minutes):
        """Pauses do not consume the active-charge extrapolation budget."""
        return (
            self.anchor is not None
            and (now - self.anchor.at).total_seconds() <= 36 * 3600
            and (self.active_seconds - self.anchor.active_seconds) / 60 <= max_active_minutes
        )


@dataclass
class Plan:
    action: str | None
    status: str
    remaining_minutes: float | None = None
    start_at: datetime | None = None
    end_at: datetime | None = None
    late_minutes: float = 0.0


def plan_charge(
    *,
    now,
    session,
    enabled,
    mode,
    target,
    reserve,
    departure,
    power_kw,
    margin_minutes,
    max_estimation_minutes,
    fault=None,
):
    """Return desired EVSE pause/resume state; never issue device commands."""
    soc = session.estimate()
    duration = session.curve.minutes(soc, target, power_kw) if soc is not None else None
    if not session.connected:
        return Plan(None, "disconnected")
    if not enabled:
        return Plan(None, "observation", duration)
    if mode == "paused":
        return Plan("pause", "manual_pause", duration)
    if fault or session.fault or soc is None or not session.extrapolation_valid(now, max_estimation_minutes):
        return Plan("pause", fault or session.fault or "measurement_too_old", duration)
    if soc >= target or session.reached:
        session.reached = True
        return Plan("pause", "target_reached", 0)
    if mode == "immediate":
        return Plan("resume", "charging", duration, now, now + timedelta(minutes=duration))
    if departure is None:
        return Plan("pause", "departure_missing", duration)
    if departure <= now:
        return Plan("pause", "departure_expired", duration)
    if soc < min(reserve, target):
        return Plan("resume", "charging_reserve", duration)
    start = departure - timedelta(minutes=duration + margin_minutes)
    end = max(now, start) + timedelta(minutes=duration)
    late = max(0, (end - departure).total_seconds() / 60)
    return Plan(
        "resume" if now >= start else "pause",
        "target_unreachable" if late else ("charging" if now >= start else "scheduled"),
        duration,
        start,
        end,
        late,
    )
