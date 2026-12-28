# Changelog

## Unreleased

- Requires Home Assistant 2025.6.0. The minimum was given as 2025.1.0, but the
  integration never loaded on versions before 2025.6.
- Added an integration category to the manifest.

## 0.1.0

- First release: action `token_cleanup.purge` removes login (refresh) tokens
  unused for longer than a configurable limit (default 48 h). Long-lived access
  tokens, system tokens and the Companion apps are kept. Supports dry runs and
  returns a summary. UI setup and options flow.
