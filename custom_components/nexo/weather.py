"""Expose local Nexo weather observations through Home Assistant."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.components.weather import WeatherEntity
from homeassistant.const import UnitOfSpeed, UnitOfTemperature
from homeassistant.core import callback

from .const import DOMAIN
from .nexo_weather import NexoWeather

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddEntitiesCallback

    from .nexoBridge import NexoBridge

def _condition(weather: NexoWeather) -> str | None:
    """Interpret compound Nexo pictograms before falling back to aura flags."""
    tokens = set((weather.pictogram or "").split("_"))
    recognized = tokens & {
        "SUN", "MOON", "CLOUD", "RAIN", "SHOWERS", "SNOW", "THUNDER", "FOG", "WIND"
    }
    if not recognized:
        flags = weather.conditions
        if flags.get("rain") in (True, 1):
            return "snowy" if flags.get("frost") in (True, 1) else "rainy"
        if flags.get("wind") in (True, 1):
            return "windy"
        if flags.get("sun") in (True, 1):
            return "sunny"
        if flags.get("twilight") in (True, 1):
            return "clear-night"
        return None
    rain = bool(tokens & {"RAIN", "SHOWERS"})
    # Ordered by severity: snow, thunder/rain, fog, wind, then sky conditions.
    rules = (
        ("SNOW" in tokens, "snowy"),
        ("THUNDER" in tokens, "lightning-rainy" if rain else "lightning"),
        (rain, "rainy"),
        ("FOG" in tokens, "fog"),
        ("WIND" in tokens, "windy-variant" if "CLOUD" in tokens else "windy"),
        ("CLOUD" in tokens, "partlycloudy" if tokens & {"SUN", "MOON"} else "cloudy"),
        ("SUN" in tokens, "sunny"),
        ("MOON" in tokens, "clear-night"),
    )
    return next((condition for matches, condition in rules if matches), None)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Create one local weather entity for each configured Nexo bridge."""
    bridge = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([HANexoWeather(bridge, entry.entry_id)])


class HANexoWeather(WeatherEntity):
    """A weather station updated by the Nexo WebSocket connection."""

    _attr_name = "Nexo weather"
    _attr_should_poll = False
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    # Nexwell weather card documentation specifies wind speed in m/s.
    # https://nexwell.eu/karta-stacji-pogodowej/
    _attr_native_wind_speed_unit = UnitOfSpeed.METERS_PER_SECOND

    def __init__(self, bridge: NexoBridge, entry_id: str) -> None:
        self._bridge = bridge
        self._attr_unique_id = f"{entry_id}_weather"
        self._weather = NexoWeather()
        self._sync_with_bridge()

    def _sync_with_bridge(self) -> None:
        if resources := self._bridge.get_weather_resources():
            self._weather = resources[0]

    @callback
    def _handle_weather_update(self) -> None:
        self._sync_with_bridge()
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self._bridge.register_weather_listener(self._handle_weather_update)
        self._sync_with_bridge()

    async def async_will_remove_from_hass(self) -> None:
        self._bridge.unregister_weather_listener(self._handle_weather_update)
        await super().async_will_remove_from_hass()

    @property
    def available(self) -> bool:
        weather = self._weather
        return self._bridge.weather_available and any((
            weather.temperature_c is not None,
            weather.wind_ms is not None,
            weather.pictogram is not None,
            bool(weather.conditions),
            weather.light_low is not None,
            weather.light_intensity is not None,
            bool(weather.light_quadrants),
        ))

    @property
    def condition(self) -> str | None:
        return _condition(self._weather)

    @property
    def native_temperature(self) -> float | None:
        return self._weather.temperature_c

    @property
    def native_wind_speed(self) -> float | None:
        return self._weather.wind_ms

    @property
    def wind_bearing(self) -> float | None:
        # The protocol provides directional sunlight, not wind bearing.
        return None

    @property
    def extra_state_attributes(self) -> dict:
        weather = self._weather
        values = {
            "light_low_lx": weather.light_low,
            "light_intensity": weather.light_intensity,
            "light_angle_deg": weather.light_angle,
            "light_quadrants": dict(weather.light_quadrants) or None,
        }
        return {key: value for key, value in values.items() if value is not None}
