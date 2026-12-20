"""Check blind position handling for modules that report no position."""

import asyncio
from enum import IntFlag
import importlib
import json
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch


def _load_cover():
    package_name = "_nexo_blind_tests"
    package = ModuleType(package_name)
    package.__path__ = [str(Path(__file__).resolve().parents[1] / "custom_components" / "nexo")]

    # Upstream still imports the websocket-client package.
    stubs = {package_name: package, "websocket": ModuleType("websocket")}
    for name in (
        "homeassistant", "homeassistant.components", "homeassistant.components.cover",
        "homeassistant.config_entries", "homeassistant.core", "homeassistant.helpers",
        "homeassistant.helpers.entity_platform", "homeassistant.helpers.event",
        "homeassistant.exceptions", "websockets", "websockets.exceptions",
    ):
        stubs[name] = ModuleType(name)
    cover = stubs["homeassistant.components.cover"]
    cover.CoverEntity = object
    cover.CoverDeviceClass = SimpleNamespace(BLIND="blind")
    cover.CoverEntityFeature = IntFlag(
        "CoverEntityFeature", {"OPEN": 1, "CLOSE": 2, "SET_POSITION": 4, "STOP": 8, "SET_TILT_POSITION": 128}
    )
    stubs["homeassistant.config_entries"].ConfigEntry = SimpleNamespace
    stubs["homeassistant.core"].HomeAssistant = SimpleNamespace
    stubs["homeassistant.core"].CALLBACK_TYPE = object
    stubs["homeassistant.helpers.event"].async_call_later = None
    stubs["homeassistant.helpers.entity_platform"].AddEntitiesCallback = object
    stubs["homeassistant.exceptions"].HomeAssistantError = Exception
    stubs["websockets.exceptions"].WebSocketException = Exception
    bridge_stub = ModuleType(f"{package_name}.nexoBridge")
    bridge_stub.NexoBridge = object
    stubs[bridge_stub.__name__] = bridge_stub
    with patch.dict(sys.modules, stubs):
        return (
            importlib.import_module(f"{package_name}.cover"),
            importlib.import_module(f"{package_name}.nexo_blind"),
        )


COVER, BLIND = _load_cover()


def _entity(inverted=False, **state):
    blind = BLIND.NexoBlind(None, id=1, name="Rol", state=state, time_up=12, time_down=55)
    entity = COVER.HANexoBlind(blind, inverted=inverted)
    entity.hass = object()
    entity.async_write_ha_state = Mock()
    return entity


class AutoStopTests(unittest.TestCase):
    def setUp(self):
        self.timers = []
        self.cancelled = []

        def fake_call_later(_hass, delay, action):
            self.timers.append((delay, action))
            return lambda: self.cancelled.append(delay)

        patcher = patch.object(COVER, "async_call_later", fake_call_later)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_closing_without_position_stops_after_lowering_time(self):
        entity = _entity(blind_op=1, blind_level=0, blind_target=255, blind_slope=255)
        entity._handle_update()
        self.assertEqual([delay for delay, _ in self.timers], [57])
        asyncio.run(self.timers[0][1](None))
        self.assertFalse(entity.is_closing)
        entity.async_write_ha_state.assert_called()

    def test_opening_without_position_uses_raising_time(self):
        entity = _entity(blind_op=2, blind_level=0, blind_target=255, blind_slope=255)
        entity._handle_update()
        self.assertEqual([delay for delay, _ in self.timers], [14])

    def test_new_update_replaces_the_pending_timer(self):
        entity = _entity(blind_op=1, blind_level=0, blind_target=255, blind_slope=255)
        entity._handle_update()
        entity._handle_update()
        self.assertEqual(self.cancelled, [57])

    def test_idle_blind_or_blind_with_position_has_no_timer(self):
        _entity(blind_op=0, blind_level=0, blind_target=255, blind_slope=255)._handle_update()
        _entity(blind_op=1, blind_level=40, blind_target=0, blind_slope=100)._handle_update()
        self.assertEqual(self.timers, [])


