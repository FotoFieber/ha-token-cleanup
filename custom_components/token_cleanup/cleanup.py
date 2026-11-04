# SPDX-License-Identifier: Apache-2.0
"""Selection and removal of inactive refresh tokens.

Only refresh tokens of type ``normal`` are considered. These are created when a
user logs in through the frontend or an app. Long-lived access tokens and system
tokens are never touched.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from homeassistant.auth.models import TOKEN_TYPE_NORMAL, RefreshToken, User


@dataclass(frozen=True)
class StaleToken:
    """A refresh token selected for removal."""

    user_name: str | None
    client_id: str | None
    last_used_at: datetime
    token: RefreshToken = field(repr=False, compare=False)

    def as_dict(self) -> dict[str, str | None]:
        """Return a representation that is safe to log and to return."""
        return {
            "user": self.user_name,
            "client_id": self.client_id,
            "last_used_at": self.last_used_at.isoformat(),
        }


def last_activity(token: RefreshToken) -> datetime:
    """Return the last time the token was used, or its creation time."""
    return token.last_used_at or token.created_at


def select_stale_tokens(
    users: Iterable[User],
    now: datetime,
    max_inactive: timedelta,
    exclude_clients: Iterable[str],
) -> list[StaleToken]:
    """Return the normal refresh tokens unused for longer than ``max_inactive``.

    System-generated and deactivated users are skipped, as are tokens whose
    client ID is listed in ``exclude_clients``.
    """
    excluded = {client.strip() for client in exclude_clients if client.strip()}
    stale: list[StaleToken] = []
    for user in users:
        if user.system_generated or not user.is_active:
            continue
        for token in list(user.refresh_tokens.values()):
            if token.token_type != TOKEN_TYPE_NORMAL:
                continue
            if token.client_id in excluded:
                continue
            used = last_activity(token)
            if now - used > max_inactive:
                stale.append(
                    StaleToken(
                        user_name=user.name,
                        client_id=token.client_id,
                        last_used_at=used,
                        token=token,
                    )
                )
    stale.sort(key=lambda item: item.last_used_at)
    return stale
