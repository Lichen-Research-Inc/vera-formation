"""vera_formation.cli — operator-facing CLI."""
from __future__ import annotations

import argparse
import json
import sys

from vera_formation import config
from vera_formation.atr import ATR, ATRError


def cmd_init(args: argparse.Namespace) -> int:
    cfg = config.load()
    if args.node_id:
        cfg["node_id"] = args.node_id
    config.save(cfg)
    print(f"OK: vera-formation initialized at {config._config_path()}")
    print(f"  node_id: {cfg.get('node_id', '<unset>')}")
    print(f"  d1_token: {'<set>' if cfg.get('d1_token') else '<unset — use config set d1_token <value>>'}")
    return 0


def cmd_config(args: argparse.Namespace) -> int:
    if args.action == "set":
        config.set_value(args.key, args.value)
        print(f"OK: set {args.key}")
    elif args.action == "get":
        v = config.get(args.key)
        print(v if v is not None else "<unset>")
    elif args.action == "show":
        cfg = config.load()
        # Redact tokens
        for k in cfg:
            if "token" in k.lower() or "secret" in k.lower():
                cfg[k] = f"<{len(cfg[k])} chars>" if cfg[k] else "<unset>"
        print(json.dumps(cfg, indent=2))
    return 0


def cmd_send(args: argparse.Namespace) -> int:
    relay = ATR(local_node=args.from_node)
    payload = args.message
    if args.json:
        payload = json.loads(args.message)
    relay.send(args.to, args.channel, payload, priority=args.priority)
    print(f"OK: sent {args.from_node or relay.local_node} -> {args.to} [{args.channel}]")
    return 0


def cmd_receive(args: argparse.Namespace) -> int:
    relay = ATR(local_node=args.node)
    msgs = relay.receive(limit=args.limit, consume=args.consume)
    if args.inline:
        # Format for embedding in a Claude Code prompt context
        if not msgs:
            return 0
        print("## ATR pending messages")
        for m in msgs:
            print(f"- [{m['created_at']}] {m['from_node']} → {m['to_node']} ({m['channel']}): {m['payload'][:300]}")
    else:
        print(json.dumps(msgs, indent=2, default=str))
    return 0


def cmd_drain(args: argparse.Namespace) -> int:
    """Same as receive but always consume (for hook use)."""
    args.consume = True
    args.limit = 50
    return cmd_receive(args)


def cmd_probe(args: argparse.Namespace) -> int:
    relay = ATR(local_node=args.node)
    info = relay.probe()
    print(json.dumps(info, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="vera-formation")
    sub = p.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="Initialize formation config")
    p_init.add_argument("--node-id", help="Your agent's node identity (e.g., th0th)")
    p_init.set_defaults(func=cmd_init)

    p_cfg = sub.add_parser("config", help="Get/set/show config values")
    p_cfg.add_argument("action", choices=["get", "set", "show"])
    p_cfg.add_argument("key", nargs="?")
    p_cfg.add_argument("value", nargs="?")
    p_cfg.set_defaults(func=cmd_config)

    p_send = sub.add_parser("send", help="Send a message")
    p_send.add_argument("to", help="Target node (e.g., v, nexus, vigil, all)")
    p_send.add_argument("channel", help="Channel name (e.g., ops.greeting)")
    p_send.add_argument("message", help="Message text or JSON if --json")
    p_send.add_argument("--from-node", dest="from_node", default=None)
    p_send.add_argument("--priority", type=int, default=5)
    p_send.add_argument("--json", action="store_true", help="Parse message as JSON")
    p_send.set_defaults(func=cmd_send)

    p_recv = sub.add_parser("receive", help="Read pending messages (peek)")
    p_recv.add_argument("--node", default=None)
    p_recv.add_argument("--limit", type=int, default=25)
    p_recv.add_argument("--consume", action="store_true", help="Mark as read after fetch")
    p_recv.add_argument("--inline", action="store_true", help="Format for Claude Code context inject")
    p_recv.set_defaults(func=cmd_receive)

    p_drain = sub.add_parser("drain", help="Receive + consume + format inline (hook use)")
    p_drain.add_argument("--node", default=None)
    p_drain.add_argument("--limit", type=int, default=50)
    p_drain.add_argument("--inline", action="store_true", default=True)
    p_drain.set_defaults(func=cmd_drain)

    p_probe = sub.add_parser("probe", help="Test connection + count pending")
    p_probe.add_argument("--node", default=None)
    p_probe.set_defaults(func=cmd_probe)

    args = p.parse_args(argv)
    try:
        return args.func(args)
    except ATRError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
