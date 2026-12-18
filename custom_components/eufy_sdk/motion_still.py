"""
[fork] A fresh picture from a battery camera when it detects something.

A battery camera is awake while it records an event, so one live still then costs
little battery, and it shows the moment that mattered. The still is taken with the
bridge's "Take screenshot" (screen.take): it becomes the camera's "Last screen", the
picture its tile shows, and that image entity's time says when it was taken.

At most one still per camera per MOTION_COOLDOWN_S, and one still at a time across
cameras: an NVR serves only a few calls at once.
"""

from __future__ import annotations

import asyncio
import time
from typing import TYPE_CHECKING, Any

from homeassistant.core import Event, callback

from .api import EufySdkApiClientError
from .const import CONF_MOTION_STILL, DEFAULT_MOTION_STILL, EVENT_TYPE, LOGGER
from .pushmap import MOTION_EVENTS
from .still_refresh import refresh_targets

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .data import EufySdkConfigEntry

# At most one motion still per camera in this window.
MOTION_COOLDOWN_S = 60


def motion_target(
    data: dict[str, Any], devices: dict[str, dict[str, Any]] | None
) -> str | None:
    """
    Return the battery camera a bridge event asks a still of, or None.

    Only detections count, and only from a reachable battery camera that is not
    already streaming: a camera being watched keeps its last screen current anyway.
    """
    sn = data.get("deviceSn")
    if data.get("event") not in MOTION_EVENTS or not isinstance(sn, str):
        return None
    record = (devices or {}).get(sn)
    if not record or not refresh_targets({sn: record}):
        return None
    return sn


class Cooldown:
    """Lets a key through at most once per `seconds`."""

    def __init__(self, seconds: float) -> None:
        """Start with every key free."""
        self._seconds = seconds
        self._last: dict[str, float] = {}

    def allow(self, key: str, now: float) -> bool:
        """Whether `key` may go now; records the pass."""
        last = self._last.get(key)
        if last is not None and now - last < self._seconds:
            return False
        self._last[key] = now
        return True


def async_setup_motion_still(hass: HomeAssistant, entry: EufySdkConfigEntry) -> None:
    """Take a still on each battery camera detection, when the option is on."""
    if not entry.options.get(CONF_MOTION_STILL, DEFAULT_MOTION_STILL):
        return
    cooldown = Cooldown(MOTION_COOLDOWN_S)
    lock = asyncio.Lock()

    async def _take(sn: str) -> None:
        async with lock:
            try:
                size = await entry.runtime_data.client.take_screenshot(sn)
            except EufySdkApiClientError as err:
                LOGGER.debug("motion still for %s failed: %s", sn, err)
                return
            LOGGER.debug("motion still for %s: %s bytes", sn, size)

    @callback
    def _on_event(event: Event) -> None:
        sn = motion_target(event.data, entry.runtime_data.coordinator.data)
        if sn is None or not cooldown.allow(sn, time.monotonic()):
            return
        entry.async_create_background_task(
            hass, _take(sn), f"eufy_sdk motion still {sn}"
        )

    entry.async_on_unload(hass.bus.async_listen(EVENT_TYPE, _on_event))
