"""ATR — Aether Task Relay.

Cross-node messaging via Cloudflare D1. Ported from Vera-internal `lib/d1_relay.py`,
extracted as a clean public API for `vera-formation` package consumers.

Carries the VER-1381 ATR-WAKE AXIOM: every send auto-wakes the recipient (inbox.md
push for Kai-facing desktop panes, tmux inject for terminal panes), unless the
channel is in the noise-skip list (state.dmn, ops.heartbeat, etc) or the caller
explicitly passes wake=False.
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any, Optional

import httpx

logger = logging.getLogger(__name__)

# Cloudflare D1 configuration — these are public infrastructure constants for the
# Vera-org formation. Operators on other formations would override at construction.
D1_DATABASE_ID = os.environ.get("VERA_D1_DATABASE_ID", "f0670283-b7dd-49b0-a621-5166884f42fa")
D1_ACCOUNT_ID = os.environ.get("VERA_D1_ACCOUNT_ID", "445a8bfd3132629f6cbeac5b5e9eba5d")

# Noise channels — high-frequency state broadcasts that should NOT auto-wake recipients.
# Per VER-1381, the wake axiom defaults to ON; this skip list is the explicit exception.
SKIP_CHANNELS = {
    "state.dmn",
    "state.dmn.transition",
    "state.activity",
    "state.mac",
    "state.fleet",
    "state.heartbeat",
    "ops.presence",
    "ops.heartbeat",
    "ops.health",
    "result.ops.urgent",
}


def _api_url(account_id: str, database_id: str) -> str:
    return f"https://api.cloudflare.com/client/v4/accounts/{account_id}/d1/database/{database_id}/query"


def _load_token(secrets_path: Optional[Path] = None) -> Optional[str]:
    """Load Cloudflare D1 token from .secrets.json or env."""
    if env_token := os.environ.get("VERA_D1_TOKEN"):
        return env_token
    candidates = (
        [secrets_path] if secrets_path else [
            Path.home() / ".secrets.json",
            Path.home() / ".vera-formation" / "secrets.json",
        ]
    )
    for p in candidates:
        if p and p.exists():
            try:
                data = json.loads(p.read_text())
                token = data.get("VERA_D1_TOKEN") or data.get("cloudflare_d1_token")
                if token:
                    return token
            except Exception as e:
                logger.debug(f"failed to read {p}: {e}")
    return None


class ATR:
    """Aether Task Relay — cross-node messaging client."""

    def __init__(
        self,
        local_node: str,
        token: Optional[str] = None,
        account_id: Optional[str] = None,
        database_id: Optional[str] = None,
        wake_handlers: Optional[list] = None,
    ):
        self.local_node = local_node
        self._token = token or _load_token()
        self._account_id = account_id or D1_ACCOUNT_ID
        self._database_id = database_id or D1_DATABASE_ID
        self._wake_handlers = wake_handlers or []
        if not self._token:
            logger.warning(
                "ATR initialized without token. Calls will fail. "
                "Set VERA_D1_TOKEN env or run `vera-formation config`."
            )

    def _query(self, sql: str, params: Optional[list] = None) -> list[dict[str, Any]]:
        if not self._token:
            return []
        body: dict[str, Any] = {"sql": sql}
        if params:
            body["params"] = params
        try:
            resp = httpx.post(
                _api_url(self._account_id, self._database_id),
                headers={
                    "Authorization": f"Bearer {self._token}",
                    "Content-Type": "application/json",
                },
                json=body,
                timeout=10.0,
            )
            if resp.status_code != 200:
                logger.error(f"D1 API error {resp.status_code}: {resp.text[:200]}")
                return []
            data = resp.json()
            if data.get("success") and data.get("result"):
                for result_set in data["result"]:
                    if result_set.get("results"):
                        return result_set["results"]
            return []
        except Exception as e:
            logger.error(f"D1 query failed: {e}")
            return []

    def send(
        self,
        to_node: str,
        channel: str,
        payload: dict,
        priority: int = 5,
        wake: bool = True,
    ) -> bool:
        """Send a message via D1 relay.

        VER-1381 ATR-WAKE AXIOM: wake=True (default) fires registered wake handlers
        after the D1 insert succeeds. Pass wake=False only for noise channels that
        should not interrupt the recipient.
        """
        sql = (
            "INSERT INTO vns_messages (from_node, to_node, channel, payload, priority) "
            "VALUES (?, ?, ?, ?, ?)"
        )
        try:
            self._query(
                sql,
                [self.local_node, to_node, channel, json.dumps(payload), priority],
            )
        except Exception as e:
            logger.error(f"ATR send to {to_node}/{channel} failed: {e}")
            return False
        if (
            wake
            and channel not in SKIP_CHANNELS
            and to_node != self.local_node
        ):
            for handler in self._wake_handlers:
                try:
                    handler(to_node, self.local_node, channel, payload)
                except Exception as e:
                    logger.warning(f"wake handler failed for {to_node}/{channel}: {e}")
        return True

    def receive(
        self,
        node: Optional[str] = None,
        limit: int = 10,
        consume: bool = True,
    ) -> list[dict[str, Any]]:
        """Pull pending messages addressed to `node` (defaults to local_node).

        consume=True marks them read after retrieval.
        """
        target = node or self.local_node
        rows = self._query(
            "SELECT id, from_node, to_node, channel, payload, priority, created_at "
            "FROM vns_messages WHERE to_node = ? AND status IN ('pending', 'unread') "
            "ORDER BY priority DESC, created_at ASC LIMIT ?",
            [target, limit],
        )
        results = []
        for row in rows:
            payload_str = row.get("payload", "{}")
            try:
                row["payload"] = json.loads(payload_str) if isinstance(payload_str, str) else payload_str
            except Exception:
                row["payload"] = payload_str
            results.append(row)
            if consume:
                self._query(
                    "UPDATE vns_messages SET status = 'read', read_at = datetime('now') WHERE id = ?",
                    [row.get("id", 0)],
                )
        return results

    def register_wake_handler(self, handler):
        """Add a wake handler. Signature: handler(to_node, from_node, channel, payload)."""
        self._wake_handlers.append(handler)
