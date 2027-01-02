"""Turn Blizzard's TaxiPathNode and TransportAnimation tables into Dockside/Routes.lua and Tracks.lua.

    python tools/make_routes.py                 rebuild from tools/data
    python tools/make_routes.py --fetch BUILD   download that build's data first
"""
import bisect
import csv
import io
import math
import sys
import urllib.request
from pathlib import Path

from route_config import ROUTES, TRAM_MAP, TRAMS

ROOT = Path(__file__).resolve().parent.parent
NODES = Path(__file__).resolve().parent / "data" / "nodes.csv"
TRAM = NODES.with_name("tram.csv")
OUTPUT = ROOT / "Dockside" / "Routes.lua"
TRACKS_OUTPUT = ROOT / "Dockside" / "Tracks.lua"

BUILD = "1.60.1.71619"
SPEED = 30.0
ACCEL = 1.0
CURVE_STEPS = 200


def fetch(build):
    _download("TaxiPathNode", build, "PathID", {str(r["path"]) for r in ROUTES}, NODES)
    _download("TransportAnimation", build, "TransportID", {str(t["car"]) for t in TRAMS}, TRAM)


def _download(table, build, key, wanted, output):
    url = f"https://wago.tools/db2/{table}/csv?build={build}"
    request = urllib.request.Request(url, headers={"User-Agent": "route-table-script"})
    with urllib.request.urlopen(request, timeout=60) as response:
        reader = csv.DictReader(io.StringIO(response.read().decode("utf-8")))
        rows = [row for row in reader if row[key] in wanted]
    with output.open("w", newline="", encoding="utf-8") as f:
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


def _curve(a, b, c, d):
    """Points along the uniform Catmull-Rom curve from b to c."""
    def point(t):
        return tuple(0.5 * (2 * q + (r - p) * t + (2 * p - 5 * q + 4 * r - s) * t * t
                            + (3 * q - p - 3 * r + s) * t ** 3)
                     for p, q, r, s in zip(a, b, c, d))
    return [point(i / CURVE_STEPS) for i in range(CURVE_STEPS + 1)]


def _pieces(nodes):
    """The path between jumps, as lists of (node, curve from it to the next node).
    The last node of a piece has no curve."""
    for piece in _split_at_jumps(nodes):
        if len(piece) < 2:
            continue  # a lone point between two jumps
        pos = [n["pos"] for n in piece]
        # End points only shape the curve, unless the boat stops there or jumps from there.
        first = 0 if piece[0]["wait"] else 1
        ends_here = piece[-1]["wait"] or piece[-1]["flags"] & 1
        last = len(piece) - (1 if ends_here else 2)
        lead_in = tuple(2 * p - q for p, q in zip(pos[0], pos[1]))
        yield [(piece[i], _curve(pos[i - 1] if i else lead_in, pos[i], pos[i + 1],
                                 pos[min(i + 2, len(pos) - 1)]) if i < last else [])
               for i in range(first, last + 1)]


def _length(points):
    return sum(math.dist(p, q) for p, q in zip(points, points[1:]))


def _legs(nodes):
    """The loop as [[stop node, distance to the next stop], ...], and the
    distance from the start of the path to the first of those stops."""
    legs, before_first_stop = [], 0.0
    for piece in _pieces(nodes):
        for node, curve in piece:
            if node["wait"]:
                legs.append([node, 0.0])
            if legs:
                legs[-1][1] += _length(curve)
            else:
                before_first_stop += _length(curve)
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
    keep = ("id", "kind", "unverified", "nauticus", "forevertransport", "nauticusOffset")
    return dict(loop=cfg["loop"], stops=stops, correction=change, clockOffset=clock_offset, **{k: cfg[k] for k in keep})


def _distance_sailed(length, elapsed):
    """How far into a leg the boat is, speeding up and slowing down evenly."""
    total = _sail_time(length)
    elapsed = min(max(elapsed, 0), total)
    ramp = min(SPEED / ACCEL, total / 2)
    if elapsed < ramp:
        return ACCEL * elapsed ** 2 / 2
    if elapsed > total - ramp:
        return length - ACCEL * (total - elapsed) ** 2 / 2
    return ACCEL * ramp ** 2 / 2 + SPEED * (elapsed - ramp)


def build_track(nodes, cfg):
    """Where the boat is each second, counted from the start of its path. One entry
    per piece between jumps: its map, the time of its first point, and the points."""
    legs, lead_in = _legs(nodes)
    fixed = {index: wait for indexes, _, _, wait in cfg["stops"] for index in indexes if wait}
    last_leg = legs[-1][1]
    # (time the leg starts, distance along the path there, leg length)
    sailing = [(_braking_time(lead_in) - _sail_time(last_leg), lead_in - last_leg, last_leg)]
    arrive, distance = _braking_time(lead_in), lead_in
    for node, length in legs:
        depart = arrive + fixed.get(node["index"], node["wait"])
        sailing.append((depart, distance, length))
        arrive, distance = depart + _sail_time(length), distance + length

    loop = arrive - _braking_time(lead_in)

    def distance_at(time):
        start, base, length = [s for s in sailing if s[0] <= time][-1]
        return base + _distance_sailed(length, time - start)

    def time_at(wanted):
        low, high = 0.0, loop
        for _ in range(50):
            middle = (low + high) / 2
            low, high = (middle, high) if distance_at(middle) < wanted else (low, middle)
        return high

    track, piece_start = [], 0.0
    for piece in _pieces(nodes):
        points = [piece[0][0]["pos"]]
        for _, curve in piece:
            points += curve[1:]
        along = [piece_start]
        for p, q in zip(points, points[1:]):
            along.append(along[-1] + math.dist(p, q))
        first = time_at(piece_start) if piece_start else 0.0
        end = time_at(along[-1])
        samples, time = [], first
        while time <= end:
            here = min(max(distance_at(time), along[0]), along[-1])
            i = min(bisect.bisect_right(along, here), len(along) - 1)
            gap = along[i] - along[i - 1]
            f = (here - along[i - 1]) / gap if gap else 0
            samples.append(tuple(points[i - 1][k] + (points[i][k] - points[i - 1][k]) * f for k in (0, 1)))
            time += 1
        track.append({"map": piece[0][0]["map"], "from": first, "points": samples})
        piece_start = along[-1]
    return track


