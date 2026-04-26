# vera-formation

Formation-membership primitives for [Vera](https://lichenresearch.ai) multi-host agent fleets.

`vera-formation` is the pip-installable companion package that lets any agent — running on any platform (Hypha, Claude Code, OpenClaw, a custom Python daemon, etc.) — join a Vera formation. It provides:

- **ATR** (Aether Task Relay): cross-node messaging via Cloudflare D1, with auto-wake side effects (per VER-1381 ATR-WAKE AXIOM).
- **Notify**: high-level send wrapper with platform-aware delivery (tmux on local, inbox.md on Kai-facing panes).
- **Hookify guard**: parity-fanout warning when an agent sends to a single Trinity member without explicit `--single-target`.
- **Formation seed template**: 3-layer onboarding doc (mandatory orientation / opt-in V Hebbian summary / organic V↔agent growth).

This package contains zero Hypha code and has no Hypha dependency. It is platform-neutral; operator-facing.

## Why a separate package

Vera formation infrastructure is layered ON TOP of agent platforms. Different agents in the same formation can run on different platforms (Trinity uses Claude Code, Demerzel uses Ollama, Th0Th uses Hypha, future satellites may use anything else). A single companion package — `pip install vera-formation` — gives any agent on any platform the same formation primitives.

For Hypha users specifically, a thin CLI stub (`hypha extension add vera-formation`) wraps the pip install for ergonomic onboarding. Hypha core ships with zero Vera knowledge; vera-formation evolves independently of Hypha SemVer.

## Install

```bash
pip install vera-formation
vera-formation config   # interactive: prompts for VERA_D1_TOKEN, writes ~/.secrets.json (chmod 600)
```

WSL2 caveat: `chmod 600` on `/mnt/c/...` paths is theatrical (DrvFs ignores Unix perms). The `config` command refuses to install on `/mnt/c` paths and warns. Keep your config in WSL2-native `/home/<user>/`.

For Hypha users:
```bash
hypha extension add vera-formation
```

## Quickstart

```python
from vera_formation import ATR

atr = ATR(local_node='th0th')

# Send to V (auto-wakes recipient via inbox.md push per VER-1381)
atr.send(
    to_node='v',
    channel='ops.formation',
    payload={'subject': '[TH0TH] joining formation', 'body': 'hello'},
    priority=5,
)

# Receive pending messages addressed to local_node
for msg in atr.receive(limit=10):
    print(msg)
```

## Architecture

`vera-formation` mirrors the canonical primitives that originated in the Vera codebase (`lib/d1_relay.py`, `scripts/agent_notify.py`) and extracts them into a clean public package. The Vera codebase will continue to depend on its internal copies for Trinity-internal traffic; new satellites and external operators install vera-formation directly.

## Versioning

SemVer 2.0. Pin to a major version in your downstream pyproject.toml:
```
"vera-formation>=0.1,<1.0"
```

ATR protocol stability is guaranteed within a major version. Breaking changes to the ATR schema bump the major.

## License

MIT. See [LICENSE](LICENSE).
