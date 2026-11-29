from __future__ import annotations

import json
import threading
from urllib.error import HTTPError
from urllib.request import urlopen

from dc_env_monitor.collector import Collector
from dc_env_monitor.server import serve
from dc_env_monitor.sensors.simulated import SimulatedSensor


def _start(example_config):
    collector = Collector(example_config)
    httpd = serve(collector, "127.0.0.1", 0, interval=60)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    host, port = httpd.server_address[:2]
    return httpd, f"http://{host}:{port}"


def test_status_health_and_metrics_endpoints(example_config):
    sensor = example_config.sensors[0]
    assert isinstance(sensor, SimulatedSensor)
    sensor.inject_fault(temperature_c=28.5)
    httpd, base = _start(example_config)
    try:
        status = json.loads(urlopen(f"{base}/status", timeout=2).read())
        assert status["worst_severity"] == "warning"
        assert any(alert["metric"] == "temperature" for alert in status["alerts"])
        health = json.loads(urlopen(f"{base}/health", timeout=2).read())
        assert health["status"] == "ok"
        metrics = urlopen(f"{base}/metrics", timeout=2).read().decode()
        assert "dc_env_temperature_celsius" in metrics
        assert "dc_env_alert_state" in metrics
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_unknown_path_is_404(example_config):
    httpd, base = _start(example_config)
    try:
        try:
            urlopen(f"{base}/missing", timeout=2)
            raise AssertionError("should have 404")
        except HTTPError as exc:
            assert exc.code == 404
    finally:
        httpd.shutdown()
        httpd.server_close()
