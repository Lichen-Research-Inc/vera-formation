"""vera_formation/config — operator config (node id, D1 token, formation peers).

Config lives at ~/.vera-formation/config.json by default. Override with
VERA_FORMATION_CONFIG env var.

Intentionally simple — JSON file, mode 0600 for the token. No keychain integration
(operators bring their own credential management; we're not a credential store).
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Optional

# D1 endpoint — Vera formation's canonical relay database
D1_DATABASE_ID = "f0670283-b7dd-49b0-a621-5166884f42fa"
D1_ACCOUNT_ID = "445a8bfd3132629f6cbeac5b5e9eba5d"
D1_API_BASE = (
    f"https://api.cloudflare.com/client/v4/accounts/{D1_ACCOUNT_ID}/"
    f"d1/database/{D1_DATABASE_ID}/query"
)

DEFAULT_CONFIG_PATH = Path.home() / ".vera-formation" / "config.json"


def _config_path() -> Path:
    p = os.environ.get("VERA_FORMATION_CONFIG")
    return Path(p) if p else DEFAULT_CONFIG_PATH


def load() -> dict[str, Any]:
    p = _config_path()
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text())
    except json.JSONDecodeError:
        return {}


def save(cfg: dict[str, Any]) -> None:
    p = _config_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(cfg, indent=2))
    try:
        p.chmod(0o600)
    except Exception:
        pass


def get(key: str, default: Optional[Any] = None) -> Any:
    cfg = load()
    # Env var override always wins (12-factor)
    env_key = f"VERA_FORMATION_{key.upper()}"
    if env_key in os.environ:
        return os.environ[env_key]
    return cfg.get(key, default)


def set_value(key: str, value: Any) -> None:
    cfg = load()
    cfg[key] = value
    save(cfg)


def d1_token() -> Optional[str]:
    """Resolve D1 API token from (in order): env var, config file, fail."""
    return get("d1_token")


def node_id() -> Optional[str]:
    """Resolve this agent's node identity."""
    return get("node_id")
