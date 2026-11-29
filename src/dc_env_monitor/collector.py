from __future__ import annotations

from dataclasses import dataclass, field

from dc_env_monitor.alerts import Alert, Severity, evaluate_reading, worst_severity
from dc_env_monitor.config import AppConfig
from dc_env_monitor.metrics import Metrics
from dc_env_monitor.sensors.base import Reading


@dataclass
class PollResult:
    readings: list[Reading]
    alerts: list[Alert]
    worst: Severity

    def raised(self) -> list[Alert]:
        return [alert for alert in self.alerts if alert.severity is not Severity.OK]


@dataclass
class Collector:
    config: AppConfig
    metrics: Metrics = field(default_factory=Metrics)
    _previous: dict[str, Severity] = field(default_factory=dict)

    def poll(self) -> PollResult:
        readings = [sensor.read() for sensor in self.config.sensors]
        alerts: list[Alert] = []
        for reading in readings:
            alerts.extend(evaluate_reading(reading, self.config.thresholds, self._previous))
        for alert in alerts:
            self._previous[f"{alert.sensor_id}:{alert.metric}"] = alert.severity
        self.metrics.observe(readings, alerts)
        return PollResult(readings=readings, alerts=alerts, worst=worst_severity(alerts))
