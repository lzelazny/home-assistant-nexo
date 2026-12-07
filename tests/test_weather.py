"""Weather parsing and entity lifecycle checks without a running HA instance."""

from dataclasses import dataclass
import importlib.util
from itertools import product
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch


COMPONENT = Path(__file__).resolve().parents[1] / "custom_components" / "nexo"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


class _WeatherEntity:
    async def async_added_to_hass(self):
        pass

    async def async_will_remove_from_hass(self):
        pass

    def async_write_ha_state(self):
        self.writes = getattr(self, "writes", 0) + 1


def _load_weather():
    """Load the production files with dependencies scoped to this function."""
    package = ModuleType("_nexo_weather_tests")
    package.__path__ = [str(COMPONENT)]
    weather_dependency = ModuleType("homeassistant.components.weather")
    weather_dependency.WeatherEntity = _WeatherEntity
    const_dependency = ModuleType("homeassistant.const")
    const_dependency.LIGHT_LUX = "lx"
    sensor_dependency = ModuleType("homeassistant.components.sensor")
    sensor_dependency.SensorEntity = _WeatherEntity
    sensor_dependency.SensorDeviceClass = SimpleNamespace(
        TEMPERATURE="temperature", WIND_SPEED="wind_speed", ILLUMINANCE="illuminance")
    sensor_dependency.SensorStateClass = SimpleNamespace(MEASUREMENT="measurement")

    @dataclass(frozen=True, kw_only=True)
    class SensorDescription:
        key: str
        name: str
        device_class: str | None = None
        native_unit_of_measurement: str | None = None
        icon: str | None = None

    sensor_dependency.SensorEntityDescription = SensorDescription
    const_dependency.UnitOfSpeed = SimpleNamespace(METERS_PER_SECOND="m/s")
    const_dependency.UnitOfTemperature = SimpleNamespace(CELSIUS="°C")
    core_dependency = ModuleType("homeassistant.core")
    core_dependency.callback = lambda function: function
    component_const = ModuleType("_nexo_weather_tests.const")
    component_const.DOMAIN = "nexo"
    modules = {
        "_nexo_weather_tests": package,
        "_nexo_weather_tests.const": component_const,
        "homeassistant": ModuleType("homeassistant"),
        "homeassistant.components": ModuleType("homeassistant.components"),
        "homeassistant.components.weather": weather_dependency,
        "homeassistant.components.sensor": sensor_dependency,
        "homeassistant.const": const_dependency,
        "homeassistant.core": core_dependency,
    }
    with patch.dict(sys.modules, modules):
        model = _load("_nexo_weather_tests.nexo_weather", COMPONENT / "nexo_weather.py")
        entity = _load("_nexo_weather_tests.weather", COMPONENT / "weather.py")
        sensors = _load("_nexo_weather_tests.nexo_weather_sensors", COMPONENT / "nexo_weather_sensors.py")
    return model.NexoWeather, entity.HANexoWeather, sensors


NexoWeather, HANexoWeather, SENSORS = _load_weather()


