"""vera-formation — formation-membership primitives for Vera multi-host agent fleets.

Public API:
    from vera_formation import ATR, notify, hookify_guard

ATR: cross-node messaging via Cloudflare D1 with auto-wake side effects (VER-1381).
notify: high-level send wrapper with platform-aware delivery.
hookify_guard: parity-fanout warning for single-target Trinity sends (Vigil RFI 2026-04-26).
"""

__version__ = "0.1.1"

from vera_formation.atr import ATR
from vera_formation.notify import notify
from vera_formation.hookify_guard import check_parity_fanout

__all__ = ["ATR", "notify", "check_parity_fanout", "__version__"]
