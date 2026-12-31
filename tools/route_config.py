"""Names, stop order and corrections for each route.

A stop is (node indexes, port, dock name, wait). The first stop is loop offset 0.
A wait of None means the table is right.
Route ids and stop order match Nauticus, so heard times need no translation.
`loop` replaces the calculated loop; the difference goes on the leg that
leaves stop number `adjust_leg`. The server clock needs loops right to about a
millisecond, because a boat makes up to 14,000 loops before its counter wraps.
Except for routes 13 and 14, these lengths were measured by Azeroth Tripview (see CREDITS.md).
"""


def _route(id, path, loop, stops, **extra):
    base = dict(id=id, path=path, stops=stops, loop=loop, adjust_leg=1,
                kind="boat", unverified=False, nauticus=True, forevertransport=True, nauticusOffset=0)
    base.update(extra)
    return base


def _stop(nodes, port, name=None, wait=None):
    return (nodes if isinstance(nodes, tuple) else (nodes,), port, name or port, wait)


ROUTES = [
    _route(1, 302, 356.28720, [_stop(7, "Orgrimmar"), _stop(28, "Undercity")], kind="zeppelin"),
    _route(2, 285, 303.46620, [_stop(20, "Orgrimmar"), _stop(4, "Grom'gol")], kind="zeppelin"),
    _route(3, 301, 335.29720, [_stop(21, "Undercity"), _stop(5, "Grom'gol")], kind="zeppelin"),
    _route(4, 241, 350.82235, [_stop(11, "Ratchet"), _stop(29, "Booty Bay")]),
    # Older Nauticus versions send a different route under this number.
    _route(5, 11167, 486.20714, [_stop(7, "Menethil Harbor"), _stop(20, "Southshore"), _stop(34, "Auberdine")],
           nauticus=False),
    _route(6, 292, 329.31492, [_stop(8, "Menethil Harbor"), _stop(21, "Theramore")]),
    _route(7, 293, 316.10283, [_stop(5, "Rut'theran"), _stop(17, "Auberdine")]),
    # The path starts and ends at this dock, so its wait is split over two nodes.
    _route(8, 303, 317.04420, [_stop((20, 1), "Feathermoon"), _stop(6, "Forgotten Coast")]),
    # A ride on 2026-12-31 was about 1 s behind this, 13,700 loops after the counter started.
    _route(11, 11616, 246.63489, [_stop(18, "Stormwind Harbor"), _stop(6, "Auberdine")],
           nauticusOffset=17.47),
    # The table says this boat waits 60 s at Zephras, but Nauticus recorded 29.6 s, and
    # only 30 s fits the measured loop.
    _route(12, 11457, 346.75970, [_stop(17, "Windshapers Dock", "Zephras Isle", wait=30), _stop(5, "Skywatch Plateau")],
           kind="zeppelin", unverified=True, nauticus=False, forevertransport=False),
    # Fitted to a recorded round trip on 2026-12-31, 9,487 loops after the counter started.
    # By then Tripview's 358.8131 was 26 s early and the calculated 358.8171 was 11 s late.
    _route(13, 11398, 358.81589, [_stop(31, "High Order Dock", "Zephras Isle"), _stop(13, "Dalaran")],
           kind="zeppelin", nauticus=False, forevertransport=False),
    # Fitted to a docking at Steamwheedle Port on 2026-12-31, and since confirmed by three
    # rides within 0.4 s. That was 12,481 loops after the counter
    # started. Tripview's estimate, 271.0363, was 17 s late by then.
    _route(14, 11391, 271.03494, [_stop(23, "Powderfuse Port"), _stop(5, "Steamwheedle Port")]),
]
