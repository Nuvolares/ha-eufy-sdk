"""Constants for eufy_sdk."""

from logging import Logger, getLogger

LOGGER: Logger = getLogger(__package__)

DOMAIN = "eufy_sdk"

# Every bridge event is re-fired on the HA bus under this type (automations, device
# triggers and the entities that react to pushes all listen on it).
EVENT_TYPE = f"{DOMAIN}_event"
# The bridge event carrying an Anker Solix telemetry reading (`deviceSn` + `values`).
SOLIX_READING_EVENT = "solixReading"

ATTRIBUTION = "Data provided by the eufy cloud via ha-eufy-sdk-bridge"

# Config-entry keys: the address of the ha-eufy-sdk-bridge WebSocket.
CONF_HOST = "host"
CONF_PORT = "port"
DEFAULT_PORT = 3000

# Config-entry key: the host-side port Home Assistant should use for go2rtc RTSP.
# The host is the same address used for the bridge; Supervisor/Docker may publish
# go2rtc's internal 8554 listener on a different host port.
CONF_GO2RTC_RTSP_PORT = "go2rtc_rtsp_port"
DEFAULT_GO2RTC_RTSP_PORT = 8554

CONF_LIVE_OUTPUT_RESOLUTION = "live_output_resolution"
DEFAULT_LIVE_OUTPUT_RESOLUTION = "default"
# Battery cameras that can talk read the bridge's RTSP restream, which carries the talk
# backchannel, instead of its direct video-only feed.
CONF_BATTERY_TWO_WAY_AUDIO = "battery_two_way_audio"

# [fork] Which live source a camera hands Home Assistant: its native stream, or the
# bridge's on-demand H.264 twin (`<id><h264Suffix>`), which browsers without H.265
# WebRTC can play. Used only when the bridge advertises `h264Suffix`, so an upstream
# bridge keeps the native stream.
CONF_LIVE_CODEC = "live_codec"
LIVE_CODEC_NATIVE = "native"
LIVE_CODEC_H264_BATTERY = "h264_battery"
LIVE_CODEC_H264_ALL = "h264_all"
LIVE_CODEC_OPTIONS = [LIVE_CODEC_NATIVE, LIVE_CODEC_H264_BATTERY, LIVE_CODEC_H264_ALL]
DEFAULT_LIVE_CODEC = LIVE_CODEC_H264_BATTERY

# [fork] Every N minutes, wake each battery camera for one fresh still (0 = off).
# Meant for solar cameras, whose tile otherwise shows the last event for hours.
CONF_STILL_REFRESH = "still_refresh_minutes"
DEFAULT_STILL_REFRESH_MIN = 0

# [fork] Every N seconds, take one fresh still from each wired camera lens, one lens
# at a time (0 = off). Lets dashboards show stored stills (snapshot policy "stored")
# that stay current, instead of live cards that hold NVR streams open all day.
CONF_WIRED_STILL_REFRESH = "wired_still_refresh_seconds"
# [fork] Doors whose opening means a delivered package was brought in.
CONF_PACKAGE_DOORS = "package_doors"
# Dispatcher signal of the "Package picked up" button, one per doorbell serial.
SIGNAL_PACKAGE_PICKED_UP = f"{DOMAIN}_package_picked_up_{{}}"
DEFAULT_WIRED_STILL_REFRESH_SEC = 0
# Shortest interval: one live still takes the NVR 5-7 s, so faster only queues up.
MIN_WIRED_STILL_REFRESH_SEC = 15

# [fork] When a battery camera detects motion (a person, a vehicle, ...), take one
# fresh still from it: it is awake for the event anyway. At most once a minute.
CONF_MOTION_STILL = "motion_still"
DEFAULT_MOTION_STILL = True

# Options: how often the bridge polls the cloud for device state (minutes).
# Drives both the bridge's cloud poll (config.set) and how often HA reads it.
CONF_POLL_INTERVAL = "poll_interval_minutes"
DEFAULT_POLL_INTERVAL_MIN = 10

# Options: how often HA re-reads a Solarbank's SOC limits from the cloud (seconds).
# The discharge/charge limits arrive reliably only via this authoritative HTTP read
# (the b5 telemetry carries them only on an occasional settings frame), so this is the
# cadence an app-side SOC change reflects on the sliders.
CONF_SOC_REFRESH = "soc_refresh_seconds"
DEFAULT_SOC_REFRESH_SEC = 60

# Schema version this integration targets (the bridge sends its own in `hello`/`ready`).
SUPPORTED_SCHEMA = 1

# A HomeBase pushes `alarm` when its siren starts and when it is silenced from the app,
# the keypad or the hub itself — but not when a triggered duration merely runs out. So a
# start also arms this fallback, after which the alarm flags clear on their own. Longer
# than any duration the app lets you set, so it never cuts a real alarm short.
ALARM_AUTO_CLEAR_SECONDS = 600

# How many preset slots to offer before the camera has ever been asked. A last
# resort, not the normal path: the slots are read from the camera (see presets.py)
# and the select remembers the last answer across restarts, so this count is only
# ever seen on the very first start with the camera asleep. The SDK documents this
# many; some models report more, and the first successful read corrects it.
PRESET_SLOTS = 8

# Where the preset select keeps the slots it last read, so they survive a restart.
ATTR_SLOTS = "slots"

# Where the quick-response select keeps the responses it last read, for a restart.
ATTR_RESPONSES = "responses"

# How long to leave between re-reads of a camera's preset slots. Reading is P2P and
# only happens while the camera is already awake for some other reason, so this is
# not a poll — it just stops a long live view from re-asking on every refresh. Long
# enough to be free, short enough that a preset added in the eufy app turns up.
SLOT_REREAD_SECS = 600

# How far a dog camera tosses a treat. The names are the SDK's own argument values, so
# the chosen option is sent as it is. The camera stores no distance: the eufy app asks
# for one on every toss, and so the choice lives in Home Assistant.
TOSS_DISTANCES = ("near", "middle", "far")
TOSS_DISTANCE_DEFAULT = "middle"
