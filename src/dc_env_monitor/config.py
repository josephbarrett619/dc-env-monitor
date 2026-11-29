from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from dc_env_monitor.sensors.base import Sensor
from dc_env_monitor.sensors.simulated import SimulatedSensor
from dc_env_monitor.sensors.snmp import SnmpSensor


@dataclass(frozen=True)
class Thresholds:
    temp_warning_c: float = 27.0
    temp_critical_c: float = 32.0
    humidity_low_warning_pct: float = 20.0
    humidity_low_critical_pct: float = 10.0
    humidity_high_warning_pct: float = 70.0
    humidity_high_critical_pct: float = 80.0
    # Extra margin required to return to OK, to avoid flapping around a threshold.
    clear_margin_temp_c: float = 0.5
    clear_margin_humidity_pct: float = 2.0


@dataclass(frozen=True)
class ServerConfig:
    listen_host: str = "127.0.0.1"
    listen_port: int = 9108
    poll_interval_seconds: float = 15.0


@dataclass
class AppConfig:
    thresholds: Thresholds
    server: ServerConfig
    sensors: list[Sensor] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)


def load_config(path: str | Path) -> AppConfig:
    data = yaml.safe_load(Path(path).read_text())
    if not isinstance(data, dict):
        raise ValueError("config file must contain a YAML mapping")
    return parse_config(data)


def parse_config(data: dict[str, Any]) -> AppConfig:
    alert = data.get("alerts") or {}
    temp = alert.get("temperature_c") or {}
    humidity = alert.get("humidity_pct") or {}
    hysteresis = alert.get("hysteresis") or {}
    thresholds = Thresholds(
        temp_warning_c=float(temp.get("warning", 27.0)),
        temp_critical_c=float(temp.get("critical", 32.0)),
        humidity_low_warning_pct=float(humidity.get("warning_low", 20.0)),
        humidity_low_critical_pct=float(humidity.get("critical_low", 10.0)),
        humidity_high_warning_pct=float(humidity.get("warning_high", 70.0)),
        humidity_high_critical_pct=float(humidity.get("critical_high", 80.0)),
        clear_margin_temp_c=float(hysteresis.get("temperature_c", 0.5)),
        clear_margin_humidity_pct=float(hysteresis.get("humidity_pct", 2.0)),
    )
    if thresholds.temp_warning_c >= thresholds.temp_critical_c:
        raise ValueError("alerts.temperature_c.warning must be below critical")
    if thresholds.humidity_low_critical_pct >= thresholds.humidity_low_warning_pct:
        raise ValueError("humidity critical_low must be below warning_low")
    if thresholds.humidity_high_warning_pct >= thresholds.humidity_high_critical_pct:
        raise ValueError("humidity warning_high must be below critical_high")

    server_raw = data.get("server") or {}
    server = ServerConfig(
        listen_host=str(server_raw.get("listen_host", "127.0.0.1")),
        listen_port=int(server_raw.get("listen_port", 9108)),
        poll_interval_seconds=float(server_raw.get("poll_interval_seconds", 15.0)),
    )
    sensors_raw = data.get("sensors") or []
    if not sensors_raw:
        raise ValueError("config must define at least one sensor")
    sensors = [_build_sensor(item, index) for index, item in enumerate(sensors_raw)]
    return AppConfig(thresholds=thresholds, server=server, sensors=sensors, raw=data)


def _build_sensor(item: dict[str, Any], index: int) -> Sensor:
    if "name" not in item:
        raise ValueError(f"sensors[{index}] is missing name")
    name = str(item["name"])
    sensor_id = str(item.get("id", name))
    location = str(item.get("location", "unspecified"))
    sensor_type = str(item.get("type", "simulated")).lower()
    if sensor_type == "simulated":
        return SimulatedSensor(
            sensor_id=sensor_id,
            name=name,
            location=location,
            base_temp_c=float(item.get("base_temp_c", 22.0)),
            base_humidity_pct=float(item.get("base_humidity_pct", 45.0)),
            temp_amplitude_c=float(item.get("temp_amplitude_c", 0.8)),
            humidity_amplitude_pct=float(item.get("humidity_amplitude_pct", 2.0)),
            period_seconds=float(item.get("period_seconds", 600.0)),
            phase=float(item.get("phase", 0.0)),
        )
    if sensor_type == "snmp":
        if not item.get("host"):
            raise ValueError(f"sensors[{index}] type snmp requires host")
        if not item.get("temperature_oid") and not item.get("humidity_oid"):
            raise ValueError(f"sensors[{index}] type snmp requires at least one OID")
        return SnmpSensor(
            sensor_id=sensor_id,
            name=name,
            location=location,
            host=str(item["host"]),
            community=str(item.get("community", "public")),
            temperature_oid=item.get("temperature_oid"),
            humidity_oid=item.get("humidity_oid"),
            port=int(item.get("port", 161)),
            timeout_seconds=float(item.get("timeout_seconds", 2.0)),
            temperature_scale=float(item.get("temperature_scale", 1.0)),
        )
    raise ValueError(f"sensors[{index}] has unknown type {sensor_type!r}")
