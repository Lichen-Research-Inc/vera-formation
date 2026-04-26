"""vera-formation CLI.

Subcommands:
  config   — interactive credential setup. Prompts for VERA_D1_TOKEN, writes
             ~/.secrets.json (chmod 600). Refuses /mnt/c/ paths on WSL2.
  probe    — one-shot ATR connectivity test (token validation + round-trip).
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import sys
from getpass import getpass
from pathlib import Path


def _is_wsl_drvfs(path: Path) -> bool:
    """True if path lives under /mnt/<letter>/ (WSL2 DrvFs — Unix perms theatrical)."""
    p_str = str(path.resolve())
    return p_str.startswith("/mnt/") and len(p_str.split("/", 3)) >= 3 and len(p_str.split("/", 3)[2]) == 1


def cmd_config(args) -> int:
    target = Path(args.path) if args.path else Path.home() / ".secrets.json"
    if _is_wsl_drvfs(target):
        print(
            f"REFUSED: {target} lives on WSL2 DrvFs. chmod 600 is theatrical there "
            f"(DrvFs ignores Unix perms). Move your config to WSL2-native /home/<user>/ "
            f"and re-run.",
            file=sys.stderr,
        )
        return 2
    print(f"vera-formation config — writing credentials to {target}")
    print("Token at https://dash.cloudflare.com/profile/api-tokens (D1:Edit scope).")
    token = getpass("VERA_D1_TOKEN (input hidden): ").strip()
    if not token:
        print("REFUSED: empty token.", file=sys.stderr)
        return 1
    existing: dict = {}
    if target.exists():
        try:
            existing = json.loads(target.read_text())
        except Exception:
            print(f"WARN: {target} exists but is not valid JSON — keeping a backup at {target}.bak")
            target.rename(target.with_suffix(target.suffix + ".bak"))
    existing["VERA_D1_TOKEN"] = token
    target.write_text(json.dumps(existing, indent=2) + "\n")
    try:
        os.chmod(target, 0o600)
    except OSError as e:
        print(f"WARN: chmod 600 failed: {e}")
    print(f"OK: token written to {target} (chmod 600). Run `vera-formation probe` to verify.")
    return 0


def cmd_probe(args) -> int:
    from vera_formation import ATR
    atr = ATR(local_node=args.local_node)
    print(f"ATR.local_node = {atr.local_node}")
    if not atr._token:
        print("FAIL: no token configured. Run `vera-formation config` first.", file=sys.stderr)
        return 1
    rows = atr._query("SELECT 1 AS probe", [])
    if rows and rows[0].get("probe") == 1:
        print("OK: D1 round-trip succeeded.")
        return 0
    print("FAIL: D1 round-trip returned no rows. Check token + endpoint.", file=sys.stderr)
    return 1


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="vera-formation")
    sub = p.add_subparsers(dest="cmd", required=True)
    p_cfg = sub.add_parser("config", help="interactive credential setup")
    p_cfg.add_argument("--path", help="path to .secrets.json (default: ~/.secrets.json)")
    p_cfg.set_defaults(func=cmd_config)
    p_probe = sub.add_parser("probe", help="one-shot ATR connectivity test")
    p_probe.add_argument("--local-node", default="probe", help="node id for the probe (default: probe)")
    p_probe.set_defaults(func=cmd_probe)
    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
