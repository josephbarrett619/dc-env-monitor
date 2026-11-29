from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum

from dc_env_monitor.config import Thresholds
from dc_env_monitor.sensors.base import Reading

# Prometheus-friendly numeric severity. 0 = ok, 1 = warning, 2 = critical, 3 = sensor down.
class Severity(IntEnum):
    OK = 0
    WARNING = 1
    CRITICAL = 2
    DOWN = 3


@dataclass(frozen=True)
class Alert:
    sensor_id: str
    name: str
    location: str
    metric: str
    severity: Severity
    value: float | None
    threshold: float | None
    message: str


def _temp_severity(value: float, thresholds: Thresholds, previous: Severity) -> tuple[Severity, float]:
    if value >= thresholds.temp_critical_c:
        return Severity.CRITICAL, thresholds.temp_critical_c
    if value >= thresholds.temp_warning_c:
        return Severity.WARNING, thresholds.temp_warning_c
    # Hysteresis: stay in the previous raised state until the value clears by the margin.
    if previous == Severity.CRITICAL and value >= thresholds.temp_critical_c - thresholds.clear_margin_temp_c:
        return Severity.CRITICAL, thresholds.temp_critical_c
    if previous in (Severity.WARNING, Severity.CRITICAL) and value >= (
        thresholds.temp_warning_c - thresholds.clear_margin_temp_c
    ):
        return Severity.WARNING, thresholds.temp_warning_c
    return Severity.OK, thresholds.temp_warning_c


def _humidity_severity(
    value: float, thresholds: Thresholds, previous: Severity
) -> tuple[Severity, float]:
    if value <= thresholds.humidity_low_critical_pct:
        return Severity.CRITICAL, thresholds.humidity_low_critical_pct
    if value >= thresholds.humidity_high_critical_pct:
        return Severity.CRITICAL, thresholds.humidity_high_critical_pct

    # Stay critical until the value clears the critical threshold by the margin,
    # even if it has already dropped into the warning band.
    if previous == Severity.CRITICAL:
        if value <= thresholds.humidity_low_critical_pct + thresholds.clear_margin_humidity_pct:
            return Severity.CRITICAL, thresholds.humidity_low_critical_pct
        if value >= thresholds.humidity_high_critical_pct - thresholds.clear_margin_humidity_pct:
            return Severity.CRITICAL, thresholds.humidity_high_critical_pct

    if value <= thresholds.humidity_low_warning_pct:
        return Severity.WARNING, thresholds.humidity_low_warning_pct
    if value >= thresholds.humidity_high_warning_pct:
        return Severity.WARNING, thresholds.humidity_high_warning_pct

    if previous in (Severity.WARNING, Severity.CRITICAL):
        if value <= thresholds.humidity_low_warning_pct + thresholds.clear_margin_humidity_pct:
            return Severity.WARNING, thresholds.humidity_low_warning_pct
        if value >= thresholds.humidity_high_warning_pct - thresholds.clear_margin_humidity_pct:
            return Severity.WARNING, thresholds.humidity_high_warning_pct
    return Severity.OK, thresholds.humidity_high_warning_pct


def evaluate_reading(
    reading: Reading,
    thresholds: Thresholds,
    previous: dict[str, Severity] | None = None,
) -> list[Alert]:
    previous = previous or {}
    alerts: list[Alert] = []
    if not reading.ok:
        alerts.append(
            Alert(
                sensor_id=reading.sensor_id,
                name=reading.name,
                location=reading.location,
                metric="sensor",
                severity=Severity.DOWN,
                value=None,
                threshold=None,
                message=reading.error or "sensor poll failed",
            )
        )
        return alerts

    if reading.temperature_c is not None:
        prev = previous.get(f"{reading.sensor_id}:temperature")
        if prev is None:
            prev = Severity.OK
        severity, threshold = _temp_severity(reading.temperature_c, thresholds, prev)
        message = (
            f"temperature {reading.temperature_c:.1f}C is {severity.name.lower()}"
            if severity is not Severity.OK
            else f"temperature {reading.temperature_c:.1f}C is within limits"
        )
        alerts.append(
            Alert(
                sensor_id=reading.sensor_id,
                name=reading.name,
                location=reading.location,
                metric="temperature",
                severity=severity,
                value=reading.temperature_c,
                threshold=threshold,
                message=message,
            )
        )

    if reading.humidity_pct is not None:
        prev = previous.get(f"{reading.sensor_id}:humidity")
        if prev is None:
            prev = Severity.OK
        severity, threshold = _humidity_severity(reading.humidity_pct, thresholds, prev)
        message = (
            f"humidity {reading.humidity_pct:.1f}% is {severity.name.lower()}"
            if severity is not Severity.OK
            else f"humidity {reading.humidity_pct:.1f}% is within limits"
        )
        alerts.append(
            Alert(
                sensor_id=reading.sensor_id,
                name=reading.name,
                location=reading.location,
                metric="humidity",
                severity=severity,
                value=reading.humidity_pct,
                threshold=threshold,
                message=message,
            )
        )
    return alerts


def worst_severity(alerts: list[Alert]) -> Severity:
    if not alerts:
        return Severity.OK
    return max(alert.severity for alert in alerts)
