from __future__ import annotations

import math
import time
from dataclasses import dataclass, field

from dc_env_monitor.sensors.base import Reading, Sensor


@dataclass
class SimulatedSensor(Sensor):
    """Deterministic lab sensor. Values drift slowly around a baseline.

    Intended for local demos and tests. Call `inject_fault` to simulate a
    thermal or humidity event without any hardware.
    """

    sensor_id: str
    name: str
    location: str
    base_temp_c: float = 22.0
    base_humidity_pct: float = 45.0
    temp_amplitude_c: float = 0.8
    humidity_amplitude_pct: float = 2.0
    period_seconds: float = 600.0
    phase: float = 0.0
    clock: callable = field(default=time.time, repr=False)
    _fault_temp_c: float | None = field(default=None, init=False, repr=False)
    _fault_humidity_pct: float | None = field(default=None, init=False, repr=False)
    _forced_error: str | None = field(default=None, init=False, repr=False)

    def inject_fault(
        self,
        temperature_c: float | None = None,
        humidity_pct: float | None = None,
    ) -> None:
        """Override the next readings with fixed values (lab demo)."""
        self._fault_temp_c = temperature_c
        self._fault_humidity_pct = humidity_pct

    def clear_fault(self) -> None:
        self._fault_temp_c = None
        self._fault_humidity_pct = None
        self._forced_error = None

    def inject_error(self, message: str) -> None:
        """Make the next reads fail, to exercise sensor-down alerting."""
        self._forced_error = message

    def read(self) -> Reading:
        if self._forced_error:
            return Reading(
                sensor_id=self.sensor_id,
                name=self.name,
                location=self.location,
                temperature_c=None,
                humidity_pct=None,
                ok=False,
                error=self._forced_error,
            )

        t = self.clock()
        wave = math.sin((2 * math.pi * t / self.period_seconds) + self.phase)
        temp = (
            self._fault_temp_c
            if self._fault_temp_c is not None
            else self.base_temp_c + (self.temp_amplitude_c * wave)
        )
        humidity = (
            self._fault_humidity_pct
            if self._fault_humidity_pct is not None
            else self.base_humidity_pct + (self.humidity_amplitude_pct * wave)
        )
        humidity = min(100.0, max(0.0, humidity))
        return Reading(
            sensor_id=self.sensor_id,
            name=self.name,
            location=self.location,
            temperature_c=round(temp, 3),
            humidity_pct=round(humidity, 3),
            ok=True,
        )
