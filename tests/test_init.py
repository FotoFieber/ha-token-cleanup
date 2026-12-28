# SPDX-License-Identifier: Apache-2.0
"""Tests for setup, config flow and the purge action."""

from __future__ import annotations

from datetime import timedelta

from homeassistant.auth.models import TOKEN_TYPE_LONG_LIVED_ACCESS_TOKEN
from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import Context, HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import ServiceValidationError, Unauthorized
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
import pytest

try:
    from pytest_homeassistant.common import MockConfigEntry
except ModuleNotFoundError:  # the oldest supported Home Assistant
    from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.token_cleanup.const import (
    CONF_EXCLUDE_CLIENTS,
    CONF_MAX_INACTIVE_HOURS,
    DEFAULT_EXCLUDE_CLIENTS,
    DOMAIN,
    SERVICE_PURGE,
)

ANDROID = "https://home-assistant.io/android"
BROWSER = "https://ha.example.org/"


async def _setup(hass: HomeAssistant, **options) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        options={
            CONF_MAX_INACTIVE_HOURS: 48,
            CONF_EXCLUDE_CLIENTS: DEFAULT_EXCLUDE_CLIENTS,
            **options,
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def _token(hass: HomeAssistant, user, client_id: str, used_ago: timedelta):
    token = await hass.auth.async_create_refresh_token(user, client_id)
    token.last_used_at = dt_util.utcnow() - used_ago
    return token


async def _call(hass: HomeAssistant, context: Context | None = None, **data) -> dict:
    return await hass.services.async_call(
        DOMAIN,
        SERVICE_PURGE,
        data,
        blocking=True,
        return_response=True,
        context=context,
    )


async def test_config_flow_creates_entry_with_options(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_MAX_INACTIVE_HOURS: 24.0, CONF_EXCLUDE_CLIENTS: [ANDROID, " ", ""]},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["options"] == {
        CONF_MAX_INACTIVE_HOURS: 24,
        CONF_EXCLUDE_CLIENTS: [ANDROID],
    }


async def test_config_flow_single_instance(hass: HomeAssistant) -> None:
    await _setup(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "single_instance_allowed"


async def test_options_flow(hass: HomeAssistant) -> None:
    entry = await _setup(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_MAX_INACTIVE_HOURS: 72, CONF_EXCLUDE_CLIENTS: []},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options == {CONF_MAX_INACTIVE_HOURS: 72, CONF_EXCLUDE_CLIENTS: []}


async def test_purge_removes_only_stale_login_tokens(
    hass: HomeAssistant, hass_admin_user
) -> None:
    await _setup(hass)
    stale = await _token(hass, hass_admin_user, BROWSER, timedelta(days=3))
    fresh = await _token(hass, hass_admin_user, BROWSER, timedelta(hours=1))
    app = await _token(hass, hass_admin_user, ANDROID, timedelta(days=30))
    llat = await hass.auth.async_create_refresh_token(
        hass_admin_user,
        client_name="integration",
        token_type=TOKEN_TYPE_LONG_LIVED_ACCESS_TOKEN,
        access_token_expiration=timedelta(days=3650),
    )

    response = await _call(hass)

    assert response["count"] == 1
    assert response["dry_run"] is False
    assert response["tokens"][0]["client_id"] == BROWSER
    assert hass.auth.async_get_refresh_token(stale.id) is None
    for kept in (fresh, app, llat):
        assert hass.auth.async_get_refresh_token(kept.id) is not None


async def test_dry_run_removes_nothing(hass: HomeAssistant, hass_admin_user) -> None:
    await _setup(hass)
    stale = await _token(hass, hass_admin_user, BROWSER, timedelta(days=3))

    response = await _call(hass, dry_run=True)

    assert response["dry_run"] is True
    assert response["count"] == 1
    assert hass.auth.async_get_refresh_token(stale.id) is not None


async def test_call_data_overrides_options(
    hass: HomeAssistant, hass_admin_user
) -> None:
    await _setup(hass)
    token = await _token(hass, hass_admin_user, BROWSER, timedelta(hours=5))
    app = await _token(hass, hass_admin_user, ANDROID, timedelta(hours=5))

    response = await _call(hass, max_inactive_hours=4, exclude_clients=[])

    assert response["count"] == 2
    assert hass.auth.async_get_refresh_token(token.id) is None
    assert hass.auth.async_get_refresh_token(app.id) is None


async def test_purge_requires_admin(
    hass: HomeAssistant, hass_read_only_user, hass_admin_user
) -> None:
    await _setup(hass)
    stale = await _token(hass, hass_admin_user, BROWSER, timedelta(days=3))

    with pytest.raises(Unauthorized):
        await _call(hass, context=Context(user_id=hass_read_only_user.id))

    assert hass.auth.async_get_refresh_token(stale.id) is not None


async def test_purge_without_entry_fails(hass: HomeAssistant) -> None:
    assert await async_setup_component(hass, DOMAIN, {})

    with pytest.raises(ServiceValidationError):
        await _call(hass)


async def test_unload(hass: HomeAssistant) -> None:
    entry = await _setup(hass)
    assert await hass.config_entries.async_unload(entry.entry_id)