class WeatherModelTests(unittest.TestCase):
    def test_mobile_snapshot_applies_newest_aggregate_last(self):
        weather = NexoWeather.from_snapshot({
            "new": {"sync_ts": 20, "devices/0": {"air": {"temperature": 20}}},
            "old": {"sync_ts": 10, "devices/0": {"air": {"temperature": 10}}},
            "bad": None,
        })
        self.assertEqual(weather.temperature_c, 20)

    def test_touchpanel_snapshot_and_empty_collections(self):
        weather = NexoWeather.from_snapshot([None, {
            "id": 0, "air": {"temperature": 12, "wind": 0}, "pictogram": "SUN"}])
        self.assertEqual(weather.temperature_c, 12)
        self.assertEqual(weather.wind_ms, 0)
        self.assertEqual(weather.pictogram, "SUN")
        for snapshot in ({}, [], {"bad": None}, [None]):
            self.assertIsNone(NexoWeather.from_snapshot(snapshot).temperature_c)

    def test_partial_messages_keep_existing_observations(self):
        weather = NexoWeather()
        weather.update_from_bridge({"devices/0": {
            "pictogram": "cloud_sun", "air": {"temperature": 21.5, "wind": 3},
            "conditions": {"sun": True},
            "light": {"intensity": 14, "angle": 45, "north": 3, "S": 7},
        }})
        weather.update_from_bridge({"state": {"value": {"N": 4, "E": 4}}})
        self.assertEqual(weather.temperature_c, 21.5)
        self.assertEqual(weather.wind_ms, 3.0)
        self.assertEqual(weather.pictogram, "CLOUD_SUN")
        self.assertEqual(weather.light_quadrants, {"N": 4.0, "S": 7.0, "E": 4.0})

    def test_malformed_values_do_not_break_or_replace_valid_measurements(self):
        weather = NexoWeather(temperature_c=21.0, wind_ms=3.0)
        for data in (None, [], "bad", {"devices/0": []},
                     {"devices/0": {"air": "bad", "light": True}},
                     {"state": []}):
            weather.update_from_bridge(data)
        weather.update_from_bridge({"devices/0": {
            "pictogram": [], "conditions": [],
            "air": {"temperature": float("nan"), "wind": -1},
            "light": {"angle": float("inf"), "N": True},
        }, "state": {"value": {None: 1, "S": float("inf"), "E": False}}})
        self.assertEqual(weather.temperature_c, 21.0)
        self.assertEqual(weather.wind_ms, 3.0)
        self.assertIsNone(weather.pictogram)
        self.assertIsNone(weather.light_angle)
        self.assertEqual(weather.light_quadrants, {})
        weather.update_from_bridge({"devices/0": {"air": {"temperature": 10**400}}})
        self.assertEqual(weather.temperature_c, 21.0)

    def test_directional_light_patches_preserve_other_quadrants(self):
        weather = NexoWeather()
        weather.update_from_bridge({"mode": 4, "state": {"value": {"E": 10, "N": 5}}})
        weather.update_from_bridge({"mode": 4, "state": {"value": {"E": 0}}})
        self.assertEqual(weather.light_quadrants, {"E": 0.0, "N": 5.0})
        weather.update_from_bridge({"mode": 3, "state": {"value": {"E": 99}}})
        self.assertEqual(weather.light_quadrants["E"], 0.0)



