# SPDX-License-Identifier: Apache-2.0
"""Constants for the Token Cleanup integration."""

from __future__ import annotations

DOMAIN = "token_cleanup"

SERVICE_PURGE = "purge"

CONF_MAX_INACTIVE_HOURS = "max_inactive_hours"
CONF_EXCLUDE_CLIENTS = "exclude_clients"
ATTR_DRY_RUN = "dry_run"

DEFAULT_MAX_INACTIVE_HOURS = 48
MIN_MAX_INACTIVE_HOURS = 1

# Client IDs of the official Home Assistant Companion apps. Their refresh tokens
# keep notifications and location updates working, so they are kept by default.
DEFAULT_EXCLUDE_CLIENTS: list[str] = [
    "https://home-assistant.io/android",
    "https://home-assistant.io/iOS",
]
