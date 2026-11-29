from __future__ import annotations

from dc_env_monitor.sensors.simulated import SimulatedSensor


def test_simulated_sensor_is_deterministic_for_a_fixed_clock():
    sensor = SimulatedSensor(
        sensor_id="a",
        name="a",
        location="lab",
        base_temp_c=22.0,
        period_seconds=600,
        clock=lambda: 150.0,
    )
    first = sensor.read()
    second = sensor.read()
    assert first.ok
    assert first.temperature_c == second.temperature_c
    assert 20.0 < first.temperature_c < 24.0
    assert 0 <= first.humidity_pct <= 100


def test_inject_fault_overrides_baseline():
    sensor = SimulatedSensor(sensor_id="a", name="a", location="lab", clock=lambda: 0.0)
    sensor.inject_fault(temperature_c=36.0, humidity_pct=88.0)
    reading = sensor.read()
    assert reading.temperature_c == 36.0
    assert reading.humidity_pct == 88.0
    sensor.clear_fault()
    cleared = sensor.read()
    assert cleared.temperature_c != 36.0


def test_inject_error_marks_sensor_down():
    sensor = SimulatedSensor(sensor_id="a", name="a", location="lab")
    sensor.inject_error("timeout")
    reading = sensor.read()
    assert not reading.ok
    assert reading.error == "timeout"
    assert reading.temperature_c is None
