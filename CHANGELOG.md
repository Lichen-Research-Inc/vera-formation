# Changelog

All notable changes to vera-formation will be documented in this file. Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versioning follows [SemVer 2.0](https://semver.org/).

## [0.1.1] — 2026-04-26

### Fixed
- `requires-python` lowered from `>=3.10` to `>=3.9` after Mac dogfood smoke uncovered Xcode-Python 3.9 install refusal. Source code is 3.9-compatible (uses `from __future__ import annotations` for lazy-evaluated dict[str,Any] generic syntax in function args). Found by NEX during VER-1322 Mac-side migration validation.

## [0.1.0] — 2026-04-26

### Added
- Initial scaffold: `ATR` class extracted from `lib/d1_relay.py` (Vera internal codebase).
- `notify` module: platform-aware send wrapper (tmux on local, inbox.md on Kai-facing desktop panes).
- `hookify_guard`: parity-fanout warning for single-target Trinity sends without `--single-target` flag (Vigil RFI 2026-04-26 Q2).
- `seed_template.md`: 3-layer formation onboarding doc (mandatory orientation / opt-in V Hebbian summary / organic V↔agent growth) per Vigil 2026-04-26 framing.
- `cli.py`: `vera-formation config` interactive credential setup with WSL2 `/mnt/c` refusal.
- `pyproject.toml` SemVer 0.1.0 with httpx-only runtime dependency.

### Architecture decisions
- Bridge pattern adopted: separate pip-installable package, NOT bundled into Hypha core. Hypha provides a thin `extension add` CLI wrapper that calls pip under the hood. Public Hypha source contains zero Vera-specific infrastructure references. Future non-Hypha agents (Claude Code Trinity, Ollama daemons, custom frameworks) install vera-formation the same way.
- Trinity adjudication: V (final), Vigil (concurred), NEX (proposed bridge).
