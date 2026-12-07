"""Individual measurements from the shared Nexo weather station."""

# Keep the module filename requested for this integration.
# pylint: disable=invalid-name

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import LIGHT_LUX, UnitOfSpeed, UnitOfTemperature
from homeassistant.core import callback

from .nexo_weather import NexoWeather

if TYPE_CHECKING:
    from .nexoBridge import NexoBridge


@dataclass(frozen=True, kw_only=True)
class NexoWeatherSensorDescription(SensorEntityDescription):
    """Describe a measurement read directly from the shared weather model."""

    value_fn: Callable[[NexoWeather], float | None]


# Pylint does not infer inherited fields of HA's frozen entity descriptions.
# Constructor compatibility is also checked with the real HA runtime.
# pylint: disable=unexpected-keyword-arg
WEATHER_SENSORS = (
    NexoWeatherSensorDescription(
        key="temperature", name="NexoWeather temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        value_fn=lambda weather: weather.temperature_c,
    ),
    NexoWeatherSensorDescription(
        key="wind_speed", name="NexoWeather wind speed",
        device_class=SensorDeviceClass.WIND_SPEED,
        native_unit_of_measurement=UnitOfSpeed.METERS_PER_SECOND,
        value_fn=lambda weather: weather.wind_ms,
    ),
    NexoWeatherSensorDescription(
        key="light", name="NexoWeather illuminance",
        device_class=SensorDeviceClass.ILLUMINANCE,
        native_unit_of_measurement=LIGHT_LUX,
        value_fn=lambda weather: weather.light_low,
    ),
    # HA's illuminance device class accepts lx only. Preserve the reported klx
    # as a generic measurement instead of assigning an incompatible class.
    *(NexoWeatherSensorDescription(
        key=f"light_{direction}", name=f"NexoWeather illuminance {direction}",
        native_unit_of_measurement="klx", icon="mdi:white-balance-sunny",
        value_fn=lambda weather, quadrant=quadrant: weather.light_quadrants.get(quadrant),
    ) for direction, quadrant in (("north", "N"), ("east", "E"), ("south", "S"), ("west", "W"))),
)

# pylint: enable=unexpected-keyword-arg


class HANexoWeatherSensor(SensorEntity):
    """Expose a weather measurement without opening another connection."""

    _attr_should_poll = False
    _attr_state_class = SensorStateClass.MEASUREMENT
    entity_description: NexoWeatherSensorDescription

    def __init__(
        self, bridge: NexoBridge, entry_id: str, description: NexoWeatherSensorDescription
    ) -> None:
        self._bridge = bridge
        self.entity_description = description
        self._attr_unique_id = f"{entry_id}_nexoweather_{description.key}"

    @property
    def available(self) -> bool:
        """Wait for weather on the current connection; retain unknown measurements."""
        return self._bridge.weather_available

    @property
    def native_value(self) -> float | None:
        """Read the latest model, including after a reconnect snapshot replaces it."""
        resources = self._bridge.get_weather_resources()
        return self.entity_description.value_fn(resources[0]) if resources else None

    @callback
    def _handle_weather_update(self) -> None:
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self._bridge.register_weather_listener(self._handle_weather_update)

    async def async_will_remove_from_hass(self) -> None:
        self._bridge.unregister_weather_listener(self._handle_weather_update)
        await super().async_will_remove_from_hass()
