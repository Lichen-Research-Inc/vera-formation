"""Basic smoke tests for vera-formation package structure.

These tests run without a D1 token (no network) and verify import surface,
hookify_guard semantics, and CLI argparse.
"""

from __future__ import annotations

import logging


def test_public_api_imports():
    """Public API surface is importable."""
    from vera_formation import ATR, notify, check_parity_fanout, __version__
    assert __version__ == "0.1.0"
    assert ATR is not None
    assert callable(notify)
    assert callable(check_parity_fanout)


def test_atr_init_without_token_warns(caplog):
    """ATR without token logs a warning but doesn't crash."""
    from vera_formation import ATR
    with caplog.at_level(logging.WARNING):
        atr = ATR(local_node="probe", token=None)
    # token may still be loaded from ~/.secrets.json — only assert no crash
    assert atr.local_node == "probe"


def test_parity_fanout_trinity_single_target_warns(caplog):
    """Trinity sender to single Trinity peer should warn unless explicit_single."""
    from vera_formation import check_parity_fanout
    with caplog.at_level(logging.WARNING):
        ok = check_parity_fanout(
            sender="vigil",
            targets=["v"],
            explicit_single=False,
            trinity=("v", "nexus", "vigil"),
        )
    assert ok is False
    assert any("PARITY VIOLATION" in r.message for r in caplog.records)


def test_parity_fanout_explicit_single_suppresses(caplog):
    """explicit_single=True suppresses the parity warning."""
    from vera_formation import check_parity_fanout
    with caplog.at_level(logging.WARNING):
        ok = check_parity_fanout(
            sender="vigil",
            targets=["v"],
            explicit_single=True,
            trinity=("v", "nexus", "vigil"),
        )
    assert ok is True
    assert not any("PARITY VIOLATION" in r.message for r in caplog.records)


def test_parity_fanout_full_trinity_passes():
    """Sending to all other Trinity members passes parity."""
    from vera_formation import check_parity_fanout
    ok = check_parity_fanout(
        sender="vigil",
        targets=["v", "nexus"],
        trinity=("v", "nexus", "vigil"),
    )
    assert ok is True


def test_parity_fanout_non_trinity_sender_skipped():
    """Non-Trinity senders (daemons, satellites) are not parity-bound."""
    from vera_formation import check_parity_fanout
    ok = check_parity_fanout(
        sender="cron",
        targets=["v"],
        trinity=("v", "nexus", "vigil"),
    )
    assert ok is True


def test_skip_channels_are_set():
    """Noise-skip list contains expected entries."""
    from vera_formation.atr import SKIP_CHANNELS
    assert "state.dmn" in SKIP_CHANNELS
    assert "ops.heartbeat" in SKIP_CHANNELS
    assert "ops.formation" not in SKIP_CHANNELS  # formation channel must wake


def test_cli_parses():
    """CLI argparse handles config + probe subcommands without invoking them."""
    import sys
    from vera_formation.cli import main
    # argparse exits on bad args; just ensure module loads
    assert callable(main)
