import csv
import math
from pathlib import Path

import pytest

from make_routes import build_all
import make_routes
from test_core import FAR_AWAY, FILES, Game

ROUTES = {r["id"]: r for r in build_all()}
TRACKS = make_routes.build_tracks()
T0 = 1_000_000


def boat_at(rid, path_time):
    """Position from the generated track: (x, y, map), or None between pieces."""
    for piece in TRACKS[rid]:
        i = path_time - piece["from"]
        if 0 <= i <= len(piece["points"]) - 1:
            a, b = piece["points"][math.floor(i)], piece["points"][min(math.floor(i) + 1, len(piece["points"]) - 1)]
            f = i % 1
            return a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, piece["map"]


def cruising(rid):
    """Path times where the boat has been above 20 yd/s for the last 8 seconds."""
    out = []
    for piece in TRACKS[rid]:
        fast = 0
        for i in range(1, len(piece["points"])):
            fast = fast + 1 if math.dist(piece["points"][i - 1], piece["points"][i]) > 22 else 0
            if fast >= 8:
                out.append(piece["from"] + i)
    return out


@pytest.mark.parametrize("rid", ROUTES)
def test_track_agrees_with_the_timetable(rid):
    route = ROUTES[rid]
    for stop in route["stops"]:
        t = (route["clockOffset"] + stop["arrive"]) % route["loop"]
        x, y, where = boat_at(rid, t - 1)  # nearly stopped
        assert where == stop["map"]
        assert math.dist((x, y), (stop["x"], stop["y"])) < 2


@pytest.mark.parametrize("rid", ROUTES)
def test_track_never_exceeds_top_speed(rid):
    for piece in TRACKS[rid]:
        assert all(math.dist(a, b) < 30.5 for a, b in zip(piece["points"], piece["points"][1:]))


@pytest.fixture
def game(addon):
    return Game(addon)


def ride(game, rid, end, seconds=8, deck=(0, 0), start=T0):
    """Ride so that path time `end` falls on server time `start + seconds`."""
    for i in range(seconds + 1):
        x, y, where = boat_at(rid, end - seconds + i)
        game.go((x + deck[0], y + deck[1], where), start + i)
    return start + seconds - end


def saved(game, rid):
    realms = game.a.lua.globals().DocksideDB.realms
    entry = realms and realms.Realm and realms.Realm[rid]
    return entry and entry.ride


def error(game, rid, path_start):
    route = ROUTES[rid]
    d = (saved(game, rid).start - path_start - route["clockOffset"]) % route["loop"]
    return min(d, route["loop"] - d)


