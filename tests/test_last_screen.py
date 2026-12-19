# ruff: noqa: D100, D102, INP001, PT009, PT027, SLF001

import unittest
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, Mock, patch

from homeassistant.exceptions import HomeAssistantError

from custom_components.eufy_sdk.button import (
    EufyTakeScreenshotButton,
    EufyTakeViewScreenshotButton,
)
from custom_components.eufy_sdk.button import async_setup_entry as button_setup
from custom_components.eufy_sdk.const import EVENT_TYPE
from custom_components.eufy_sdk.image import (
    EufySdkLastScreenImage,
    EufySdkViewLastScreenImage,
)
from custom_components.eufy_sdk.image import async_setup_entry as image_setup
from custom_components.eufy_sdk.pushmap import (
    EVENT_IMAGE_REFRESH,
    LAST_SCREEN_REFRESH,
)
from custom_components.eufy_sdk.select import EufySdkSnapshotPolicySelect
from custom_components.eufy_sdk.snapshot_policy import (
    SNAPSHOT_POLICY_SCREEN,
    bridge_mode_for_policy,
    snapshot_url,
)


class LastScreenTests(unittest.IsolatedAsyncioTestCase):
    """The last screen changes only on live viewing or the screenshot button."""

    async def test_screen_policy_asks_the_bridge_for_the_last_screen(self) -> None:
        self.assertEqual(bridge_mode_for_policy(SNAPSHOT_POLICY_SCREEN), "screen")
        self.assertEqual(
            snapshot_url("bridge", 3000, "CAM1", SNAPSHOT_POLICY_SCREEN),
            "http://bridge:3000/snapshot/CAM1?mode=screen",
        )

    async def test_button_takes_a_screenshot_through_the_bridge(self) -> None:
        coordinator = _coordinator({"CAM1": {"stream": "CAM1"}})
        coordinator.config_entry.runtime_data.client.take_screenshot = AsyncMock(
            return_value=1234
        )
        button = EufyTakeScreenshotButton(coordinator, "CAM1")

        await button.async_press()

        self.assertEqual(button.unique_id, "CAM1_take_screenshot")
        coordinator.config_entry.runtime_data.client.take_screenshot.assert_awaited_once_with(
            "CAM1"
        )

    async def test_image_ignores_the_coordinator_poll(self) -> None:
        image, hass = _image()
        with patch(
            "custom_components.eufy_sdk.entity.CoordinatorEntity._handle_coordinator_update"
        ):
            image._handle_coordinator_update()
        hass.async_create_task.assert_not_called()

    async def test_image_refreshes_only_on_its_own_nudge(self) -> None:
        image, hass = _image()
        for event in (EVENT_IMAGE_REFRESH, "motionDetected"):
            image._handle_event(_event("CAM1", event))
        image._handle_event(_event("CAM2", LAST_SCREEN_REFRESH))
        hass.async_create_task.assert_not_called()

        image._handle_event(_event("CAM1", LAST_SCREEN_REFRESH))
        hass.async_create_task.assert_called_once()
        hass.async_create_task.call_args.args[0].close()


NEW = {"stream": "/stream/CAM1", "lastScreen": "/last-screen/CAM1"}
OLD = {"stream": "/stream/CAM1"}


class LastScreenGateTests(unittest.IsolatedAsyncioTestCase):
    """Nothing last-screen is offered on a bridge that does not advertise it."""

    async def _entities(self, setup: Any, device: dict[str, Any]) -> list[Any]:
        coordinator = _coordinator({"CAM1": device})
        entry = SimpleNamespace(
            runtime_data=coordinator.config_entry.runtime_data,
            data={"host": "bridge", "port": 3000},
        )
        added: list[Any] = []
        await setup(Mock(), entry, added.extend)
        return added

    async def test_button_needs_the_bridge_capability(self) -> None:
        new = await self._entities(button_setup, NEW)
        old = await self._entities(button_setup, OLD)
        self.assertTrue(any(isinstance(e, EufyTakeScreenshotButton) for e in new))
        self.assertFalse(any(isinstance(e, EufyTakeScreenshotButton) for e in old))

    async def test_image_needs_the_bridge_capability(self) -> None:
        new = await self._entities(image_setup, NEW)
        old = await self._entities(image_setup, OLD)
        self.assertTrue(any(isinstance(e, EufySdkLastScreenImage) for e in new))
        self.assertFalse(any(isinstance(e, EufySdkLastScreenImage) for e in old))

    def test_screen_policy_needs_the_bridge_capability(self) -> None:
        new = EufySdkSnapshotPolicySelect(_coordinator({"CAM1": NEW}), "CAM1")
        old = EufySdkSnapshotPolicySelect(_coordinator({"CAM1": OLD}), "CAM1")
        self.assertIn("screen", new.options)
        self.assertNotIn("screen", old.options)


VIEW = {"view": 1, "id": "CAM1_view_1", "snapshot": "/snapshot/CAM1_view_1"}
DUAL = {**NEW, "views": [{"view": 0, "id": "CAM1", "snapshot": "/snapshot/CAM1"}, VIEW]}