def load_tram(car):
    """The car's (seconds, yards from where it starts), in order."""
    with TRAM.open(newline="", encoding="utf-8") as f:
        return sorted((int(row["TimeIndex"]) / 1000, abs(float(row["Pos_1"])))
                      for row in csv.DictReader(f) if int(row["TransportID"]) == car)


def build_tram(cfg):
    keys = load_tram(cfg["car"])
    loop, far = keys[-1][0], max(d for _, d in keys)
    at_far = [t for t, d in keys if d == far]
    back = next(t for t, d in keys if t > at_far[0] and d == 0)
    leaves = max(t for t, d in keys if t < at_far[0] and d == 0)
    # Counted from the moment it's back at its first stop, where it waits past the end of the loop.
    times = [(0.0, loop - back + leaves), (loop - back + at_far[0], loop - back + at_far[-1])]
    x, y = cfg["origin"]
    stops = [dict(station, arrive=arrive, depart=depart, map=TRAM_MAP, x=x, y=y + cfg["direction"] * d)
             for station, (arrive, depart), d in zip(cfg["stops"], times, (0, far))]
    return dict(id=cfg["id"], kind="tram", track=cfg["track"], loop=loop, stops=stops, clockOffset=back,
                unverified=False, nauticus=False, forevertransport=False, nauticusOffset=0, correction=0)


def build_tram_track(cfg):
    keys = load_tram(cfg["car"])
    x, y = cfg["origin"]
    points = []
    for second in range(int(keys[-1][0]) + 1):
        (t1, d1), (t2, d2) = next((a, b) for a, b in zip(keys, keys[1:]) if a[0] <= second < b[0])
        points.append((x, y + cfg["direction"] * (d1 + (d2 - d1) * (second - t1) / (t2 - t1))))
    return [{"map": TRAM_MAP, "from": 0.0, "points": points}]


def build_tracks():
    paths = load_nodes()
    return {**{cfg["id"]: build_track(paths[cfg["path"]], cfg) for cfg in ROUTES},
            **{cfg["id"]: build_tram_track(cfg) for cfg in TRAMS}}


def tracks_to_lua(tracks):
    lines = [f"-- Generated by tools/make_routes.py from game build {BUILD}. Do not edit.",
             "-- Where each boat is, second by second, from the start of its path.",
             "local _, ns = ...", "", "ns.TRACKS = {"]
    for rid, track in tracks.items():
        lines.append(f"    [{rid}] = {{")
        for piece in track:
            lines.append(f"        {{ map = {piece['map']}, from = {_number(piece['from'])},")
            for k, name in enumerate("xy"):
                values = ",".join(str(round(p[k])) for p in piece["points"])
                lines.append(f"            {name} = {{{values}}},")
            lines.append("        },")
        lines.append("    },")
    return "\n".join(lines + ["}", ""])


def build_all():
    paths = load_nodes()
    return [build_route(paths[cfg["path"]], cfg) for cfg in ROUTES] + [build_tram(cfg) for cfg in TRAMS]


def _number(value, digits=3):
    return f"{value:.{digits}f}".rstrip("0").rstrip(".")


def to_lua(routes):
    lines = [f"-- Generated by tools/make_routes.py from game build {BUILD}. Do not edit.",
             "-- Times are seconds from the start of the loop. See CREDITS.md.",
             "local _, ns = ...", "", "ns.ROUTES = {"]
    for r in routes:
        flags = ", ".join(f"{k} = {str(r[k]).lower()}" for k in ("unverified", "nauticus", "forevertransport"))
        lines += [f"    [{r['id']}] = {{",
                  f"        id = {r['id']}, kind = \"{r['kind']}\", loop = {_number(r['loop'], 5)}, {flags},",
                  f"        clockOffset = {_number(r['clockOffset'])}, nauticusOffset = {_number(r['nauticusOffset'])},",
                  "        stops = {"]
        if "track" in r:
            lines.insert(-1, f"        track = \"{r['track']}\",")
        for s in r["stops"]:
            entrance = s.get("entrance")
            lines.append(f"            {{ port = \"{s['port']}\", name = \"{s['name']}\", "
                         f"arrive = {_number(s['arrive'])}, depart = {_number(s['depart'])}, "
                         f"map = {s['map']}, x = {_number(s['x'])}, y = {_number(s['y'])}"
                         + (", entrance = {{ map = {}, x = {}, y = {} }}".format(*entrance) if entrance else "") + " },")
        lines += ["        },", "    },"]
    return "\n".join(lines + ["}", ""])


def main(args):
    if args[:1] == ["--fetch"]:
        fetch(args[1])
    OUTPUT.write_text(to_lua(build_all()), encoding="utf-8", newline="\n")
    TRACKS_OUTPUT.write_text(tracks_to_lua(build_tracks()), encoding="utf-8", newline="\n")
    print(f"Wrote {len(ROUTES) + len(TRAMS)} routes to {OUTPUT} and {TRACKS_OUTPUT}")


if __name__ == "__main__":
    main(sys.argv[1:])
