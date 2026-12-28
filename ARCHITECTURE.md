# Architecture

## Goal and scope

Remove login (refresh) tokens that a Home Assistant instance no longer uses,
with a much shorter limit than the built-in expiry of 90 days. Never touch
anything that unattended clients rely on, such as long-lived access tokens,
system tokens, or the Companion apps.

Out of scope: scheduling (that is left to automations), long-lived access tokens
(their last use is not recorded by Home Assistant, see below), and logging out
users on demand.

## Building blocks

```
automation / script / Developer tools
        │  action token_cleanup.purge (admin only)
        ▼
__init__.py  ── reads defaults from the config entry options
        │       (config_flow.py: setup + options flow)
        ▼
cleanup.select_stale_tokens(users, now, limit, exclude)   pure selection
        │
        ▼
hass.auth.async_remove_refresh_token(token)   Home Assistant auth store
```

- **`cleanup.py`**: pure selection logic without side effects, unit-tested with
  in-memory `User`/`RefreshToken` objects.
- **`__init__.py`**: registers the action in `async_setup` with
  `async_register_admin_service`, so non-admin users get `Unauthorized`. The
  action works only while a config entry is loaded. It merges the call data
  with the options, removes the tokens unless `dry_run` is set, and returns and
  logs a summary without secrets.
- **`config_flow.py`**: single instance (`single_config_entry`). The setup step
  and the options flow edit the same two options.

## Decisions

- **Only `token_type == "normal"`.** Home Assistant keeps the original
  `last_used_at` of a long-lived access token: it is set when the token is
  created and is not updated when the token is used. Inactivity therefore
  cannot be judged for them, and they are always kept.
- **Activity = `last_used_at`, else `created_at`.** Home Assistant updates
  `last_used_at` each time an access token is issued from the refresh token.
  An active frontend session does that about every 30 minutes, so the minimum
  limit of one hour cannot hit a session in use.
- **Strictly older than the limit.** A token used exactly `limit` ago is kept.
- **System-generated and deactivated users are skipped.**
- **No own schedule.** An automation decides when it runs. This keeps the
  integration free of timers and makes every removal visible in the automation's
  trace.
- **Synchronous removal.** `AuthManager.async_remove_refresh_token` is a
  callback (not a coroutine) and is called without `await`.

## Quality

- Tests: `pytest-homeassistant`, using the real auth manager for the action
  tests. Each release of it is tied to the matching Home Assistant release, so CI
  always tests against the latest stable version. A second job tests the minimum
  version from `hacs.json`.
- CI (`.github/workflows/validate.yml`): hassfest, HACS validation, ruff and
  pytest on every push and weekly.