class ViewLastScreenTests(unittest.IsolatedAsyncioTestCase):
    """A second lens gets its own screenshot button and its own last screen."""

    async def _entities(self, setup: Any, device: dict[str, Any]) -> list[Any]:
        return await LastScreenGateTests._entities(self, setup, device)

    async def test_only_a_camera_with_a_second_lens_gets_them(self) -> None:
        for setup, kind in (
            (button_setup, EufyTakeViewScreenshotButton),
            (image_setup, EufySdkViewLastScreenImage),
        ):
            dual = [e for e in await self._entities(setup, DUAL) if isinstance(e, kind)]
            single = await self._entities(setup, NEW)
            self.assertEqual(len(dual), 1)
            self.assertFalse(any(isinstance(e, kind) for e in single))

    async def test_image_reads_the_lens_on_its_timer_and_nudges(self) -> None:
        hass = Mock()
        image = EufySdkViewLastScreenImage(
            hass, _coordinator({"CAM1": DUAL}), "CAM1", "bridge", 3000, VIEW
        )
        image.hass = hass
        self.assertEqual(image.unique_id, "CAM1_last_screen_view_1")
        self.assertEqual(image._url, "http://bridge:3000/last-screen/CAM1_view_1")

        image._handle_event(_event("CAM2", LAST_SCREEN_REFRESH))
        image._handle_event(_event("CAM1_view_1", "motionDetected"))
        hass.async_create_task.assert_not_called()
        for sn in ("CAM1", "CAM1_view_1"):
            image._handle_event(_event(sn, LAST_SCREEN_REFRESH))
        image._tick(None)
        self.assertEqual(hass.async_create_task.call_count, 3)
        for call in hass.async_create_task.call_args_list:
            call.args[0].close()

    async def test_button_stills_the_lens_and_nudges_its_image(self) -> None:
        coordinator = _coordinator({"CAM1": DUAL})
        coordinator.config_entry.data = {"host": "bridge", "port": 3000}
        button = EufyTakeViewScreenshotButton(coordinator, "CAM1", VIEW)
        button.hass = Mock()
        self.assertEqual(button.unique_id, "CAM1_take_screenshot_view_1")
        with (
            patch("custom_components.eufy_sdk.button.async_get_clientsession"),
            patch(
                "custom_components.eufy_sdk.button.request_stills",
                AsyncMock(return_value={"CAM1_view_1": True}),
            ) as stills,
            patch.object(
                EufyTakeViewScreenshotButton,
                "_saved_at",
                AsyncMock(side_effect=["t1", "t1", "t2"]),
            ),
        ):
            await button.async_press()
        # The first still left the kept picture as it was: one more try.
        self.assertEqual(stills.await_count, 2)
        self.assertEqual(
            stills.await_args.args[1:],
            ("bridge", 3000, [("CAM1_view_1", "CAM1", "/snapshot/CAM1_view_1")]),
        )
        button.hass.bus.async_fire.assert_called_once_with(
            EVENT_TYPE, {"deviceSn": "CAM1_view_1", "event": LAST_SCREEN_REFRESH}
        )

    async def test_button_says_so_when_the_lens_gave_nothing(self) -> None:
        coordinator = _coordinator({"CAM1": DUAL})
        coordinator.config_entry.data = {"host": "bridge", "port": 3000}
        button = EufyTakeViewScreenshotButton(coordinator, "CAM1", VIEW)
        button.hass = Mock()
        with (
            patch("custom_components.eufy_sdk.button.async_get_clientsession"),
            patch(
                "custom_components.eufy_sdk.button.request_stills",
                AsyncMock(return_value={"CAM1_view_1": True}),
            ) as stills,
            patch.object(
                EufyTakeViewScreenshotButton, "_saved_at", AsyncMock(return_value="t1")
            ),
            self.assertRaises(HomeAssistantError),
        ):
            await button.async_press()
        # A 200 that only served the old picture is no success.
        self.assertEqual(stills.await_count, 2)
        button.hass.bus.async_fire.assert_not_called()


def _event(sn: str, event: str) -> SimpleNamespace:
    return SimpleNamespace(event_type=EVENT_TYPE, data={"deviceSn": sn, "event": event})


def _image() -> tuple[EufySdkLastScreenImage, Mock]:
    hass = Mock()
    image = EufySdkLastScreenImage(
        hass, _coordinator({"CAM1": {"stream": "CAM1"}}), "CAM1", "bridge", 3000
    )
    image.hass = hass
    return image, hass


def _coordinator(devices: dict[str, dict[str, Any]]) -> SimpleNamespace:
    runtime_data = SimpleNamespace(
        snapshot_policy={},
        properties={sn: [] for sn in devices},
        client=Mock(),
    )
    coordinator = SimpleNamespace(
        config_entry=SimpleNamespace(runtime_data=runtime_data),
        data=devices,
        solix_devices={},
    )
    runtime_data.coordinator = coordinator
    return coordinator
