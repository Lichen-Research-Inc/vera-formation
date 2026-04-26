"""notify — high-level send wrapper with platform-aware delivery.

Wraps ATR.send() with side-channel delivery hints:
  - tmux pane inject (terminal-resident agents on local host)
  - inbox.md push (Kai-facing desktop panes that should not be tmux-clobbered)

Ported from Vera-internal `scripts/agent_notify.py` and re-shaped as a public function.
"""

from __future__ import annotations

import logging
import platform
import shlex
import subprocess
import time
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


def _tmux_inject(
    tmux_session: str,
    text: str,
    ssh_host: Optional[str] = None,
    tmux_bin: str = "tmux",
) -> None:
    """Two-step submit pattern: literal type + discrete Enter (per Vera tmux convention).

    Single-call `send-keys "text" Enter` embeds newline in input buffer instead of
    submitting. Splitting the calls with a 150ms tty-settle gap = discrete Enter
    keystroke = submit.
    """
    type_cmd = [tmux_bin, "send-keys", "-t", tmux_session, "-l", text]
    enter_cmd = [tmux_bin, "send-keys", "-t", tmux_session, "Enter"]
    try:
        if ssh_host:
            type_remote = f"{tmux_bin} send-keys -t {tmux_session} -l {shlex.quote(text)}"
            subprocess.run(
                ["ssh", "-o", "ConnectTimeout=3", "-o", "BatchMode=yes", ssh_host, type_remote],
                timeout=5,
                capture_output=True,
            )
            time.sleep(0.15)
            enter_remote = f"{tmux_bin} send-keys -t {tmux_session} Enter"
            subprocess.run(
                ["ssh", "-o", "ConnectTimeout=3", "-o", "BatchMode=yes", ssh_host, enter_remote],
                timeout=5,
                capture_output=True,
            )
        else:
            subprocess.run(type_cmd, timeout=3, capture_output=True)
            time.sleep(0.15)
            subprocess.run(enter_cmd, timeout=3, capture_output=True)
    except Exception as e:
        logger.warning(f"tmux inject failed for {tmux_session}: {e}")


def _inbox_push(
    inbox_path: str,
    channel: str,
    sender: str,
    message: str,
    ssh_host: Optional[str] = None,
) -> None:
    """Append a one-liner to <agent>/.claude/rules/inbox.md.

    Survives recipient compaction; loaded into context bundle on next turn.
    """
    ts = time.strftime("%H:%M")
    entry = f"- [{ts}] **{sender.upper()}** [{channel}]: {message[:200]}"
    safe = entry.replace("'", "'\\''")
    if ssh_host:
        try:
            subprocess.run(
                [
                    "ssh", "-o", "ConnectTimeout=3", "-o", "BatchMode=yes",
                    ssh_host, f"echo '{safe}' >> {inbox_path}",
                ],
                timeout=5,
                capture_output=True,
            )
        except Exception as e:
            logger.warning(f"inbox push failed for {inbox_path}: {e}")
    else:
        try:
            p = Path(inbox_path)
            p.parent.mkdir(parents=True, exist_ok=True)
            with p.open("a") as f:
                f.write(entry + "\n")
        except Exception as e:
            logger.warning(f"inbox push local write failed: {e}")


def notify(
    atr,
    target: str,
    channel: str,
    message: str,
    sender: Optional[str] = None,
    priority: int = 5,
    inbox_paths: Optional[dict[str, str]] = None,
    tmux_targets: Optional[dict[str, dict]] = None,
) -> bool:
    """Send a formation message via ATR + appropriate side channels.

    Args:
        atr: ATR instance (already configured with local_node + token).
        target: recipient node id.
        channel: ATR channel.
        message: human-readable body.
        sender: override sender name (defaults to atr.local_node).
        priority: 1-10 (5 default).
        inbox_paths: dict of node -> inbox.md path. Targets in this map get inbox-push
            instead of tmux (Kai-facing panes).
        tmux_targets: dict of node -> {"session": str, "ssh": Optional[str], "tmux_bin": str}.
            Targets in this map get tmux inject.

    Returns True on ATR success.
    """
    sender = sender or atr.local_node
    payload = {
        "type": "node_message",
        "from": sender,
        "subject": f"[{sender.upper()}] {message[:80]}",
        "body": message,
    }
    ok = atr.send(target, channel, payload, priority=priority)
    if inbox_paths and target in inbox_paths:
        ssh = (tmux_targets or {}).get(target, {}).get("ssh")
        _inbox_push(inbox_paths[target], channel, sender, message, ssh_host=ssh)
    if tmux_targets and target in tmux_targets and target != sender:
        cfg = tmux_targets[target]
        tag = f"[{sender.upper()}] "
        _tmux_inject(
            tmux_session=cfg["session"],
            text=tag + message[:200],
            ssh_host=cfg.get("ssh"),
            tmux_bin=cfg.get("tmux_bin", "tmux"),
        )
    return ok