class BlindPositionTests(unittest.TestCase):
    def test_positioned_blind_reports_position(self):
        entity = _entity(blind_op=0, blind_level=75, blind_target=0, blind_slope=100)
        self.assertEqual(entity.current_cover_position, 25)
        self.assertFalse(entity.assumed_state)

    def test_blind_without_position_keeps_open_and_close_enabled(self):
        entity = _entity(blind_op=0, blind_level=0, blind_target=255, blind_slope=255)
        self.assertTrue(entity.assumed_state)
        self.assertEqual(entity.current_cover_position, 100)
        self.assertFalse(entity.is_closed)

    def test_set_position_is_offered_before_a_position_has_been_seen(self):
        entity = _entity(blind_op=0, blind_level=0, blind_target=255, blind_slope=255)
        for feature in ("OPEN", "CLOSE", "STOP", "SET_POSITION"):
            self.assertTrue(entity._attr_supported_features & COVER.CoverEntityFeature[feature])

    def test_idle_blind_never_reports_an_unknown_state(self):
        entity = _entity(blind_op=0, blind_level=100, blind_target=255, blind_slope=255)
        self.assertTrue(entity.is_closed)

    def test_position_support_is_latched_once_a_position_is_seen(self):
        entity = _entity(blind_op=0, blind_level=0, blind_target=255, blind_slope=255)
        self.assertTrue(entity.assumed_state)
        entity._nexo_blind.state = {
            "blind_op": 0, "blind_level": 40, "blind_target": 255, "blind_slope": 255,
        }
        self.assertFalse(entity.assumed_state)
        entity._nexo_blind.state = {
            "blind_op": 0, "blind_level": 0, "blind_target": 255, "blind_slope": 255,
        }
        self.assertFalse(entity.assumed_state)

    def test_position_support_follows_the_latest_state(self):
        entity = _entity(blind_op=0, blind_level=0, blind_target=255, blind_slope=255)
        entity._nexo_blind.state = {
            "blind_op": 0, "blind_level": 100, "blind_target": 100, "blind_slope": 100,
        }
        self.assertFalse(entity.assumed_state)
        self.assertTrue(entity.is_closed)


class BlindTiltTests(unittest.IsolatedAsyncioTestCase):
    def make_entity(self, time_pulse=20, slope=255):
        blind = BLIND.NexoBlind(
            None, id=10226944, name="Rol.1 sypialn. L", time_pulse=time_pulse,
            time_up=12, time_down=12,
            state={"blind_op": 0, "blind_level": 0,
                   "blind_target": 255, "blind_slope": slope},
        )
        blind._async_send = AsyncMock()
        return COVER.HANexoBlind(blind), blind

    def test_tilt_added_without_changing_identity_or_height_features(self):
        entity, _ = self.make_entity()
        self.assertEqual(entity.unique_id, "10226944")
        self.assertEqual(entity.name, "Rol.1 sypialn. L")
        self.assertEqual(int(entity._attr_supported_features), 15 | 128)
        self.assertIsNone(entity.current_cover_tilt_position)
        self.assertEqual(entity.current_cover_position, 100)
        self.assertTrue(entity.assumed_state)

    def test_ordinary_blinds_keep_original_features(self):
        for pulse in (None, 0, -1, "20", False):
            with self.subTest(pulse=pulse):
                entity, _ = self.make_entity(time_pulse=pulse, slope=50)
                self.assertEqual(int(entity._attr_supported_features), 15)
                self.assertIsNone(entity.current_cover_tilt_position)

    def test_state_uses_latest_slope_without_inverting_it(self):
        entity, blind = self.make_entity()
        for slope in (0, 25, 50, 100):
            blind.state = {**blind.state, "blind_slope": slope}
            self.assertEqual(entity.current_cover_tilt_position, slope)
        for slope in (255, -1, 101, None, "50", True, 50.5):
            blind.state = {**blind.state, "blind_slope": slope}
            self.assertIsNone(entity.current_cover_tilt_position)
        del blind.state["blind_slope"]
        self.assertIsNone(entity.current_cover_tilt_position)

    async def test_tilt_command_preserves_height_and_waits_for_feedback(self):
        entity, blind = self.make_entity(slope=20)
        original_state = dict(blind.state)
        for slope in (0, 50, 100):
            await entity.async_set_cover_tilt_position(tilt_position=slope)
            message = json.loads(blind._async_send.call_args.args[0])
            self.assertEqual(message, {
                "type": "resource", "id": 10226944,
                "cmd": {"blind_op": 64, "blind_level": 255, "blind_slope": slope},
            })
            self.assertEqual(blind.state, original_state)
            self.assertEqual(entity.current_cover_tilt_position, 20)

    async def test_invalid_or_unsupported_tilt_never_sends(self):
        entity, blind = self.make_entity()
        for slope in (-1, 101, 255, None, "50", True, 50.5):
            with self.assertRaises(ValueError):
                await entity.async_set_cover_tilt_position(tilt_position=slope)
        blind._async_send.assert_not_awaited()
        entity, blind = self.make_entity(time_pulse=0)
        with self.assertRaises(ValueError):
            await entity.async_set_cover_tilt_position(tilt_position=50)
        blind._async_send.assert_not_awaited()

    async def test_existing_height_and_movement_commands_are_unchanged(self):
        for pulse in (None, 0, 20):
            entity, blind = self.make_entity(time_pulse=pulse, slope=35)
            await entity.async_set_cover_position(position=25)
            self.assertEqual(json.loads(blind._async_send.call_args.args[0])["cmd"],
                             {"blind_op": 64, "blind_level": 75, "blind_slope": 255})
            for method, operation in ((entity.async_open_cover, 2),
                                      (entity.async_close_cover, 1),
                                      (entity.async_stop_cover, 0)):
                await method()
                self.assertEqual(json.loads(blind._async_send.call_args.args[0])["cmd"],
                                 {"blind_op": operation})
            self.assertEqual(blind.state["blind_slope"], 35)


