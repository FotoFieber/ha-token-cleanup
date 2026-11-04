# Changelog

## 0.1.0

- First release: action `token_cleanup.purge` removes login (refresh) tokens
  unused for longer than a configurable limit (default 48 h). Long-lived access
  tokens, system tokens and the Companion apps are kept. Supports dry runs and
  returns a summary. UI setup and options flow.
