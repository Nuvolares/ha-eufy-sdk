# ruff: noqa: ANN001, ANN201, ANN202, D101, D102, INP001, PT009
"""[fork] A battery camera's detection takes one fresh still, once a minute at most."""

import asyncio
import unittest
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

from custom_components.eufy_sdk.api import EufySdkApiClientError
from custom_components.eufy_sdk.const import CONF_MOTION_STILL, EVENT_TYPE
from custom_components.eufy_sdk.motion_still import (
    MOTION_COOLDOWN_S,
    Cooldown,
    async_setup_motion_still,
    motion_target,
)

SOLAR = "T8172P0000000001"
WIRED = "T8E00P0000000001"
WATCHED = "T8162P0000000001"
OFFLINE = "T8162P0000000002"

DEVICES: dict[str, dict[str, Any]] = {
    SOLAR: {"codec": "camera", "power": "battery", "stream": "/stream/s"},
    WIRED: {"codec": "camera", "power": "wired", "stream": "/stream/w"},
    WATCHED: {
        "codec": "camera",
        "power": "battery",
        "stream": "/stream/x",
        "streaming": True,
    },
    OFFLINE: {
        "codec": "camera",
        "power": "battery",
        "stream": "/stream/o",
        "availability": "unavailable",
    },
}


class MotionTargetTest(unittest.TestCase):
    def test_detections_on_an_idle_battery_camera_count(self):
        for kind in ("motion", "personDetected", "vehicleDetected", "petDetection"):
            self.assertEqual(
                motion_target({"event": kind, "deviceSn": SOLAR}, DEVICES), SOLAR
            )

    def test_other_events_and_cameras_do_not(self):
        self.assertIsNone(
            motion_target({"event": "propertyChanged", "deviceSn": SOLAR}, DEVICES)
        )
        for sn in (WIRED, WATCHED, OFFLINE, "UNKNOWN"):
            self.assertIsNone(
                motion_target({"event": "motion", "deviceSn": sn}, DEVICES)
            )
        self.assertIsNone(motion_target({"event": "motion"}, DEVICES))
        self.assertIsNone(motion_target({"event": "motion", "deviceSn": SOLAR}, None))


class CooldownTest(unittest.TestCase):
    def test_one_pass_per_window_per_key(self):
        cooldown = Cooldown(60)
        self.assertTrue(cooldown.allow("a", 0))
        self.assertFalse(cooldown.allow("a", 59))
        self.assertTrue(cooldown.allow("b", 59))
        self.assertTrue(cooldown.allow("a", 60))


def _entry(*, on: bool = True, take: AsyncMock | None = None):
    tasks: list[Any] = []
    entry = MagicMock()
    entry.options = {CONF_MOTION_STILL: on}
    entry.runtime_data = SimpleNamespace(
        client=SimpleNamespace(take_screenshot=take or AsyncMock(return_value=5)),
        coordinator=SimpleNamespace(data=DEVICES),
    )
    entry.async_create_background_task.side_effect = lambda _hass, coro, _name: (
        tasks.append(coro)
    )
    return entry, tasks


def _listener(entry) -> Any:
    hass = MagicMock()
    async_setup_motion_still(hass, entry)
    if not hass.bus.async_listen.called:
        return None
    event_type, handler = hass.bus.async_listen.call_args.args
    if event_type != EVENT_TYPE:
        msg = f"listened to {event_type}"
        raise AssertionError(msg)
    return handler


class SetupTest(unittest.TestCase):
    def test_off_listens_to_nothing(self):
        entry, _ = _entry(on=False)
        self.assertIsNone(_listener(entry))

    def test_a_detection_takes_one_screenshot_per_cooldown(self):
        take = AsyncMock(return_value=5)
        entry, tasks = _entry(take=take)
        handler = _listener(entry)
        handler(SimpleNamespace(data={"event": "personDetected", "deviceSn": SOLAR}))
        handler(SimpleNamespace(data={"event": "motion", "deviceSn": SOLAR}))
        handler(SimpleNamespace(data={"event": "motion", "deviceSn": WIRED}))
        self.assertEqual(len(tasks), 1)
        asyncio.run(tasks[0])
        take.assert_awaited_once_with(SOLAR)
        self.assertGreater(MOTION_COOLDOWN_S, 0)

    def test_a_failed_screenshot_is_swallowed(self):
        take = AsyncMock(side_effect=EufySdkApiClientError("warm-timeout"))
        entry, tasks = _entry(take=take)
        handler = _listener(entry)
        handler(SimpleNamespace(data={"event": "motion", "deviceSn": SOLAR}))
        asyncio.run(tasks[0])  # no raise
        take.assert_awaited_once_with(SOLAR)


if __name__ == "__main__":
    unittest.main()
