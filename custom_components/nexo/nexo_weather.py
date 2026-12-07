"""Local weather observations received from the Nexo multimedia card."""

from __future__ import annotations

from dataclasses import dataclass, field
import math
from typing import Any


def _number(value: Any) -> float | None:
    """Accept finite measurements without treating booleans as numbers."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        try:
            number = float(value)
        except OverflowError:
            return None
        if math.isfinite(number):
            return number
    return None


def _mapping(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


def _quadrants(value: dict) -> dict[str, float]:
    """Normalize the four compass directions used by Nexo observations."""
    directions = {
        "n": "N", "north": "N", "s": "S", "south": "S",
        "e": "E", "east": "E", "w": "W", "west": "W",
    }
    result = {}
    for key, raw in value.items():
        number = _number(raw)
        if isinstance(key, str) and key.lower() in directions and number is not None:
            result[directions[key.lower()]] = number
    return result


@dataclass
class NexoWeather:
    """Store the most recent valid values from partial set_weather messages."""

    pictogram: str | None = None
    conditions: dict[str, Any] = field(default_factory=dict)
    temperature_c: float | None = None
    wind_ms: float | None = None
    light_low: float | None = None
    light_intensity: float | None = None
    light_angle: float | None = None
    light_quadrants: dict[str, float] = field(default_factory=dict)

    @classmethod
    def from_snapshot(cls, snapshot: dict | list) -> NexoWeather:
        """Normalize initial weather from mobile or the first TouchPanel station."""
        weather = cls()
        if isinstance(snapshot, list):
            # The integration exposes one station per bridge, as for live updates.
            station = next((item for item in snapshot if isinstance(item, dict)), {})
            weather.update_from_bridge({"devices/0": station})
            return weather
        entries = [item for item in snapshot.values() if isinstance(item, dict)]
        # Mobile caches one entry per weather resource; each may carry a copy
        # of devices/0. Apply the newest aggregate last.
        entries.sort(key=lambda item: _number(item.get("sync_ts")) or 0)
        for entry in entries:
            weather.update_from_bridge(entry)
        return weather

    def update_from_bridge(self, data: dict) -> None:
        """Read the data field of a set_weather message; ignore malformed values."""
        if not isinstance(data, dict):
            return
        device = _mapping(data.get("devices/0"))
        pictogram = device.get("pictogram")
        if isinstance(pictogram, str) and pictogram:
            self.pictogram = pictogram.upper()
        conditions = device.get("conditions")
        if isinstance(conditions, dict):
            self.conditions = dict(conditions)

        air = _mapping(device.get("air"))
        temperature = _number(air.get("temperature"))
        if temperature is not None:
            self.temperature_c = temperature
        wind = _number(air.get("wind"))
        if wind is not None and wind >= 0:
            self.wind_ms = wind

        # Firmware mode 4 reports directional sunlight, not wind direction.
        if data.get("mode") in (None, 4):
            value = _mapping(_mapping(data.get("state")).get("value"))
            self.light_quadrants.update(_quadrants(value))

        light = _mapping(device.get("light"))
        low = _number(light.get("low"))
        if low is not None and low >= 0:
            self.light_low = low
        intensity = _number(light.get("intensity"))
        if intensity is not None:
            self.light_intensity = intensity
        angle = _number(light.get("angle"))
        if angle is not None:
            self.light_angle = angle
        self.light_quadrants.update(_quadrants(light))
