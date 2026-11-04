# SPDX-License-Identifier: Apache-2.0
"""Config flow for the Token Cleanup integration."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TextSelector,
    TextSelectorConfig,
)
import voluptuous as vol

from .const import (
    CONF_EXCLUDE_CLIENTS,
    CONF_MAX_INACTIVE_HOURS,
    DEFAULT_EXCLUDE_CLIENTS,
    DEFAULT_MAX_INACTIVE_HOURS,
    DOMAIN,
    MIN_MAX_INACTIVE_HOURS,
)

TITLE = "Token Cleanup"


def _schema(options: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(
                CONF_MAX_INACTIVE_HOURS,
                default=options.get(
                    CONF_MAX_INACTIVE_HOURS, DEFAULT_MAX_INACTIVE_HOURS
                ),
            ): NumberSelector(
                NumberSelectorConfig(
                    min=MIN_MAX_INACTIVE_HOURS,
                    step=1,
                    mode=NumberSelectorMode.BOX,
                    unit_of_measurement="h",
                )
            ),
            vol.Optional(
                CONF_EXCLUDE_CLIENTS,
                default=options.get(CONF_EXCLUDE_CLIENTS, DEFAULT_EXCLUDE_CLIENTS),
            ): TextSelector(TextSelectorConfig(multiple=True)),
        }
    )


def _normalize(user_input: dict[str, Any]) -> dict[str, Any]:
    return {
        CONF_MAX_INACTIVE_HOURS: int(user_input[CONF_MAX_INACTIVE_HOURS]),
        CONF_EXCLUDE_CLIENTS: [
            client.strip()
            for client in user_input.get(CONF_EXCLUDE_CLIENTS, [])
            if client.strip()
        ],
    }


class TokenCleanupConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the initial setup."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the defaults used by the purge action."""
        if user_input is not None:
            return self.async_create_entry(
                title=TITLE, data={}, options=_normalize(user_input)
            )
        return self.async_show_form(step_id="user", data_schema=_schema({}))

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow."""
        return TokenCleanupOptionsFlow()


class TokenCleanupOptionsFlow(OptionsFlow):
    """Change the defaults used by the purge action."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show and store the options."""
        if user_input is not None:
            return self.async_create_entry(data=_normalize(user_input))
        return self.async_show_form(
            step_id="init", data_schema=_schema(dict(self.config_entry.options))
        )