class WeatherEntityTests(unittest.IsolatedAsyncioTestCase):
    def make_bridge(self):
        weather = NexoWeather()
        listeners = set()
        return SimpleNamespace(
            get_weather_resources=lambda: [weather],
            register_weather_listener=listeners.add,
            unregister_weather_listener=listeners.discard,
            weather_available=True,
            weather=weather,
            listeners=listeners,
        )

    async def test_listener_is_removed_on_unload_and_updates_write_state(self):
        bridge = self.make_bridge()
        entity = HANexoWeather(bridge, "entry-1")
        await entity.async_added_to_hass()
        self.assertEqual(len(bridge.listeners), 1)
        bridge.weather.update_from_bridge({"devices/0": {"air": {"temperature": 8}}})
        for callback in tuple(bridge.listeners):
            callback()
        self.assertEqual(entity.native_temperature, 8.0)
        self.assertEqual(entity.writes, 1)
        await entity.async_will_remove_from_hass()
        self.assertFalse(bridge.listeners)

    async def test_unknown_condition_is_not_reported_as_cloudy(self):
        bridge = self.make_bridge()
        entity = HANexoWeather(bridge, "entry-1")
        self.assertFalse(entity.available)
        self.assertIsNone(entity.condition)
        bridge.weather.temperature_c = 0
        bridge.weather.wind_ms = 0
        self.assertTrue(entity.available)
        self.assertEqual(entity.native_temperature, 0)
        self.assertEqual(entity.native_wind_speed, 0)
        self.assertFalse(entity._attr_should_poll)
        bridge.weather.conditions = {"rain": "false", "sun": []}
        self.assertIsNone(entity.condition)
        bridge.weather.conditions = {"rain": 1}
        self.assertEqual(entity.condition, "rainy")

    async def test_light_does_not_create_wind_direction(self):
        bridge = self.make_bridge()
        entity = HANexoWeather(bridge, "entry-1")
        bridge.weather.update_from_bridge({
            "mode": 4, "state": {"value": {"N": 0, "E": 100, "S": 100, "W": 0}},
        })
        self.assertIsNone(entity.wind_bearing)
        self.assertNotIn("wind_rose", entity.extra_state_attributes)
        self.assertNotIn("wind_bearing_text", entity.extra_state_attributes)
        self.assertEqual(entity.extra_state_attributes["light_quadrants"],
                         {"N": 0.0, "E": 100.0, "S": 100.0, "W": 0.0})
        self.assertTrue(entity.available)

    async def test_all_firmware_pictogram_combinations(self):
        bridge = self.make_bridge()
        entity = HANexoWeather(bridge, "entry-1")
        for sun, twilight, rain, frost, wind in product((False, True), repeat=5):
            base = "SUN" if sun else "MOON" if twilight else "CLOUD"
            precipitation = ("_SNOW" if frost else "_RAIN") if rain else (
                "_COLD" if frost else "")
            pictogram = base + precipitation + ("_WIND" if wind else "")
            bridge.weather.update_from_bridge({"devices/0": {
                "pictogram": pictogram,
                "conditions": {"sun": sun, "twilight": twilight, "rain": rain,
                               "frost": frost, "wind": wind},
            }})
            expected = ("snowy" if frost else "rainy") if rain else (
                ("windy-variant" if base == "CLOUD" else "windy") if wind else
                {"SUN": "sunny", "MOON": "clear-night", "CLOUD": "cloudy"}[base])
            with self.subTest(pictogram=pictogram):
                self.assertEqual(entity.condition, expected)

    async def test_missing_pictogram_uses_flags_with_snow_before_rain_and_wind(self):
        bridge = self.make_bridge()
        entity = HANexoWeather(bridge, "entry-1")
        for pictogram in (None, "UNKNOWN", "NOT_SUNNY"):
            bridge.weather.pictogram = pictogram
            bridge.weather.conditions = {"rain": True, "frost": True, "wind": True}
            self.assertEqual(entity.condition, "snowy")
            bridge.weather.conditions = {"rain": True, "frost": False, "wind": True}
            self.assertEqual(entity.condition, "rainy")
            bridge.weather.conditions = {"frost": True}
            self.assertIsNone(entity.condition)
        bridge.weather.pictogram = "MOON_COLD"
        self.assertEqual(entity.condition, "clear-night")

    async def test_legacy_symbols_remain_supported(self):
        bridge = self.make_bridge()
        entity = HANexoWeather(bridge, "entry-1")
        for pictogram, expected in {
            "CLOUD_SUN": "partlycloudy", "CLOUD_MOON": "partlycloudy",
            "CLOUD_SHOWERS": "rainy", "CLOUD_THUNDER": "lightning",
            "CLOUD_THUNDER_RAIN": "lightning-rainy", "FOG": "fog",
        }.items():
            bridge.weather.pictogram = pictogram
            self.assertEqual(entity.condition, expected)

    async def test_native_units_and_wind_are_not_scaled_twice(self):
        bridge = self.make_bridge()
        entity = HANexoWeather(bridge, "entry-1")
        bridge.weather.update_from_bridge({"devices/0": {
            "air": {"temperature": 21.5, "wind": 3.7}}})
        self.assertEqual(entity.native_wind_speed, 3.7)
        self.assertEqual(entity._attr_native_wind_speed_unit, "m/s")
        self.assertEqual(entity.native_temperature, 21.5)
        self.assertEqual(entity._attr_native_temperature_unit, "°C")

    async def test_weather_ids_are_stable_and_different_between_entries(self):
        bridge = self.make_bridge()
        first = HANexoWeather(bridge, "entry-1")
        reloaded = HANexoWeather(bridge, "entry-1")
        second = HANexoWeather(bridge, "entry-2")
        self.assertEqual(first._attr_unique_id, reloaded._attr_unique_id)
        self.assertNotEqual(first._attr_unique_id, second._attr_unique_id)


