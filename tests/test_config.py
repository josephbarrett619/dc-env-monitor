from __future__ import annotations

import pytest

from dc_env_monitor.config import parse_config
from dc_env_monitor.sensors.simulated import SimulatedSensor
from dc_env_monitor.sensors.snmp import SnmpSensor


def test_example_config_loads(example_config):
    assert len(example_config.sensors) == 4
    assert all(isinstance(sensor, SimulatedSensor) for sensor in example_config.sensors)
    assert example_config.thresholds.temp_warning_c == 27.0
    assert example_config.server.listen_port == 9108


def test_snmp_sensor_from_config():
    config = parse_config(
        {
            "sensors": [
                {
                    "name": "crac-1",
                    "type": "snmp",
                    "host": "192.0.2.10",
                    "temperature_oid": "1.2.3.4",
                    "humidity_oid": "1.2.3.5",
                    "temperature_scale": 0.1,
                }
            ]
        }
    )
    sensor = config.sensors[0]
    assert isinstance(sensor, SnmpSensor)
    assert sensor.host == "192.0.2.10"
    assert sensor.temperature_scale == 0.1


def test_rejects_empty_sensors():
    with pytest.raises(ValueError, match="at least one sensor"):
        parse_config({"sensors": []})


def test_rejects_inverted_temperature_thresholds():
    with pytest.raises(ValueError, match="warning must be below critical"):
        parse_config(
            {
                "alerts": {"temperature_c": {"warning": 40, "critical": 30}},
                "sensors": [{"name": "a", "type": "simulated"}],
            }
        )


def test_snmp_requires_host_and_oid():
    with pytest.raises(ValueError, match="requires host"):
        parse_config({"sensors": [{"name": "a", "type": "snmp", "temperature_oid": "1.2.3"}]})
    with pytest.raises(ValueError, match="at least one OID"):
        parse_config({"sensors": [{"name": "a", "type": "snmp", "host": "192.0.2.10"}]})