class InvertedBlindTests(unittest.IsolatedAsyncioTestCase):
    def make_entity(self, inverted=True, **state):
        state = {"blind_op": 0, "blind_level": 0, "blind_target": 255, "blind_slope": 255, **state}
        blind = BLIND.NexoBlind(None, id=9440512, name="jadalnia", state=state,
                                time_up=7, time_down=9, time_pulse=1)
        blind._async_send = AsyncMock()
        return COVER.HANexoBlind(blind, inverted=inverted), blind

    def sent(self, blind):
        return json.loads(blind._async_send.call_args.args[0])["cmd"]

    async def test_commands_are_swapped(self):
        entity, blind = self.make_entity()
        await entity.async_open_cover()
        self.assertEqual(self.sent(blind), {"blind_op": 1})
        await entity.async_close_cover()
        self.assertEqual(self.sent(blind), {"blind_op": 2})
        await entity.async_stop_cover()
        self.assertEqual(self.sent(blind), {"blind_op": 0})

    async def test_set_position_is_mirrored(self):
        entity, blind = self.make_entity()
        await entity.async_set_cover_position(position=25)
        self.assertEqual(self.sent(blind), {"blind_op": 64, "blind_level": 25, "blind_slope": 255})

    async def test_tilt_command_is_not_inverted(self):
        entity, blind = self.make_entity()
        await entity.async_set_cover_tilt_position(tilt_position=30)
        self.assertEqual(self.sent(blind), {"blind_op": 64, "blind_level": 255, "blind_slope": 30})

    def test_reported_movement_is_swapped(self):
        entity, _ = self.make_entity(blind_op=1)
        self.assertTrue(entity.is_opening)
        self.assertFalse(entity.is_closing)
        entity, _ = self.make_entity(blind_op=2)
        self.assertTrue(entity.is_closing)
        self.assertFalse(entity.is_opening)

    def test_blind_without_position_still_shows_open(self):
        entity, _ = self.make_entity()
        self.assertTrue(entity.assumed_state)
        self.assertEqual(entity.current_cover_position, 100)
        self.assertFalse(entity.is_closed)

    def test_reported_position_is_mirrored(self):
        entity, _ = self.make_entity(blind_level=75, blind_target=0)
        self.assertEqual(entity.current_cover_position, 75)
        self.assertFalse(entity.is_closed)
        entity, _ = self.make_entity(blind_level=0, blind_target=0)
        self.assertEqual(entity.current_cover_position, 0)
        self.assertTrue(entity.is_closed)

    def test_auto_stop_uses_the_module_run_time_of_the_raw_operation(self):
        timers = []
        with patch.object(COVER, "async_call_later", lambda _h, delay, _a: timers.append(delay) or (lambda: None)):
            entity, _ = self.make_entity(blind_op=1)
            entity.hass = object()
            entity.async_write_ha_state = Mock()
            entity._handle_update()
        self.assertEqual(timers, [11])

    def test_attribute_marks_inverted_blinds_only(self):
        self.assertEqual(self.make_entity()[0].extra_state_attributes, {"inverted": True})
        self.assertIsNone(self.make_entity(inverted=False)[0].extra_state_attributes)

    async def test_default_blind_is_unchanged(self):
        entity, blind = self.make_entity(inverted=False, blind_op=1)
        self.assertTrue(entity.is_closing)
        await entity.async_open_cover()
        self.assertEqual(self.sent(blind), {"blind_op": 2})


class SetupEntryTests(unittest.IsolatedAsyncioTestCase):
    async def test_only_selected_blinds_are_inverted(self):
        state = {"blind_op": 0, "blind_level": 0, "blind_target": 255, "blind_slope": 255}
        blinds = [BLIND.NexoBlind(None, id=i, name=str(i), state=dict(state)) for i in (1, 2)]
        bridge = SimpleNamespace(get_resources_by_type=lambda _type: blinds)
        hass = SimpleNamespace(data={"nexo": {"entry": bridge}})
        entry = SimpleNamespace(entry_id="entry", options={"inverted_blinds": ["2"]})
        added = []
        await COVER.async_setup_entry(hass, entry, lambda entities: added.extend(entities))
        self.assertEqual([entity._inverted for entity in added], [False, True])


if __name__ == "__main__":
    unittest.main()
