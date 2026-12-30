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
    assert route(rid)["loop"] == pytest.approx(loop, abs=0.003)


def test_three_stop_loop():
    assert route(5)["loop"] == pytest.approx(486.226, abs=0.03)


@pytest.mark.parametrize("rid,loop", [(7, 316.254), (12, 347), (13, 353)])
def test_override_sets_loop(rid, loop):
    assert route(rid)["loop"] == pytest.approx(loop, abs=0.001)


def test_boat_sails_to_a_flagged_point_before_jumping():
    assert route(3)["stops"][1]["arrive"] == pytest.approx(156.0, abs=0.1)


@pytest.mark.parametrize("rid,arrive", [(1, 190.9), (2, 138.4), (4, 166.9), (6, 163.7), (7, 164.3), (8, 120.1), (5, 202.1)])
def test_second_stop_arrival(rid, arrive):
    assert route(rid)["stops"][1]["arrive"] == pytest.approx(arrive, abs=0.1)


def test_every_stop_waits_60_except_windshapers_dock():
    assert len(BUILT) == 12
    for r in BUILT.values():
        assert r["stops"][0]["arrive"] == 0
        for s in r["stops"]:
            wait = 30 if s["port"] == "Windshapers Dock" else 60
            assert s["depart"] - s["arrive"] == pytest.approx(wait)


@pytest.mark.parametrize("rid,arrive", [(12, 182.4), (13, 186.0)])
def test_zephras_routes_are_near_nauticus_measurements(rid, arrive):
    assert route(rid)["stops"][1]["arrive"] == pytest.approx(arrive, abs=2)


def test_overrides_are_small_corrections():
    for r in BUILT.values():
        assert abs(r["correction"]) < 6


def test_stops_are_ordered_inside_loop():
    for r in BUILT.values():
        times = [t for s in r["stops"] for t in (s["arrive"], s["depart"])] + [r["loop"]]
        assert times == sorted(times)


def test_flags():
    assert [i for i, r in BUILT.items() if r["unverified"]] == [11, 12, 13, 14]
    assert [i for i, r in BUILT.items() if not r["nauticus"]] == [5, 12, 13]
    assert [i for i, r in BUILT.items() if not r["forevertransport"]] == [12, 13]
    assert route(11)["nauticusOffset"] == 17.47


def test_checked_in_lua_is_current():
    text = (ROOT / "Dockside" / "Routes.lua").read_text(encoding="utf-8")
    assert text == make_routes.to_lua(list(BUILT.values()))