class WeatherSensorTests(unittest.IsolatedAsyncioTestCase):
    def make_bridge(self):
        bridge = SimpleNamespace(weather=NexoWeather(), weather_available=True, listeners=set())
        bridge.get_weather_resources = lambda: [bridge.weather]
        bridge.register_weather_listener = bridge.listeners.add
        bridge.unregister_weather_listener = bridge.listeners.discard
        return bridge

    def make_entities(self, bridge, entry_id="entry-1"):
        return [SENSORS.HANexoWeatherSensor(bridge, entry_id, desc)
                for desc in SENSORS.WEATHER_SENSORS]

    async def test_seven_sensor_values_units_and_ids(self):
        bridge = self.make_bridge()
        bridge.weather = NexoWeather.from_snapshot([{
            "air": {"temperature": -3.2, "wind": 4.5},
            "light": {"low": 300, "intensity": 999, "north": 1,
                      "east": 2, "south": 3, "west": 4},
        }])
        entities = self.make_entities(bridge)
        self.assertEqual(len(entities), 7)
        self.assertEqual([e.native_value for e in entities], [-3.2, 4.5, 300, 1, 2, 3, 4])
        self.assertEqual([e.entity_description.native_unit_of_measurement for e in entities],
                         ["°C", "m/s", "lx", "klx", "klx", "klx", "klx"])
        self.assertEqual([e.entity_description.device_class for e in entities],
                         ["temperature", "wind_speed", "illuminance", None, None, None, None])
        for entity in entities:
            self.assertEqual(entity._attr_state_class, "measurement")
            self.assertFalse(entity._attr_should_poll)
            self.assertTrue(entity._attr_unique_id.startswith("entry-1_nexoweather_"))
        ids = [e._attr_unique_id for e in entities]
        self.assertEqual(len(set(ids)), 7)
        self.assertEqual(ids, [e._attr_unique_id for e in self.make_entities(bridge)])
        self.assertTrue(set(ids).isdisjoint(
            e._attr_unique_id for e in self.make_entities(bridge, "entry-2")))

    async def test_missing_values_are_unknown_and_zero_is_valid(self):
        bridge = self.make_bridge()
        entities = self.make_entities(bridge)
        self.assertTrue(all(e.available and e.native_value is None for e in entities))
        bridge.weather.update_from_bridge({"devices/0": {
            "air": {"temperature": 0, "wind": 0},
            "light": {"low": 0, "N": 0, "E": 0, "S": 0, "W": 0},
        }})
        self.assertEqual([e.native_value for e in entities], [0] * 7)
        bridge.weather.update_from_bridge({"devices/0": {"light": {"low": -1}}})
        self.assertEqual(entities[2].native_value, 0)
        for value in (None, True, "300", float("nan"), float("inf")):
            bridge.weather.update_from_bridge({"devices/0": {"light": {"low": value}}})
            self.assertEqual(entities[2].native_value, 0)

    async def test_listeners_snapshot_replacement_and_availability(self):
        bridge = self.make_bridge()
        entities = self.make_entities(bridge)
        weather_entity = HANexoWeather(bridge, "entry-1")
        for entity in [*entities, weather_entity]:
            await entity.async_added_to_hass()
        self.assertEqual(len(bridge.listeners), 8)
        bridge.weather = NexoWeather.from_snapshot([{"air": {"temperature": 20},
                                                    "light": {"low": 100}}])
        for listener in tuple(bridge.listeners):
            listener()
        self.assertEqual(entities[0].native_value, 20)
        self.assertEqual(weather_entity.native_temperature, 20)
        self.assertEqual(entities[2].native_value, 100)
        bridge.weather.update_from_bridge({"devices/0": {"air": {"temperature": 22}}})
        for listener in tuple(bridge.listeners):
            listener()
        self.assertEqual(entities[0].native_value, 22)
        self.assertEqual(entities[2].native_value, 100)
        bridge.weather_available = False
        self.assertTrue(all(not e.available for e in [*entities, weather_entity]))
        bridge.weather_available = True
        bridge.weather = NexoWeather.from_snapshot({})
        for listener in tuple(bridge.listeners):
            listener()
        self.assertTrue(all(e.native_value is None for e in entities))
        for entity in [*entities, weather_entity]:
            self.assertEqual(entity.writes, 3)
            await entity.async_will_remove_from_hass()
        self.assertFalse(bridge.listeners)


if __name__ == "__main__":
    unittest.main()
