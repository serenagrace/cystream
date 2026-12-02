"""Read optional OBS overlay timing without depending on the OBS plugin."""

import time

OBS_SYNC_MAX_DELAY_MS = 10000
OBS_SYNC_TTL_SECONDS = 30


def overlay_delay_ms(uns, fallback):
    """Use a fresh measured delay or the configured fallback."""
    sync = getattr(uns, "obs_overlay_sync", None)
    if (
        sync
        and 0 <= time.monotonic() - sync["at"] <= OBS_SYNC_TTL_SECONDS
        and 0 <= sync["delay_ms"] <= OBS_SYNC_MAX_DELAY_MS
    ):
        return sync["delay_ms"]
    return fallback
