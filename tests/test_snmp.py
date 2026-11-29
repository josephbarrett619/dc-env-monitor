from __future__ import annotations

import pytest

from dc_env_monitor.sensors.snmp import SnmpSensor, parse_numeric


class FakeClient:
    def __init__(self, values: dict[str, str] | None = None, error: Exception | None = None) -> None:
        self.values = values or {}
        self.error = error
        self.calls: list[tuple] = []

    def get(self, host: str, community: str, oid: str, port: int, timeout: float) -> str:
        self.calls.append((host, community, oid, port, timeout))
        if self.error:
            raise self.error
        if oid not in self.values:
            raise KeyError(oid)
        return self.values[oid]


def test_parse_numeric_accepts_plain_and_embedded_values():
    assert parse_numeric("27.5") == 27.5
    assert parse_numeric("INTEGER: 251") == 251.0
    with pytest.raises(ValueError):
        parse_numeric("nope")


def test_snmp_sensor_scales_temperature_and_reads_humidity():
    client = FakeClient({"1.2.3.temp": "251", "1.2.3.hum": "46.5"})
    sensor = SnmpSensor(
        sensor_id="crac",
        name="crac",
        location="lab",
        host="192.0.2.10",
        community="public",
        temperature_oid="1.2.3.temp",
        humidity_oid="1.2.3.hum",
        temperature_scale=0.1,
        client=client,
    )
    reading = sensor.read()
    assert reading.ok
    assert reading.temperature_c == 25.1
    assert reading.humidity_pct == 46.5
    assert client.calls[0][0] == "192.0.2.10"


def test_snmp_sensor_returns_failed_reading_on_error():
    sensor = SnmpSensor(
        sensor_id="crac",
        name="crac",
        location="lab",
        host="192.0.2.10",
        community="public",
        temperature_oid="1.2.3.temp",
        humidity_oid=None,
        client=FakeClient(error=TimeoutError("timed out")),
    )
    reading = sensor.read()
    assert not reading.ok
    assert "timed out" in (reading.error or "")
