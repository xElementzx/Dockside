import math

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
