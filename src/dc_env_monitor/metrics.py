from __future__ import annotations

from prometheus_client import CollectorRegistry, Counter, Gauge, generate_latest

from dc_env_monitor.alerts import Alert, Severity
from dc_env_monitor.sensors.base import Reading


class Metrics:
    """Prometheus metrics for one monitor process."""

    def __init__(self, registry: CollectorRegistry | None = None) -> None:
        self.registry = registry or CollectorRegistry()
        self.temperature = Gauge(
            "dc_env_temperature_celsius",
            "Sensor temperature in Celsius.",
            ["sensor_id", "name", "location"],
            registry=self.registry,
        )
        self.humidity = Gauge(
            "dc_env_humidity_percent",
            "Sensor relative humidity in percent.",
            ["sensor_id", "name", "location"],
            registry=self.registry,
        )
        self.sensor_up = Gauge(
            "dc_env_sensor_up",
            "1 if the last poll succeeded, otherwise 0.",
            ["sensor_id", "name", "location"],
            registry=self.registry,
        )
        self.alert_state = Gauge(
            "dc_env_alert_state",
            "Alert severity: 0=ok, 1=warning, 2=critical, 3=sensor down.",
            ["sensor_id", "name", "location", "metric"],
            registry=self.registry,
        )
        self.scrape_success = Gauge(
            "dc_env_last_poll_success",
            "1 if every sensor was reachable on the last poll cycle.",
            registry=self.registry,
        )
        self.polls_total = Counter(
            "dc_env_polls_total",
            "Number of poll cycles completed.",
            registry=self.registry,
        )

    def observe(self, readings: list[Reading], alerts: list[Alert]) -> None:
        for reading in readings:
            labels = {
                "sensor_id": reading.sensor_id,
                "name": reading.name,
                "location": reading.location,
            }
            self.sensor_up.labels(**labels).set(1 if reading.ok else 0)
            if reading.temperature_c is not None:
                self.temperature.labels(**labels).set(reading.temperature_c)
            if reading.humidity_pct is not None:
                self.humidity.labels(**labels).set(reading.humidity_pct)
        for alert in alerts:
            self.alert_state.labels(
                sensor_id=alert.sensor_id,
                name=alert.name,
                location=alert.location,
                metric=alert.metric,
            ).set(int(alert.severity))
        all_up = all(reading.ok for reading in readings) if readings else 0
        self.scrape_success.set(1 if all_up else 0)
        self.polls_total.inc()

    def export(self) -> bytes:
        return generate_latest(self.registry)


def severity_name(value: int) -> str:
    try:
        return Severity(value).name.lower()
    except ValueError:
        return "unknown"
