# SPDX-License-Identifier: Apache-2.0
"""Remove refresh tokens that have not been used for a while."""

from __future__ import annotations

from datetime import timedelta
import logging

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
)
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.service import async_register_admin_service
from homeassistant.helpers.typing import ConfigType
from homeassistant.util import dt as dt_util
import voluptuous as vol

from .cleanup import select_stale_tokens
from .const import (
    ATTR_DRY_RUN,
    CONF_EXCLUDE_CLIENTS,
    CONF_MAX_INACTIVE_HOURS,
    DEFAULT_EXCLUDE_CLIENTS,
    DEFAULT_MAX_INACTIVE_HOURS,
    DOMAIN,
    MIN_MAX_INACTIVE_HOURS,
    SERVICE_PURGE,
)

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

PURGE_SCHEMA = vol.Schema(
    {
        vol.Optional(CONF_MAX_INACTIVE_HOURS): vol.All(
            vol.Coerce(int), vol.Range(min=MIN_MAX_INACTIVE_HOURS)
        ),
        vol.Optional(CONF_EXCLUDE_CLIENTS): vol.All(cv.ensure_list, [cv.string]),
        vol.Optional(ATTR_DRY_RUN, default=False): cv.boolean,
    }
)


def _loaded_entry(hass: HomeAssistant) -> ConfigEntry:
    """Return the loaded config entry or raise."""
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.state is ConfigEntryState.LOADED:
            return entry
    raise ServiceValidationError(
        translation_domain=DOMAIN,
        translation_key="not_loaded",
    )


async def _async_purge(hass: HomeAssistant, call: ServiceCall) -> ServiceResponse:
    """Handle the purge action."""
    entry = _loaded_entry(hass)

    max_hours: int = call.data.get(
        CONF_MAX_INACTIVE_HOURS,
        entry.options.get(CONF_MAX_INACTIVE_HOURS, DEFAULT_MAX_INACTIVE_HOURS),
    )
    exclude: list[str] = call.data.get(
        CONF_EXCLUDE_CLIENTS,
        entry.options.get(CONF_EXCLUDE_CLIENTS, DEFAULT_EXCLUDE_CLIENTS),
    )
    dry_run: bool = call.data[ATTR_DRY_RUN]

    stale = select_stale_tokens(
        await hass.auth.async_get_users(),
        dt_util.utcnow(),
        timedelta(hours=max_hours),
        exclude,
    )

    if not dry_run:
        for item in stale:
            hass.auth.async_remove_refresh_token(item.token)

    tokens = [item.as_dict() for item in stale]
    if tokens:
        _LOGGER.info(
            "%s %d refresh token(s) inactive for more than %d h: %s",
            "Would remove" if dry_run else "Removed",
            len(tokens),
            max_hours,
            ", ".join(f"{t['user']} ({t['client_id']})" for t in tokens),
        )
    else:
        _LOGGER.debug("No refresh token inactive for more than %d h", max_hours)

    return {
        "dry_run": dry_run,
        "max_inactive_hours": max_hours,
        "count": len(tokens),
        "tokens": tokens,
    }


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the purge action (admin only)."""

    async def _handle_purge(call: ServiceCall) -> ServiceResponse:
        return await _async_purge(hass, call)

    async_register_admin_service(
        hass,
        DOMAIN,
        SERVICE_PURGE,
        _handle_purge,
        schema=PURGE_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Token Cleanup from a config entry."""
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    return True
