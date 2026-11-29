from __future__ import annotations

import argparse
import json
import logging
import sys

from dc_env_monitor.alerts import Severity
from dc_env_monitor.collector import Collector
from dc_env_monitor.config import load_config
from dc_env_monitor.server import serve


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dc-env-monitor",
        description="Poll temperature and humidity sensors and expose Prometheus metrics.",
    )
    parser.add_argument(
        "--config",
        required=True,
        help="Path to the YAML config file.",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
    )
    sub = parser.add_subparsers(dest="command", required=True)

    once = sub.add_parser("once", help="Poll every sensor once and print JSON.")
    once.set_defaults(handler=cmd_once)

    check = sub.add_parser(
        "check",
        help="Poll once and exit 0 (ok), 1 (warning), 2 (critical), or 3 (sensor down).",
    )
    check.set_defaults(handler=cmd_check)

    serve_cmd = sub.add_parser("serve", help="Run the HTTP metrics and status server.")
    serve_cmd.add_argument("--host", help="Override server.listen_host from the config.")
    serve_cmd.add_argument("--port", type=int, help="Override server.listen_port from the config.")
    serve_cmd.set_defaults(handler=cmd_serve)
    return parser


def _collector(args: argparse.Namespace) -> Collector:
    return Collector(load_config(args.config))


def cmd_once(args: argparse.Namespace) -> int:
    result = _collector(args).poll()
    payload = {
        "worst_severity": result.worst.name.lower(),
        "readings": [reading.__dict__ for reading in result.readings],
        "alerts": [
            {
                "sensor_id": alert.sensor_id,
                "metric": alert.metric,
                "severity": alert.severity.name.lower(),
                "value": alert.value,
                "threshold": alert.threshold,
                "message": alert.message,
            }
            for alert in result.alerts
        ],
    }
    print(json.dumps(payload, indent=2))
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    result = _collector(args).poll()
    for alert in result.raised():
        print(f"{alert.severity.name}: {alert.sensor_id}/{alert.metric}: {alert.message}")
    if not result.raised():
        print("OK: all sensors within limits")
    # Map DOWN to a distinct exit code, otherwise use the severity value.
    if result.worst is Severity.DOWN:
        return 3
    return int(result.worst)


def cmd_serve(args: argparse.Namespace) -> int:
    collector = _collector(args)
    host = args.host or collector.config.server.listen_host
    port = args.port if args.port is not None else collector.config.server.listen_port
    httpd = serve(collector, host, port, collector.config.server.poll_interval_seconds)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nshutting down")
    finally:
        httpd.server_close()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    return args.handler(args)


if __name__ == "__main__":
    sys.exit(main())
