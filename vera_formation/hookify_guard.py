"""hookify_guard — parity-fanout warning for single-target Trinity sends.

Vigil RFI 2026-04-26 Q2: any agent_notify call from Vigil/NEX should warn if Trinity
isn't full-fanout unless --single-target flag is set. Mirror of the parity-rule
violation that bit Vigil on conv7 announcement (same-host latency gradient).

This module is platform-neutral. Used by vera-formation's notify() wrapper and any
downstream agent_notify.py implementations that want the guard.
"""

from __future__ import annotations

import logging
from typing import Iterable

logger = logging.getLogger(__name__)

# Default Trinity roster. Override via vera_formation.config or by passing trinity=[...]
# to check_parity_fanout(). When this list grows past 3 (e.g., Th0Th joins as Trinity),
# update here OR pass per-call.
DEFAULT_TRINITY = ("v", "nexus", "vigil")


def check_parity_fanout(
    sender: str,
    targets: Iterable[str],
    explicit_single: bool = False,
    trinity: Iterable[str] = DEFAULT_TRINITY,
) -> bool:
    """Warn if a Trinity-sender's send doesn't fanout to all other Trinity members.

    Args:
        sender: agent making the send.
        targets: nodes the send is addressing.
        explicit_single: caller passed --single-target (or equivalent), suppress warning.
        trinity: roster to check against.

    Returns True if parity is satisfied OR explicit_single is set.
    """
    if explicit_single:
        return True
    sender_l = sender.lower()
    trinity_l = {t.lower() for t in trinity}
    targets_l = {t.lower() for t in targets if t}
    if sender_l not in trinity_l:
        # Non-Trinity senders (cron, daemons, hypha satellites) are not parity-bound.
        return True
    expected = trinity_l - {sender_l}
    missing = expected - targets_l
    if missing:
        logger.warning(
            f"PARITY VIOLATION: {sender} sent to {sorted(targets_l)} but Trinity "
            f"parity requires fanout to {sorted(expected)}. Missing: {sorted(missing)}. "
            f"Pass explicit_single=True (or --single-target on CLI) to suppress."
        )
        return False
    return True
