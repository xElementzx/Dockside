import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import make_routes

BUILT = {r["id"]: r for r in make_routes.build_all()}


def route(rid):
    return BUILT[rid]


@pytest.mark.parametrize("rid,loop", [(1, 356.288), (2, 303.467), (3, 335.298), (4, 350.823), (6, 329.316), (8, 317.045)])
def test_calculated_loop_matches_measured(rid, loop):
    assert route(rid)["loop"] - route(rid)["correction"] == pytest.approx(loop, abs=0.003)


def test_three_stop_loop():
    assert route(5)["loop"] == pytest.approx(486.226, abs=0.03)


@pytest.mark.parametrize("rid,loop", [(6, 329.315), (7, 316.10283), (11, 246.63489), (12, 346.7597)])
def test_override_sets_loop(rid, loop):
    assert route(rid)["loop"] == pytest.approx(loop, abs=0.001)


def test_boat_sails_to_a_flagged_point_before_jumping():
    assert route(3)["stops"][1]["arrive"] == pytest.approx(156.0, abs=0.1)


@pytest.mark.parametrize("rid,arrive", [(1, 190.9), (2, 138.4), (4, 166.9), (6, 163.7), (7, 164.3), (8, 120.1), (5, 202.1)])
def test_second_stop_arrival(rid, arrive):
    assert route(rid)["stops"][1]["arrive"] == pytest.approx(arrive, abs=0.1)


def test_every_boat_waits_60_except_at_windshapers_dock():
    assert len(BUILT) == 14
    for r in BUILT.values():
        assert r["stops"][0]["arrive"] == 0
        if r["kind"] == "tram":
            continue
        for s in r["stops"]:
            wait = 30 if s["port"] == "Windshapers Dock" else 60
            assert s["depart"] - s["arrive"] == pytest.approx(wait)


@pytest.mark.parametrize("rid,arrive", [(12, 183.4), (13, 191.2)])
def test_zephras_second_stops(rid, arrive):
    assert route(rid)["stops"][1]["arrive"] == pytest.approx(arrive, abs=2)


def test_loop_corrections_are_small():
    for r in BUILT.values():
        limit = {11: 0.5, 12: 2}.get(r["id"], 0.005)
        assert abs(r["correction"]) < limit


# When the boat reaches our first stop, counted from the start of its path: 41.9 is from
# CMaNGOS's transport model; Feathermoon's path starts halfway through its 60 s wait.
@pytest.mark.parametrize("rid,offset", [(7, 41.9), (8, 317.044 - 30)])
def test_clock_offset(rid, offset):
    assert route(rid)["clockOffset"] == pytest.approx(offset, abs=0.3)


# When each loop was at 0, timed by riding in the game, thousands of loops after the server's
# counter started. With whole-millisecond loops, every boat is the same bit ahead.
@pytest.mark.parametrize("rid,start", [(4, 1798702175.612), (5, 1798697876.83), (6, 1798768021.81),
                                       (8, 1798696278.716), (13, 1798701027.622), (14, 1798760330.618)])
def test_predicts_the_rides(rid, start):
    loop = route(rid)["loop"]
    assert loop == round(loop, 3)
    ahead = (route(rid)["clockOffset"] - start % (2 ** 32 / 1000)) % loop
    assert 0.5 < ahead < 1.2


def test_loops_keep_enough_digits_for_the_server_clock():
    assert "loop = 316.10283," in make_routes.to_lua(list(BUILT.values()))


def test_stops_are_ordered_inside_loop():
    for r in BUILT.values():
        times = [t for s in r["stops"] for t in (s["arrive"], s["depart"])] + [r["loop"]]
        assert times == sorted(times)


def test_flags():
    assert [i for i, r in BUILT.items() if r["unverified"]] == [12]
    assert sorted(i for i, r in BUILT.items() if not r["nauticus"]) == [5, 9, 10, 12, 13]
    assert sorted(i for i, r in BUILT.items() if not r["forevertransport"]) == [9, 10, 12, 13]
    assert route(11)["nauticusOffset"] == 17.47


def test_checked_in_lua_is_current():
    text = (ROOT / "Dockside" / "Routes.lua").read_text(encoding="utf-8")
    assert text == make_routes.to_lua(list(BUILT.values()))


def test_kinds():
    assert [i for i, r in BUILT.items() if r["kind"] == "zeppelin"] == [1, 2, 3, 12, 13]
    assert 'kind = "zeppelin"' in make_routes.to_lua(list(BUILT.values()))
