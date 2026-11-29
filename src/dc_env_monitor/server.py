from __future__ import annotations

import json
import logging
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from prometheus_client import CONTENT_TYPE_LATEST

from dc_env_monitor.alerts import Severity
from dc_env_monitor.collector import Collector, PollResult

logger = logging.getLogger(__name__)


class MonitorState:
    def __init__(self, collector: Collector) -> None:
        self.collector = collector
        self.lock = threading.Lock()
        self.last: PollResult | None = None
        self.last_poll_unix: float | None = None
        self.stop_event = threading.Event()

    def poll_once(self) -> PollResult:
        result = self.collector.poll()
        with self.lock:
            self.last = result
            self.last_poll_unix = time.time()
        if result.raised():
            for alert in result.raised():
                logger.warning("%s/%s: %s", alert.sensor_id, alert.metric, alert.message)
        else:
            logger.info("poll complete: all sensors within limits")
        return result

    def snapshot(self) -> dict[str, Any]:
        with self.lock:
            last = self.last
            last_poll_unix = self.last_poll_unix
        if last is None:
            return {"status": "starting", "worst_severity": "unknown", "sensors": []}
        return {
            "status": "ok" if last.worst is Severity.OK else last.worst.name.lower(),
            "worst_severity": last.worst.name.lower(),
            "last_poll_unix": last_poll_unix,
            "sensors": [
                {
                    "sensor_id": reading.sensor_id,
                    "name": reading.name,
                    "location": reading.location,
                    "temperature_c": reading.temperature_c,
                    "humidity_pct": reading.humidity_pct,
                    "ok": reading.ok,
                    "error": reading.error,
                }
                for reading in last.readings
            ],
            "alerts": [
                {
                    "sensor_id": alert.sensor_id,
                    "metric": alert.metric,
                    "severity": alert.severity.name.lower(),
                    "value": alert.value,
                    "threshold": alert.threshold,
                    "message": alert.message,
                }
                for alert in last.raised()
            ],
        }


def make_handler(state: MonitorState) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:  # noqa: A003
            logger.debug("http " + format, *args)

        def _send(self, code: int, body: bytes, content_type: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:  # noqa: N802
            if self.path.split("?", 1)[0] in {"/", "/status"}:
                payload = json.dumps(state.snapshot(), indent=2).encode("utf-8")
                self._send(200, payload, "application/json")
                return
            if self.path.split("?", 1)[0] == "/health":
                body = b'{"status":"ok"}\n'
                self._send(200, body, "application/json")
                return
            if self.path.split("?", 1)[0] == "/metrics":
                self._send(200, state.collector.metrics.export(), CONTENT_TYPE_LATEST)
                return
            self._send(404, b'{"error":"not found"}\n', "application/json")

    return Handler


def poll_loop(state: MonitorState, interval: float) -> None:
    while not state.stop_event.wait(0):
        try:
            state.poll_once()
        except Exception:
            logger.exception("poll cycle failed")
        if state.stop_event.wait(interval):
            break


def serve(collector: Collector, host: str, port: int, interval: float) -> ThreadingHTTPServer:
    state = MonitorState(collector)
    state.poll_once()
    httpd = ThreadingHTTPServer((host, port), make_handler(state))
    thread = threading.Thread(target=poll_loop, args=(state, interval), name="poll-loop", daemon=True)
    thread.start()
    logger.info("listening on http://%s:%s/metrics", host, port)
    return httpd
