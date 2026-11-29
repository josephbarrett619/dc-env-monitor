from __future__ import annotations

from dc_env_monitor.alerts import Severity, evaluate_reading
from dc_env_monitor.config import Thresholds
from dc_env_monitor.sensors.base import Reading

THRESHOLDS = Thresholds(
    temp_warning_c=27.0,
    temp_critical_c=32.0,
    humidity_low_warning_pct=20.0,
    humidity_low_critical_pct=10.0,
    humidity_high_warning_pct=70.0,
    humidity_high_critical_pct=80.0,
    clear_margin_temp_c=0.5,
    clear_margin_humidity_pct=2.0,
)


def _reading(temp=22.0, humidity=45.0, ok=True, error=None) -> Reading:
    return Reading(
        sensor_id="rack-a",
        name="rack-a",
        location="lab",
        temperature_c=temp,
        humidity_pct=humidity,
        ok=ok,
        error=error,
    )


def _severity(reading, previous=None, metric="temperature") -> Severity:
    alerts = evaluate_reading(reading, THRESHOLDS, previous)
    return next(alert.severity for alert in alerts if alert.metric == metric)


def test_temperature_warning_and_critical():
    assert _severity(_reading(temp=27.0)) is Severity.WARNING
    assert _severity(_reading(temp=32.0)) is Severity.CRITICAL
    assert _severity(_reading(temp=26.9)) is Severity.OK


def test_temperature_hysteresis_holds_warning_until_margin_clears():
    previous = {"rack-a:temperature": Severity.WARNING}
    # 26.6 is below 27 but still within the 0.5 clear margin.
    assert _severity(_reading(temp=26.6), previous) is Severity.WARNING
    assert _severity(_reading(temp=26.4), previous) is Severity.OK


def test_humidity_high_and_low_thresholds():
    assert _severity(_reading(humidity=70.0), metric="humidity") is Severity.WARNING
    assert _severity(_reading(humidity=80.0), metric="humidity") is Severity.CRITICAL
    assert _severity(_reading(humidity=20.0), metric="humidity") is Severity.WARNING
    assert _severity(_reading(humidity=10.0), metric="humidity") is Severity.CRITICAL
    assert _severity(_reading(humidity=45.0), metric="humidity") is Severity.OK


def test_humidity_hysteresis_on_high_side():
    previous = {"rack-a:humidity": Severity.CRITICAL}
    assert _severity(_reading(humidity=78.5), previous, "humidity") is Severity.CRITICAL
    assert _severity(_reading(humidity=77.9), previous, "humidity") is Severity.WARNING


def test_failed_sensor_is_down_and_skips_thresholds():
    alerts = evaluate_reading(_reading(ok=False, error="timeout", temp=None, humidity=None), THRESHOLDS)
    assert len(alerts) == 1
    assert alerts[0].severity is Severity.DOWN
    assert alerts[0].metric == "sensor"
