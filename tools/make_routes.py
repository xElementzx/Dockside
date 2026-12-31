"""Turn Blizzard's TaxiPathNode table into Dockside/Routes.lua.

    python tools/make_routes.py                 rebuild from tools/data/nodes.csv
    python tools/make_routes.py --fetch BUILD   download that build's nodes first
"""
import csv
import io
import math
import sys
import urllib.request
from pathlib import Path

from route_config import ROUTES

ROOT = Path(__file__).resolve().parent.parent
NODES = Path(__file__).resolve().parent / "data" / "nodes.csv"
OUTPUT = ROOT / "Dockside" / "Routes.lua"

BUILD = "1.60.1.71619"
SPEED = 30.0
ACCEL = 1.0
CURVE_STEPS = 200


def fetch(build):
    url = f"https://wago.tools/db2/TaxiPathNode/csv?build={build}"
    request = urllib.request.Request(url, headers={"User-Agent": "route-table-script"})
    with urllib.request.urlopen(request, timeout=60) as response:
        reader = csv.DictReader(io.StringIO(response.read().decode("utf-8")))
        wanted = {str(r["path"]) for r in ROUTES}
        rows = [row for row in reader if row["PathID"] in wanted]
    with NODES.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, reader.fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def load_nodes():
    paths = {}
    with NODES.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            paths.setdefault(int(row["PathID"]), []).append(dict(
                index=int(row["NodeIndex"]), map=int(row["ContinentID"]),
                flags=int(row["Flags"]), wait=int(row["Delay"]),
                pos=tuple(float(row[f"Loc_{i}"]) for i in range(3))))
    return paths


def _split_at_jumps(nodes):
    nodes = sorted(nodes, key=lambda n: n["index"])
    pieces = [[]]
    for node, following in zip(nodes, nodes[1:] + [None]):
        pieces[-1].append(node)
        if following and (node["flags"] & 1 or node["map"] != following["map"]):
            pieces.append([])
    return pieces


def _curve_length(a, b, c, d):
    """Length of the uniform Catmull-Rom curve from b to c."""
    def point(t):
        return tuple(0.5 * (2 * q + (r - p) * t + (2 * p - 5 * q + 4 * r - s) * t * t
                            + (3 * q - p - 3 * r + s) * t ** 3)
                     for p, q, r, s in zip(a, b, c, d))
    points = [point(i / CURVE_STEPS) for i in range(CURVE_STEPS + 1)]
    return sum(math.dist(p, q) for p, q in zip(points, points[1:]))


def _legs(nodes):
    """The loop as [[stop node, distance to the next stop], ...], and the
    distance from the start of the path to the first of those stops."""
    legs, before_first_stop = [], 0.0
    for piece in _split_at_jumps(nodes):
        if len(piece) < 2:
            continue  # a lone point between two jumps
        pos = [n["pos"] for n in piece]
        # End points only shape the curve, unless the boat stops there or jumps from there.
        first = 0 if piece[0]["wait"] else 1
        ends_here = piece[-1]["wait"] or piece[-1]["flags"] & 1
        last = len(piece) - (1 if ends_here else 2)
        lead_in = tuple(2 * p - q for p, q in zip(pos[0], pos[1]))
        for i in range(first, last + 1):
            if piece[i]["wait"]:
                legs.append([piece[i], 0.0])
            if i < last:
                length = _curve_length(pos[i - 1] if i else lead_in, pos[i], pos[i + 1],
                                       pos[min(i + 2, len(pos) - 1)])
                if legs:
                    legs[-1][1] += length
                else:
                    before_first_stop += length
    legs[-1][1] += before_first_stop
    return legs, before_first_stop


def _sail_time(length):
    if length >= SPEED * SPEED / ACCEL:
        return length / SPEED + SPEED / ACCEL
    return 2 * math.sqrt(length / ACCEL)


def _braking_time(length):
    """Time to cover the last `length` yards before a stop."""
    braking = SPEED * SPEED / ACCEL / 2
    if length >= braking:
        return (length - braking) / SPEED + SPEED / ACCEL
    return math.sqrt(2 * length / ACCEL)


def build_route(nodes, cfg):
    legs, lead_in = _legs(nodes)
    start = next(i for i, (node, _) in enumerate(legs) if node["index"] == cfg["stops"][0][0][0])
    # When the boat reaches our first stop, counted from the start of the path.
    clock_offset = _braking_time(lead_in) + sum(
        node["wait"] + _sail_time(length) for node, length in legs[:start])
    legs = legs[start:] + legs[:start]

    stops, clock = [], 0.0
    for wanted, port, name, fixed_wait in cfg["stops"]:
        node, wait = legs[0][0], 0
        for index in wanted:
            here, length = legs.pop(0)
            if here["index"] != index:
                raise ValueError(f"route {cfg['id']}: expected node {index}, found {here['index']}")
            wait += here["wait"]
        wait = fixed_wait or wait
        stops.append(dict(port=port, name=name, arrive=clock, depart=clock + wait,
                          map=node["map"], x=node["pos"][0], y=node["pos"][1]))
        clock += wait + _sail_time(length)
    if legs:
        raise ValueError(f"route {cfg['id']}: {len(legs)} stops missing from the config")

    change = cfg["loop"] - clock
    for stop in stops[cfg["adjust_leg"]:]:
        stop["arrive"] += change
        stop["depart"] += change
    keep = ("id", "unverified", "nauticus", "forevertransport", "nauticusOffset")
    return dict(loop=cfg["loop"], stops=stops, correction=change, clockOffset=clock_offset, **{k: cfg[k] for k in keep})


def build_all():
    paths = load_nodes()
    return [build_route(paths[cfg["path"]], cfg) for cfg in ROUTES]


def _number(value, digits=3):
    return f"{value:.{digits}f}".rstrip("0").rstrip(".")


def to_lua(routes):
    lines = [f"-- Generated by tools/make_routes.py from game build {BUILD}. Do not edit.",
             "-- Times are seconds from the start of the loop. See CREDITS.md.",
             "local _, ns = ...", "", "ns.ROUTES = {"]
    for r in routes:
        flags = ", ".join(f"{k} = {str(r[k]).lower()}" for k in ("unverified", "nauticus", "forevertransport"))
        lines += [f"    [{r['id']}] = {{",
                  f"        id = {r['id']}, loop = {_number(r['loop'], 5)}, {flags},",
                  f"        clockOffset = {_number(r['clockOffset'])}, nauticusOffset = {_number(r['nauticusOffset'])},",
                  "        stops = {"]
        for s in r["stops"]:
            lines.append(f"            {{ port = \"{s['port']}\", name = \"{s['name']}\", "
                         f"arrive = {_number(s['arrive'])}, depart = {_number(s['depart'])}, "
                         f"map = {s['map']}, x = {_number(s['x'])}, y = {_number(s['y'])} }},")
        lines += ["        },", "    },"]
    return "\n".join(lines + ["}", ""])


def main(args):
    if args[:1] == ["--fetch"]:
        fetch(args[1])
    OUTPUT.write_text(to_lua(build_all()), encoding="utf-8", newline="\n")
    print(f"Wrote {len(ROUTES)} routes to {OUTPUT}")


if __name__ == "__main__":
    main(sys.argv[1:])
