# Token Cleanup for Home Assistant

Every login to Home Assistant, whether from a browser, a kiosk tablet, or a
browser profile you only used once, creates a *refresh token*. Home Assistant
expires these only after 90 days without use. Until then they sit under
**Profile → Security → Refresh tokens**, and over time the list grows to dozens
of entries.

This integration adds one action, `token_cleanup.purge`. It removes login tokens
that have not been used for a configurable time, 48 hours by default. Call it from
an automation to keep the list short.

What is removed and what is kept:

| Token | Removed? |
|---|---|
| Login (refresh) tokens of browsers, kiosks and other clients, unused longer than the limit | yes |
| Tokens of the Home Assistant Companion apps (`https://home-assistant.io/android`, `https://home-assistant.io/iOS`) | no, by default (configurable) |
| Long-lived access tokens | **never** |
| System tokens and tokens of system-generated users (e.g. Supervisor, Home Assistant Cloud) | **never** |
| Tokens of deactivated users | no |

Removing a token logs out the session that used it. That client has to log in
again, which is the intended effect. A session in use is never affected, because
its token is used at least every 30 minutes.

## Installation

### HACS

1. HACS → ⋮ → *Custom repositories* → add `https://github.com/FotoFieber/ha-token-cleanup`,
   category *Integration*.
2. Install **Token Cleanup** and restart Home Assistant.

### Manual

Copy `custom_components/token_cleanup` into the `custom_components` folder of
your Home Assistant configuration, then restart Home Assistant.

## Setup

**Settings → Devices & services → Add integration → Token Cleanup.** You set two
defaults, and can change them later under *Configure*:

- **Remove login tokens unused for more than** (hours, default 48)
- **Client IDs to keep** (default: the two Companion apps)

Setting up the integration removes nothing. Tokens are only removed when the
action runs.

## Action `token_cleanup.purge`

Only administrators can call it. All fields are optional and override the
defaults for this one call:

| Field | Description |
|---|---|
| `max_inactive_hours` | Remove tokens unused for more than this many hours (≥ 1). |
| `exclude_clients` | List of client IDs whose tokens are kept. |
| `dry_run` | `true` reports what would be removed without removing anything. |

Response:

```yaml
dry_run: false
max_inactive_hours: 48
count: 2
tokens:
  - user: Alice
    client_id: https://ha.example.org/
    last_used_at: "2026-10-28T14:46:12+00:00"
  - ...
```

Each run is also written to the log at level *info* as one line with the users
and client IDs. Token values and IDs are never logged or returned.

### Try it first

Run a dry run under **Developer tools → Actions** and look at the response:

```yaml
action: token_cleanup.purge
data:
  dry_run: true
```

### Automation example

```yaml
alias: Remove inactive login tokens
triggers:
  - trigger: time
    at: "04:00:00"
actions:
  - action: token_cleanup.purge
    data:
      max_inactive_hours: 48
mode: single
```

## Finding client IDs

The client ID is the address the client logged in through, for example
`https://ha.example.org/` for the web frontend reached under that name. To see
the client IDs of your tokens, run a dry run with `exclude_clients: []` and a
small `max_inactive_hours`.

## Development

```sh
pip install pytest-homeassistant-custom-component ruff
ruff check . && ruff format --check .
python -m pytest -q
```

Git hooks: `git config core.hooksPath .githooks`. The pre-commit and pre-push
hooks run `scripts/leak-check.sh`, which uses gitleaks if it is installed and
reads an optional personal denylist from `~/.config/ha-token-cleanup/denylist`.

See [ARCHITECTURE.md](ARCHITECTURE.md) for how it works.

## License

[Apache License 2.0](LICENSE)
