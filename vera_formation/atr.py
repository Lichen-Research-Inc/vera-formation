"""vera_formation/atr — Aether Task Relay primitives (Cloudflare D1 message bus).

Ported from V's lib/d1_relay.py — extracted core send/receive primitives without
the Vera-internal RECCE bridge code (RECCE was a 2025-era proxy node, retired).

Schema target: vns_messages (id, from_node, to_node, channel, payload, priority,
status, created_at, claimed_by, claimed_at). Same table V/NEX/Vigil/Demerzel use.
"""
from __future__ import annotations

import json
import logging
import time
from typing import Any, Optional

import httpx

from vera_formation.config import D1_API_BASE, d1_token, node_id

log = logging.getLogger("vera_formation.atr")

# Canonical node aliases (same as Vera's lib/d1_relay.py)
_NODE_ALIASES = {
    "v-cli": "v",
    "v-ails": "v",
    "V": "v",
    "desktop": "v",
    "nex": "nexus",
    "nexus-mac": "nexus",
    "mac": "nexus",
    "vigil-bot": "vigil",
}


def _canonical(name: str) -> str:
    return _NODE_ALIASES.get(name, name)


class ATRError(Exception):
    """Raised on D1 API or auth failures."""


class ATR:
    """Bidirectional ATR client. One per agent.

    Usage:
        relay = ATR(local_node='th0th')
        relay.send('v', 'ops.greeting', {'message': 'hello'})
        msgs = relay.receive(consume=False)
    """

    def __init__(self, local_node: Optional[str] = None, token: Optional[str] = None):
        self.local_node = _canonical(local_node or node_id() or "")
        if not self.local_node:
            raise ATRError(
                "No node id — pass local_node= or set VERA_FORMATION_NODE_ID env var "
                "or run `vera-formation init --node-id <id>`"
            )
        self._token = token or d1_token()
        if not self._token:
            raise ATRError(
                "No D1 token — set VERA_FORMATION_D1_TOKEN env var or run "
                "`vera-formation config set d1_token <token>`"
            )
        # Aliases this node receives under (poll for all of them)
        self._local_aliases = {self.local_node, "all"}
        for alias, canonical in _NODE_ALIASES.items():
            if canonical == self.local_node:
                self._local_aliases.add(alias)

    # ------------------------------------------------------------------
    # D1 API plumbing
    # ------------------------------------------------------------------

    def _query(self, sql: str, params: Optional[list] = None) -> list[dict]:
        body: dict[str, Any] = {"sql": sql}
        if params is not None:
            body["params"] = params
        try:
            resp = httpx.post(
                D1_API_BASE,
                headers={
                    "Authorization": f"Bearer {self._token}",
                    "Content-Type": "application/json",
                },
                json=body,
                timeout=15,
            )
        except httpx.HTTPError as e:
            raise ATRError(f"D1 request failed: {e}") from e
        if resp.status_code != 200:
            raise ATRError(f"D1 HTTP {resp.status_code}: {resp.text[:200]}")
        data = resp.json()
        if not data.get("success"):
            raise ATRError(f"D1 error: {data.get('errors')}")
        # D1 returns [{ "results": [...], "meta": {...} }]
        result_blocks = data.get("result", [])
        if not result_blocks:
            return []
        return result_blocks[0].get("results", []) or []

    # ------------------------------------------------------------------
    # send / receive
    # ------------------------------------------------------------------

    def send(
        self,
        to_node: str,
        channel: str,
        payload: Any,
        priority: int = 5,
    ) -> int:
        """Insert a message addressed to to_node on channel.

        priority: 1=lowest, 10=highest. Used by recipients for sorting.
        Returns the inserted message id.
        """
        to_node = _canonical(to_node)
        if not isinstance(payload, str):
            payload = json.dumps(payload, default=str)
        sql = (
            "INSERT INTO vns_messages (from_node, to_node, channel, payload, priority, "
            "status, created_at) VALUES (?, ?, ?, ?, ?, 'unread', datetime('now'))"
        )
        # D1 doesn't return last_insert_rowid in the same way as sqlite — use a
        # follow-up query. For v0.1 we return 0; CLI users can `vera-formation receive`
        # to confirm.
        self._query(sql, [self.local_node, to_node, channel, payload, priority])
        return 0

    def receive(self, limit: int = 25, consume: bool = False) -> list[dict]:
        """Pull messages addressed to this node.

        consume=False (default): peek only (status stays 'unread').
        consume=True: mark as 'read' after fetch (CAS-claim shape).

        Returns list of {id, from_node, to_node, channel, payload, created_at}.
        """
        # Use IN-clause for aliases
        placeholders = ",".join("?" for _ in self._local_aliases)
        sql = (
            f"SELECT id, from_node, to_node, channel, payload, priority, status, "
            f"created_at FROM vns_messages "
            f"WHERE to_node IN ({placeholders}) AND status = 'unread' "
            f"ORDER BY created_at DESC LIMIT ?"
        )
        params = [*self._local_aliases, limit]
        rows = self._query(sql, params)
        if consume and rows:
            ids = [r["id"] for r in rows]
            id_placeholders = ",".join("?" for _ in ids)
            self._query(
                f"UPDATE vns_messages SET status='read', claimed_by=?, "
                f"claimed_at=datetime('now') WHERE id IN ({id_placeholders})",
                [self.local_node, *ids],
            )
        return rows

    def probe(self) -> dict:
        """Test connection — counts pending messages for this node."""
        placeholders = ",".join("?" for _ in self._local_aliases)
        sql = (
            f"SELECT COUNT(*) as cnt FROM vns_messages "
            f"WHERE to_node IN ({placeholders}) AND status = 'unread'"
        )
        rows = self._query(sql, list(self._local_aliases))
        cnt = rows[0]["cnt"] if rows else 0
        return {
            "node_id": self.local_node,
            "aliases": sorted(self._local_aliases),
            "pending_messages": cnt,
            "d1_db": "vns-relay (vera formation)",
        }

    def broadcast(self, channel: str, payload: Any, priority: int = 5) -> int:
        """Shorthand: send to to_node='all'."""
        return self.send("all", channel, payload, priority)
