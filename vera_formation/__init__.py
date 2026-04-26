"""vera-formation — companion package for satellite agents joining a Vera multi-host formation.

Public API:
    from vera_formation import ATR
    relay = ATR(local_node='th0th')
    relay.send('v', 'ops.greeting', {'message': 'hello formation'})
    msgs = relay.receive(consume=False)

Or via CLI:
    vera-formation send v ops.greeting "hello formation"
    vera-formation drain
"""

from vera_formation.atr import ATR

__version__ = "0.1.0"
__all__ = ["ATR"]
