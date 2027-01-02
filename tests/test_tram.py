import math

import pytest

from test_core import Game, T0
from test_ride import ROUTES, boat_at, error, ride, saved
from test_window import env, go, visible_rows  # noqa: F401 (env is a fixture)

NEAR, FAR = 9, 10
IRONFORGE = (40, 10, 369)     # on the platforms
STORMWIND = (40, 2490, 369)
TINKER_TOWN = (-4835, -1310, 0)
DWARVEN_DISTRICT = (-8350, 530, 0)


@pytest.fixture
def game(addon):
    return Game(addon)


def test_timetable():
    """From Blizzard's table: the middle car stops at 59.067-71.167 and 129.8-143.333-0.433."""
    for rid, stations in ((NEAR, ["Ironforge", "Stormwind"]), (FAR, ["Stormwind", "Ironforge"])):
        r = ROUTES[rid]
        assert (r["kind"], r["loop"], r["clockOffset"]) == ("tram", 143.333, 129.8)
        assert [s["name"] for s in r["stops"]] == stations
        times = [t for s in r["stops"] for t in (s["arrive"], s["depart"])]
        assert times == pytest.approx([0, 13.966, 72.6, 84.7], abs=0.01)


def test_predicts_a_real_ride():
    """The far track, ridden on 2027-01-02. The front and back cars run 0.4 s either side."""
    r = ROUTES[FAR]
    late = (1798849828.626 % (2 ** 32 / 1000) - r["clockOffset"]) % r["loop"]
    assert min(late, r["loop"] - late) < 1


def test_one_leaves_each_station_every_72_seconds_or_so():
    for station in ("Ironforge", "Stormwind"):
        leaves = sorted((r["clockOffset"] + s["depart"]) % r["loop"]
                        for r in (ROUTES[NEAR], ROUTES[FAR]) for s in r["stops"] if s["name"] == station)
        assert 70 < leaves[1] - leaves[0] < 73


@pytest.mark.parametrize("place,port,to", [
    (IRONFORGE, "Ironforge Station", "Stormwind"), (STORMWIND, "Stormwind Station", "Ironforge"),
    (TINKER_TOWN, "Ironforge Station", "Stormwind"), (DWARVEN_DISTRICT, "Stormwind Station", "Ironforge")])
def test_lists_both_tracks_near_one_first(game, place, port, to):
    game.go(place)
    title, rows = game.ns.GetRows()
    assert title == port
    assert [r.destination for r in rows.values()] == [f"{to} (near track)", f"{to} (far track)"]
    assert all(r.source == "server clock" for r in rows.values())


def test_entrance_only_counts_close_by(game):
    game.go((-8350, 640, 0))
    assert game.rows()[0] is None


def test_nearest_station(game):
    game.go((-20, 1000, 369))
    game.slash()
    assert game.rows()[0] == "Nearest station: Ironforge Station"


@pytest.mark.parametrize("rid,other", [(NEAR, FAR), (FAR, NEAR)])
@pytest.mark.parametrize("end", [30, 100])
@pytest.mark.parametrize("deck", [(0, 0), (4, 27), (-4, -27)])
def test_a_ride_times_the_right_track(game, rid, other, end, deck):
    path_start = ride(game, rid, end, deck=deck)
    assert error(game, rid, path_start) < 1
    assert not saved(game, other)


def test_whole_ride_keeps_the_window_open(game):
    """From waiting at Ironforge to getting off at Stormwind, on the near track."""
    r = ROUTES[NEAR]
    base = math.ceil(T0 / (2 ** 32 / 1000)) * (2 ** 32 / 1000)  # the counter's start: path time 0
    titles = []
    for t in range(-5, 70):
        x, y, where = boat_at(NEAR, t % r["loop"]) or boat_at(NEAR, 0)
        game.go((x, y, where), base + t)
        titles.append(game.rows()[0])
    assert titles[0] == "Ironforge Station" and titles[-1] == "Stormwind Station"
    assert None not in titles
    assert titles[20:50] == ["On board"] * 30


def test_never_shared_or_asked_about(game):
    game.wow.guild = True
    game.go(IRONFORGE, T0)
    ride(game, NEAR, 30)
    for t in range(20, 30):
        game.hear("Dockside", f"Q1 {NEAR},{FAR}", channel="GUILD")
        game.go(STORMWIND, T0 + t)
    assert game.sent() == []


def test_ignores_times_from_others(game):
    game.hear("Dockside", f"R1 {NEAR}:{T0}.00:{T0}.00")
    game.go(IRONFORGE)
    assert [r.source for r in game.ns.GetRows()[1].values()] == ["server clock"] * 2


def test_no_alert_every_minute(game):
    for t in range(300):
        game.go(IRONFORGE, T0 + t)
    assert game.printed() == []


def test_runs_at_a_steady_speed(game):
    """A third of the way through its 58.6 s trip, it's a third of the way there."""
    r = game.ns.ROUTES[NEAR]
    progress = game.ns.Schedule.Progress(r, 0, 13.966 + 58.634 / 3)
    assert progress.fraction == pytest.approx(1 / 3, abs=0.001)


def test_line_shows_the_tram(env):  # noqa: F811
    go(env, *IRONFORGE)
    rows = visible_rows(env)
    assert len(rows) == 2
    for row in rows:
        assert row.line.boat.texture.endswith("Tram")
        assert sorted(n.text for n in row.line.names.values()) == ["Ironforge", "Stormwind"]
        assert not any(f.shown for f in row.line.wake.values())


def test_uneven_speed_readings_are_not_teleports(game):
    """The game's positions lag: a 30 yd/s boat has read as 38.5 for a second."""
    for i, late in enumerate((0, 0.25, 0, 0.25, 0, 0, 0, 0)):
        x, y, where = boat_at(NEAR, 20 + i - late)
        game.go((x, y, where), T0 + i)
    assert saved(game, NEAR)
