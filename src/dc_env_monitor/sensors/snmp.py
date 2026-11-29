from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from dc_env_monitor.sensors.base import Reading, Sensor


class SnmpClient(Protocol):
    """Minimal SNMPv2c GET client. Swap in a real implementation to poll hardware."""

    def get(self, host: str, community: str, oid: str, port: int, timeout: float) -> str:
        """Return the SNMP GET value as a string, or raise on failure."""


class PysnmpClient:
    """Optional SNMPv2c client backed by pysnmp, imported only when used."""

    def get(self, host: str, community: str, oid: str, port: int, timeout: float) -> str:
        try:
            from pysnmp.hlapi import (
                CommunityData,
                ContextData,
                ObjectIdentity,
                ObjectType,
                SnmpEngine,
                UdpTransportTarget,
                getCmd,
            )
        except ImportError as exc:
            raise RuntimeError(
                "pysnmp is not installed. Install it to poll live SNMP sensors, "
                "or use type: simulated for lab use."
            ) from exc

        iterator = getCmd(
            SnmpEngine(),
            CommunityData(community, mpModel=1),
            UdpTransportTarget((host, port), timeout=timeout, retries=1),
            ContextData(),
            ObjectType(ObjectIdentity(oid)),
        )
        error_indication, error_status, _error_index, var_binds = next(iterator)
        if error_indication:
            raise RuntimeError(f"SNMP error from {host}: {error_indication}")
        if error_status:
            raise RuntimeError(f"SNMP status from {host}: {error_status.prettyPrint()}")
        return str(var_binds[0][1])


def parse_numeric(value: str) -> float:
    """Parse an SNMP value that may be a plain number or an INTEGER/Gauge string."""
    text = value.strip()
    for token in text.replace("=", " ").split():
        try:
            return float(token)
        except ValueError:
            continue
    raise ValueError(f"could not parse numeric SNMP value: {value!r}")


@dataclass
class SnmpSensor(Sensor):
    """SNMP-ready environmental sensor.

    Provide any object that implements SnmpClient. Tests inject a fake client.
    For live hardware, pass PysnmpClient() and the OIDs published by the device.
    """

    sensor_id: str
    name: str
    location: str
    host: str
    community: str
    temperature_oid: str | None
    humidity_oid: str | None
    port: int = 161
    timeout_seconds: float = 2.0
    client: SnmpClient | None = None
    temperature_scale: float = 1.0  # set to 0.1 if the device reports tenths of a degree

    def read(self) -> Reading:
        client = self.client or PysnmpClient()
        temp: float | None = None
        humidity: float | None = None
        try:
            if self.temperature_oid:
                raw = client.get(
                    self.host, self.community, self.temperature_oid, self.port, self.timeout_seconds
                )
                temp = parse_numeric(raw) * self.temperature_scale
            if self.humidity_oid:
                raw = client.get(
                    self.host, self.community, self.humidity_oid, self.port, self.timeout_seconds
                )
                humidity = parse_numeric(raw)
            if temp is None and humidity is None:
                raise RuntimeError("no temperature_oid or humidity_oid configured")
            return Reading(
                sensor_id=self.sensor_id,
                name=self.name,
                location=self.location,
                temperature_c=None if temp is None else round(temp, 3),
                humidity_pct=None if humidity is None else round(humidity, 3),
                ok=True,
            )
        except Exception as exc:  # noqa: BLE001 - surface any poll failure as a down sensor
            return Reading(
                sensor_id=self.sensor_id,
                name=self.name,
                location=self.location,
                temperature_c=None,
                humidity_pct=None,
                ok=False,
                error=str(exc),
            )
