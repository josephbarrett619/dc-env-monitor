from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class Reading:
    """One poll of a temperature and/or humidity sensor."""

    sensor_id: str
    name: str
    location: str
    temperature_c: float | None
    humidity_pct: float | None
    ok: bool
    error: str | None = None


class Sensor(ABC):
    """A source of environmental readings."""

    sensor_id: str
    name: str
    location: str

    @abstractmethod
    def read(self) -> Reading:
        """Return the latest reading, or a failed reading with error set."""
