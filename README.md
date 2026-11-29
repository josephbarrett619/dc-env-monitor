# dc-env-monitor

Personal lab project: a small environmental monitor for temperature and humidity sensors.

It polls configured sensors, evaluates warning and critical thresholds (with hysteresis so alerts do not flap), and exposes Prometheus metrics plus a simple JSON status page. Simulated sensors are included for local demos. An SNMP client interface is ready for lab hardware; hook it up with `pysnmp` and the OIDs from your device manual.

This is a demonstration project. It is not associated with any employer and does not use production data or production credentials.

## Features

- Simulated sensors for deterministic local demos and tests
- SNMP-ready sensor class with an injectable client (live polling is optional)
- Warning and critical thresholds for temperature and humidity
- Hysteresis when clearing alerts
- Prometheus metrics on `/metrics`
- JSON status on `/` and `/status`, liveness on `/health`
- Example Grafana dashboard
- Optional Docker Compose stack for a local Prometheus and Grafana lab

## Quick start

Python 3.11 or newer:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
dc-env-monitor --config config/example.yaml once
dc-env-monitor --config config/example.yaml check
dc-env-monitor --config config/example.yaml serve
```

Then open:

- http://127.0.0.1:9108/status
- http://127.0.0.1:9108/metrics

`check` exit codes: `0` ok, `1` warning, `2` critical, `3` sensor down.

## Configuration

See `config/example.yaml`. Each sensor has a type:

- `simulated`: no hardware required. Values drift slowly around a baseline. In code, call `inject_fault()` to demo a thermal event.
- `snmp`: SNMPv2c GET against one temperature OID and/or one humidity OID. Confirm units in the device manual. If the device reports tenths of a degree, set `temperature_scale: 0.1`.

Do not commit community strings or other credentials. Keep live SNMP config in an uncommitted local file.

## Metrics

| Metric | Meaning |
| --- | --- |
| `dc_env_temperature_celsius` | Last temperature, labeled by sensor |
| `dc_env_humidity_percent` | Last relative humidity |
| `dc_env_sensor_up` | `1` if the last poll succeeded |
| `dc_env_alert_state` | `0` ok, `1` warning, `2` critical, `3` sensor down |
| `dc_env_last_poll_success` | `1` if every sensor was reachable |
| `dc_env_polls_total` | Poll cycles completed |

Import `dashboards/dc-env-monitor.json` into Grafana, or run the Compose lab:

```bash
cd deploy
docker compose up --build
```

Grafana listens on http://localhost:3000 (anonymous viewer is enabled for the lab). Prometheus is at http://localhost:9090.

## Tests

```bash
pip install -e ".[dev]"
pytest
```

## Project layout

```
src/dc_env_monitor/    application code
config/                example YAML
dashboards/            Grafana dashboard JSON
deploy/                Dockerfile, Compose, Prometheus scrape config
tests/                 unit and HTTP tests
```

## License

MIT. See `LICENSE`.
