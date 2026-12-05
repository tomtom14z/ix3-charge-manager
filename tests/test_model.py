"""Deterministic physical/control scenarios; no vehicle or wallbox calls."""

from datetime import datetime, timedelta, timezone
import math
import pytest
from custom_components.ix3_charge_manager.model import (
    Anchor,
    ChargeCurve,
    Session,
    finite_number,
    plan_charge,
)

T = datetime(2026, 12, 5, 20, tzinfo=timezone.utc)


def ready(soc=50):
    s = Session(ChargeCurve())
    s.add_meter(T, True, 0, 7.4)
    assert s.accept_soc(soc, T, T)
    return s


def decide(s, now=T, **kwargs):
    data = dict(
        now=now,
        session=s,
        enabled=True,
        mode="immediate",
        target=80,
        reserve=40,
        departure=None,
        power_kw=7.4,
        margin_minutes=20,
        max_estimation_minutes=120,
    )
    data.update(kwargs)
    return plan_charge(**data)


def advance(s, minutes, power=7.4, start_energy=0):
    for i in range(1, minutes * 4 + 1):
        s.add_meter(T + timedelta(seconds=i * 15), True, start_energy + power * i * 15 / 3600, power)


@pytest.mark.parametrize("value", [None, "unknown", "unavailable", "nan", "inf", -math.inf])
def test_invalid_numbers(value):
    assert finite_number(value) is None


def test_energy_estimation():
    s = ready()
    advance(s, 60)
    assert s.estimate() == pytest.approx(59, abs=0.01)


def test_delayed_measurement_aligns_with_old_meter_sample():
    s = ready()
    advance(s, 60)
    # BMW measures 54.5% at minute 30 but only sends it at minute 60.
    assert s.accept_soc(54.5, T + timedelta(minutes=30), T + timedelta(minutes=60))
    assert s.estimate() == pytest.approx(59, abs=0.01)


def test_replayed_timestamp_does_not_reanchor_or_train():
    s = ready()
    advance(s, 30)
    assert not s.accept_soc(80, T, T + timedelta(minutes=30))
    assert s.estimate() == pytest.approx(54.5, abs=0.01)
    assert not any(s.curve.bins.values())


def test_preboot_measurement_cannot_anchor():
    s = Session(ChargeCurve())
    s.add_meter(T, True, 0, 0)
    assert not s.accept_soc(50, T - timedelta(minutes=10), T)
    assert decide(s).action == "pause"


def test_future_measurement_cannot_anchor():
    s = ready()
    assert not s.accept_soc(80, T + timedelta(minutes=1), T)


def test_pause_adds_no_charge_or_active_time():
    s = ready()
    for i in range(1, 21):
        s.add_meter(T + timedelta(seconds=15 * i), True, 0, 0)
    assert s.estimate() == 50
    assert s.active_seconds == 0


@pytest.mark.parametrize(
    "bad_energy,status", [(-0.1, "invalid_meter"), (0, "meter_reset"), (4, "meter_jump")]
)
def test_bad_counter_requires_new_measurement(bad_energy, status):
    s = ready()
    advance(s, 5)
    s.add_meter(T + timedelta(minutes=5, seconds=15), True, bad_energy, 7.4)
    assert s.anchor is None
    assert s.fault == status
    assert decide(s).action == "pause"


def test_telemetry_gap_never_integrates_blindly():
    s = ready()
    s.add_meter(T + timedelta(minutes=10), True, 1, 7.4)
    assert s.fault == "telemetry_gap"
    assert s.estimate() is None


def test_disconnection_clears_session_not_learning():
    s = ready()
    advance(s, 40)
    s.accept_soc(56, T + timedelta(minutes=40), T + timedelta(minutes=40))
    learned = s.curve.export()
    s.add_meter(T + timedelta(minutes=41), False, 4.93, 0)
    assert s.anchor is None
    assert s.curve.export() == learned
    assert decide(s).action is None


def test_observation_never_controls_even_at_target_or_with_fault():
    s = ready(90)
    assert decide(s, enabled=False, fault="telemetry_stale").action is None


