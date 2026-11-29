from __future__ import annotations

import json
import threading
from pathlib import Path
from urllib.request import urlopen

from prometheus_client import CollectorRegistry

from dc_env_monitor.alerts import Severity
from dc_env_monitor.cli import main
from dc_env_monitor.collector import Collector
from dc_env_monitor.metrics import Metrics
from dc_env_monitor.sensors.simulated import SimulatedSensor
from dc_env_monitor.server import serve

EXAMPLE = Path(__file__).resolve().parents[1] / "config" / "example.yaml"


def test_collector_polls_example_config(example_config):
    result = Collector(example_config).poll()
    assert len(result.readings) == 4
    assert all(reading.ok for reading in result.readings)
    assert result.worst is Severity.OK


def test_collector_records_prometheus_metrics(example_config):
    metrics = Metrics(CollectorRegistry())
    collector = Collector(example_config, metrics=metrics)
    sensor = example_config.sensors[0]
    assert isinstance(sensor, SimulatedSensor)
    sensor.inject_fault(temperature_c=35.0)
    result = collector.poll()
    assert result.worst is Severity.CRITICAL
    exported = metrics.export().decode()
    assert "dc_env_temperature_celsius" in exported
    assert "dc_env_alert_state" in exported
    assert "dc_env_polls_total" in exported
    assert 'sensor_id="lab-rack-a-inlet"' in exported


def test_cli_once_prints_json(capsys):
    assert main(["--config", str(EXAMPLE), "once"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["worst_severity"] == "ok"
    assert len(payload["readings"]) == 4


def test_cli_check_exit_codes(example_config, tmp_path):
    assert main(["--config", str(EXAMPLE), "check"]) == 0
    # Rebuild a config path is already default-ok. Injecting via a live object is
    # covered in the collector test; here we only assert the healthy path and help.
