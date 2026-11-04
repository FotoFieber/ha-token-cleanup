# SPDX-License-Identifier: Apache-2.0
"""Tests for the token selection logic."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from homeassistant.auth.models import (
    TOKEN_TYPE_LONG_LIVED_ACCESS_TOKEN,
    TOKEN_TYPE_NORMAL,
    TOKEN_TYPE_SYSTEM,
    RefreshToken,
    User,
)

from custom_components.token_cleanup.cleanup import select_stale_tokens

NOW = datetime(2026, 11, 4, 12, 0, tzinfo=UTC)
LIMIT = timedelta(hours=48)
APPS = ["https://home-assistant.io/android", "https://home-assistant.io/iOS"]


def _user(name: str, *, system: bool = False, active: bool = True) -> User:
    return User(
        name=name,
        is_owner=False,
        is_active=active,
        system_generated=system,
        groups=[],
        perm_lookup=None,
    )


def _token(
    user: User,
    *,
    used_ago: timedelta | None,
    created_ago: timedelta = timedelta(days=30),
    client_id: str | None = "https://ha.example.org/",
    token_type: str = TOKEN_TYPE_NORMAL,
) -> RefreshToken:
    token = RefreshToken(
        user=user,
        client_id=client_id if token_type == TOKEN_TYPE_NORMAL else None,
        client_name="tool"
        if token_type == TOKEN_TYPE_LONG_LIVED_ACCESS_TOKEN
        else None,
        access_token_expiration=timedelta(minutes=30),
        token_type=token_type,
    )
    token.created_at = NOW - created_ago
    token.last_used_at = None if used_ago is None else NOW - used_ago
    user.refresh_tokens[token.id] = token
    return token


def _ids(stale) -> set[str]:
    return {item.token.id for item in stale}


def test_selects_only_tokens_older_than_limit() -> None:
    user = _user("alice")
    old = _token(user, used_ago=timedelta(hours=49))
    _token(user, used_ago=timedelta(hours=47))
    _token(user, used_ago=LIMIT)  # exactly at the limit: kept

    assert _ids(select_stale_tokens([user], NOW, LIMIT, APPS)) == {old.id}


def test_never_used_token_falls_back_to_creation_time() -> None:
    user = _user("alice")
    old = _token(user, used_ago=None, created_ago=timedelta(days=3))
    _token(user, used_ago=None, created_ago=timedelta(hours=1))

    assert _ids(select_stale_tokens([user], NOW, LIMIT, APPS)) == {old.id}


def test_long_lived_and_system_tokens_are_kept() -> None:
    user = _user("alice")
    _token(
        user,
        used_ago=timedelta(days=400),
        token_type=TOKEN_TYPE_LONG_LIVED_ACCESS_TOKEN,
    )
    _token(user, used_ago=timedelta(days=400), token_type=TOKEN_TYPE_SYSTEM)

    assert select_stale_tokens([user], NOW, LIMIT, APPS) == []


def test_excluded_clients_are_kept() -> None:
    user = _user("alice")
    _token(user, used_ago=timedelta(days=10), client_id=APPS[0])
    _token(user, used_ago=timedelta(days=10), client_id=APPS[1])
    browser = _token(user, used_ago=timedelta(days=10))

    assert _ids(select_stale_tokens([user], NOW, LIMIT, APPS)) == {browser.id}
    assert len(select_stale_tokens([user], NOW, LIMIT, [])) == 3


def test_system_and_inactive_users_are_skipped() -> None:
    system = _user("Supervisor", system=True)
    inactive = _user("bob", active=False)
    _token(system, used_ago=timedelta(days=10))
    _token(inactive, used_ago=timedelta(days=10))

    assert select_stale_tokens([system, inactive], NOW, LIMIT, APPS) == []


def test_result_is_sorted_and_safe_to_report() -> None:
    user = _user("alice")
    newer = _token(user, used_ago=timedelta(days=3))
    older = _token(user, used_ago=timedelta(days=9))

    stale = select_stale_tokens([user], NOW, LIMIT, APPS)

    assert [item.token.id for item in stale] == [older.id, newer.id]
    report = stale[0].as_dict()
    assert report == {
        "user": "alice",
        "client_id": "https://ha.example.org/",
        "last_used_at": (NOW - timedelta(days=9)).isoformat(),
    }
    assert older.token not in repr(stale[0])