def test_stop_at_target_and_latch_after_downward_correction():
    s = ready(80)
    assert decide(s).status == "target_reached"
    s.add_meter(T + timedelta(seconds=15), True, 0, 0)
    s.accept_soc(79, T + timedelta(seconds=15), T + timedelta(seconds=15))
    assert decide(s, now=T + timedelta(seconds=15)).action == "pause"
    s.invalidate("telemetry_stale")
    assert s.reached


def test_departure_plan_starts_late_with_margin():
    s = ready(50)
    departure = T + timedelta(hours=5)
    p = decide(s, mode="departure", departure=departure)
    assert p.status == "scheduled"
    assert p.remaining_minutes == pytest.approx(200)
    assert p.start_at == T + timedelta(minutes=80)
    assert p.end_at == departure - timedelta(minutes=20)
    p2 = decide(s, now=T + timedelta(minutes=80), mode="departure", departure=departure)
    assert p2.action == "resume"


def test_departure_reserve_charges_immediately():
    assert decide(ready(20), mode="departure", departure=T + timedelta(hours=10)).status == "charging_reserve"


def test_impossible_departure_is_reported():
    p = decide(ready(50), mode="departure", departure=T + timedelta(minutes=30))
    assert p.action == "resume"
    assert p.status == "target_unreachable"
    assert p.late_minutes == pytest.approx(170)


@pytest.mark.parametrize("departure,status", [(None, "departure_missing"), (T, "departure_expired")])
def test_missing_or_expired_departure_pauses(departure, status):
    p = decide(ready(), mode="departure", departure=departure)
    assert (p.action, p.status) == ("pause", status)


def test_stale_measurement_pauses():
    s = ready()
    advance(s, 180)
    assert decide(s, now=T + timedelta(hours=3)).status == "measurement_too_old"


def test_overnight_pause_does_not_exhaust_extrapolation_budget():
    s = ready()
    assert (
        decide(s, now=T + timedelta(hours=6), mode="departure", departure=T + timedelta(hours=12)).status
        == "scheduled"
    )


def test_absolute_measurement_age_still_has_a_limit():
    assert decide(ready(), now=T + timedelta(hours=37)).status == "measurement_too_old"


def test_manual_pause():
    assert decide(ready(), mode="paused").status == "manual_pause"


def test_physical_fault_pauses():
    assert decide(ready(), fault="invalid_meter").action == "pause"


def test_learn_only_from_measured_intervals_and_persist():
    s = ready()
    advance(s, 40)
    assert not any(s.curve.bins.values())
    s.accept_soc(56, T + timedelta(minutes=40), T + timedelta(minutes=40))
    assert len(s.curve.bins["50"]) == 1
    assert len(s.curve.bins["55"]) == 1
    restored = ChargeCurve(saved=s.curve.export())
    assert restored.export() == s.curve.export()


def test_wide_intervals_do_not_fake_detailed_curve():
    c = ChargeCurve()
    assert not c.learn(Anchor(T, 10, 0, 0), Anchor(T + timedelta(hours=2), 30, 16, 7200), 11)
    assert not any(c.bins.values())


def test_outlier_interval_rejected():
    c = ChargeCurve()
    assert not c.learn(Anchor(T, 50, 0, 0), Anchor(T + timedelta(minutes=30), 55, 20, 1800), 7.4)


def test_tail_factor_only_after_repeated_local_observations():
    c = ChargeCurve()
    for _ in range(3):
        assert c.learn(Anchor(T, 95, 0, 0), Anchor(T + timedelta(hours=1), 100, 4.1, 3600), 8.2)
    assert c.power_factor(95) == pytest.approx(0.5)
    assert c.minutes(95, 100, 8.2) > 50
    assert c.coverage(95, 100) == 100


def test_median_limits_one_outlier():
    c = ChargeCurve()
    c.bins["50"] = [{"kwh_per_point": 0.8, "power_factor": 1}] * 5 + [
        {"kwh_per_point": 1.7, "power_factor": 1}
    ]
    assert c.energy_slope(52) == 0.8


def test_full_charge_requires_measured_completion():
    s = ready(99)
    advance(s, 15)
    assert s.estimate() == 99.5
    assert decide(s, now=T + timedelta(minutes=15), target=100).action == "resume"
    s.accept_soc(100, T + timedelta(minutes=15), T + timedelta(minutes=15))
    assert decide(s, now=T + timedelta(minutes=15), target=100).action == "pause"