@pytest.mark.parametrize("rid", ROUTES)
@pytest.mark.parametrize("deck", [(0, 0), (15, 10), (-20, 0)])
def test_ride_times_the_right_boat(game, rid, deck):
    times = cruising(rid)
    end = times[len(times) // 2]
    path_start = ride(game, rid, end, deck=deck)
    assert error(game, rid, path_start) < 1.5
    assert [r for r in ROUTES if saved(game, r)] == [rid]


@pytest.mark.parametrize("rid", ROUTES)
def test_no_wrong_boat_anywhere_on_the_route(addon, rid):
    game, timed = Game(addon), 0
    for n, end in enumerate(cruising(rid)[::10]):
        start = T0 + n * 1000
        path_start = ride(game, rid, end, start=start)
        assert [r for r in ROUTES if saved(game, r)] in ([], [rid])
        if saved(game, rid) and saved(game, rid).observed >= start:
            timed += 1
            assert error(game, rid, path_start) < 1.5
    assert timed > n / 2


def test_says_once_per_ride(game):
    end = cruising(6)[20]
    ride(game, 6, end, seconds=20)
    assert game.printed() == ["Dockside: timed the Menethil Harbor - Theramore boat from your ride"]
    game.go(FAR_AWAY, T0 + 100)
    game.go(FAR_AWAY, T0 + 101)
    ride(game, 6, end, start=T0 + 1000)
    assert len(game.printed()) == 2


def test_nothing_on_a_flight_path(game):
    game.wow.taxi = True
    ride(game, 6, cruising(6)[20])
    assert saved(game, 6) is None


def test_nothing_on_a_mount(game):
    x, y, where = boat_at(6, cruising(6)[20])
    for i in range(12):
        game.go((x + 14 * i, y, where), T0 + i)
    assert saved(game, 6) is None


def test_nothing_when_moving_fast_off_every_route(game):
    for i in range(12):
        game.go((3000 + 30 * i, 3000, 0), T0 + i)
    assert not any(saved(game, r) for r in ROUTES)


def test_wrong_direction_is_not_a_ride(game):
    end = cruising(6)[20]
    for i in range(12):
        game.go(boat_at(6, end - i), T0 + i)
    assert saved(game, 6) is None


def test_loading_screen_starts_the_window_again(game):
    end = cruising(6)[20]
    for i in range(12):
        game.go(boat_at(6, end - 12 + i) if i % 4 else None, T0 + i)
    assert saved(game, 6) is None


def test_checked_in_tracks_are_current():
    text = (make_routes.ROOT / "Dockside" / "Tracks.lua").read_text(encoding="utf-8")
    assert text == make_routes.tracks_to_lua(TRACKS)


def test_secret_taxi_state_is_not_an_error(game):
    game.wow.taxi = "secret"
    game.wow.secret["secret"] = True
    ride(game, 6, cruising(6)[20])
    assert saved(game, 6)


def sail(game, rid, start, end, server=T0):
    """Sail from path time `start` to `end`, yielding the path time after each second."""
    loop = TRACKS_LOOP[rid]
    for i in range(end - start + 1):
        game.go(boat_at(rid, (start + i) % loop), server + i)
        yield start + i


TRACKS_LOOP = {rid: r["loop"] for rid, r in ROUTES.items()}


def test_window_stays_open_for_the_whole_crossing(game):
    """Menethil (docks 54-114 s into the path) to Theramore (docks 218 s in)."""
    titles = []
    for t in sail(game, 6, 105, 222):
        title, rows = game.ns.GetRows()
        if title not in titles[-1:]:
            titles.append(title)
        if title == "On board":
            first, second = rows.values()
            assert (first.destination, second.destination) == ("Theramore", "Menethil Harbor")
            assert first.status.seconds == pytest.approx(217.99 - t, abs=2)
            assert first.source == "your ride"
    assert titles == ["Menethil Harbor", "On board", "Theramore"]


@pytest.mark.parametrize("rid", ROUTES)
def test_window_never_closes_on_any_boat(addon, rid):
    game, route = Game(addon), ROUTES[rid]
    for stop in route["stops"]:
        leave = math.floor(route["clockOffset"] + stop["depart"]) - 3
        for t in sail(game, rid, leave, leave + 100, T0 + leave * 10):
            assert game.ns.GetRows()[0], f"closed {t - leave} s after leaving {stop['port']}"


def test_walking_or_riding_a_mount_away_closes_it(game):
    x, y, where = boat_at(6, 60)
    game.go((x, y, where))
    assert game.ns.GetRows()[0] == "Menethil Harbor"
    for i in range(1, 15):
        game.go((x - 14 * i, y, where), T0 + i)
    assert game.ns.GetRows()[0] is None


def test_flight_path_from_a_dock_closes_it(game):
    x, y, where = boat_at(6, 60)
    game.wow.taxi = True
    for i in range(12):
        game.go((x - 30 * i, y, where), T0 + i)
    assert game.ns.GetRows()[0] is None


def test_leaving_the_boat_at_sea_closes_it(game):
    for _ in sail(game, 6, 105, 160):
        pass
    assert game.ns.GetRows()[0] == "On board"
    for i in range(8):
        game.go((*FAR_AWAY[:2], 530), T0 + 100 + i)
    assert game.ns.GetRows()[0] is None


def test_losing_the_position_closes_it_after_a_minute(game):
    for _ in sail(game, 6, 105, 160):
        pass
    game.go(None, T0 + 80)
    assert game.ns.GetRows()[0] == "On board"
    game.go(None, T0 + 130)
    assert game.ns.GetRows()[0] is None


def test_hiding_it_lasts_until_the_next_dock(game):
    sailing = sail(game, 6, 105, 222)
    next(sailing)
    game.slash()
    seen = {game.ns.GetRows()[0] for _ in sailing}
    assert seen == {None, "Theramore"}


def test_slash_on_board_hides_and_shows(game):
    for _ in sail(game, 6, 105, 160):
        pass
    game.slash()
    assert game.ns.GetRows()[0] is None
    game.slash()
    assert game.ns.GetRows()[0] == "On board"


def test_debug_records_positions(game):
    game.go(FAR_AWAY)
    assert game.a.lua.globals().DocksideDB.trace is None
    game.slash("debug")
    game.go((10, 20, 1), T0 + 1)
    game.go(None, T0 + 2)
    trace = [dict(p.items()) for p in game.a.lua.globals().DocksideDB.trace.values()]
    assert trace == [{"time": T0 + 1, "x": 10, "y": 20, "map": 1}, {"time": T0 + 2}]
    for i in range(1300):
        game.go(FAR_AWAY, T0 + 3 + i)
    assert len(game.a.lua.globals().DocksideDB.trace) == 1200


def recorded(rid):
    """Positions from real crossings on 2026-12-31, saved by /dock debug."""
    with open(Path(__file__).parent / "data" / f"ride_{rid}.csv", newline="") as f:
        return [(float(r["time"]), (float(r["x"]), float(r["y"]), int(r["map"])) if r["x"] else None)
                for r in csv.DictReader(f)]


@pytest.mark.parametrize("rid,most_error", [(5, 2.5), (11, 1.5), (14, 1.5)])
def test_recorded_crossings(game, rid, most_error):
    titles = []
    for time, place in recorded(rid):
        game.go(place, time)
        title = game.ns.GetRows()[0]
        if title not in titles[-1:]:
            titles.append(title)
    assert saved(game, rid), "the ride was not recognised"
    assert [r for r in ROUTES if saved(game, r)] == [rid]
    counter_start = time // (2**32 / 1000) * (2**32 / 1000)
    assert error(game, rid, counter_start) < most_error
    assert "On board" in titles and None not in titles


def test_slow_part_of_a_ride_does_not_replace_the_fast_part(game):
    end = cruising(6)[30]
    ride(game, 6, end, seconds=20, deck=(25, 0))
    fast = saved(game, 6).start
    for i in range(1, 100):
        place = boat_at(6, end + i)
        if place:
            game.go((place[0] + 25, place[1], place[2]), T0 + 20 + i)
    assert abs(saved(game, 6).start - fast) < 1.5


SOUTHSHORE, AUBERDINE = (-1100, -555, 0), (6406, 823, 1)


def left_at(game, place, rid, name, times, start=T0):
    """The loop times when the row for this boat says it has left, seen from `place`."""
    out = []
    for t in times:
        game.go(place, start + t)
        if next(r for d, r in game.rows()[1].items() if d.startswith(name)).left:
            out.append(t)
    return out


@pytest.mark.parametrize("place,rid,name,first,last", [
    ((-3800, -580, 0), 6, "Theramore", 60, 110),     # crosses to Kalimdor at 110.9
    (SOUTHSHORE, 5, "Auberdine", 263, 299),          # crosses at 299.1
    ((-3800, -580, 0), 5, "Southshore", 60, 202),    # same continent: until it reaches Southshore
    (AUBERDINE, 5, "Menethil", 407, 442)])           # crosses at 442.7
def test_boat_has_left_until_it_crosses_over(game, place, rid, name, first, last):
    game.go(place, T0)
    game.ns.SetRide(rid, T0)
    seen = left_at(game, place, rid, name, range(0, int(ROUTES[rid]["loop"])))
    assert seen == list(range(first, last + 1))


@pytest.mark.parametrize("rid", ROUTES)
@pytest.mark.parametrize("error", [0, 1.5, -1.5])
def test_on_board_soon_after_leaving(addon, rid, error):
    """Even when the clock is a little out, and before the ride itself is recognised."""
    route = ROUTES[rid]
    for stop in route["stops"]:
        game = Game(addon)
        titles = {}
        for t in range(-3, 20):
            loop_time = stop["depart"] + t
            where = boat_at(rid, (loop_time + route["clockOffset"]) % route["loop"])
            if not where:
                continue
            if t == -3:
                game.go(where, T0 + loop_time)
                game.ns.SetRide(rid, T0 + error)
            game.go((where[0] + 6, where[1] - 5, where[2]), T0 + loop_time)
            titles[t] = game.ns.GetRows()[0]
        assert titles[-3] != "On board"
        assert all(title == "On board" for t, title in titles.items() if t >= 13), titles


@pytest.mark.parametrize("move", [(0, 0), (7, 0), (0, 7), (-7, 0), (0, -7)])
def test_not_on_board_when_left_on_the_dock(game, move):
    stop = ROUTES[5]["stops"][1]
    x, y = stop["x"] + 15, stop["y"] + 10
    game.go((x, y, 0), T0 + 255)
    game.ns.SetRide(5, T0)
    for t in range(256, 285):
        step = max(0, min(8, t - 262))
        game.go((x + move[0] * step, y + move[1] * step, 0), T0 + t)
        assert game.ns.GetRows()[0] == "Southshore", t


def test_recorded_circuit(game):
    """All the way round from Southshore, where the boat pulled in after 30 seconds' wait."""
    seen = []
    for time, place in recorded(5):
        game.go(place, time)
        title, rows = game.rows()
        row = next(iter(r for r in rows.values() if r.routeId == 5))
        state = title, "docked" if row.status.docked else "left" if row.left else "sailing"
        if state not in seen[-1:]:
            seen.append(state)
    leg = lambda port: [(port, "sailing"), (port, "docked"), (port, "left"), ("On board", "sailing")]
    assert seen == leg("Southshore") + leg("Auberdine") + leg("Menethil Harbor") + leg("Southshore")[:2]
