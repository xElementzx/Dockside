import pytest

T0 = 1_000_000
DAY = 86400


def stops():
    return [{"name": "First", "arrive": 0, "depart": 60}, {"name": "Second", "arrive": 150, "depart": 210}]


@pytest.fixture
def env(addon):
    a = addon(["Schedule.lua"])
    a.ns.ROUTES = a.table({
        1: {"id": 1, "loop": 300, "clockOffset": 40, "unverified": False, "nauticus": True, "forevertransport": True, "stops": stops()},
        5: {"id": 5, "loop": 300, "clockOffset": 40, "unverified": False, "nauticus": False, "forevertransport": True, "stops": stops()},
        11: {"id": 11, "loop": 300, "clockOffset": 40, "unverified": True, "nauticus": True, "forevertransport": True, "stops": stops()},
        12: {"id": 12, "loop": 300, "clockOffset": 40, "unverified": True, "nauticus": False, "forevertransport": False, "stops": stops()}})
    a.load("Anchors.lua")
    a.saved = a.table({})
    a.store = a.ns.Anchors.New(a.saved)
    return a


def ride(env, route, start, now=None):
    env.store.SetRide(env.store, route, start, now or start)


def heard(env, route, start, observed=T0, source="Nauticus", now=T0):
    return env.store.SetHeard(env.store, route, start, observed, source, now)


def best(env, route=1, now=T0):
    b = env.store.Best(env.store, route, now)
    return b and (b.start, b.loop, b.source, b.disputed)


CLOCK = (40, 300, "server clock", False)
WRAP = 2**32 / 1000


def test_server_clock_used_when_nothing_seen(env):
    assert best(env) == CLOCK
    assert best(env, 12) == CLOCK


def test_server_clock_starts_again_when_its_counter_wraps(env):
    assert best(env, now=WRAP * 3 - 1)[0] == pytest.approx(WRAP * 2 + 40)
    assert best(env, now=WRAP * 3 + 1)[0] == pytest.approx(WRAP * 3 + 40)


def test_sightings_from_before_the_wrap_are_dropped(env):
    ride(env, 1, WRAP - 100)
    heard(env, 5, WRAP - 100, observed=WRAP - 100, source="ForeverTransport", now=WRAP - 100)
    assert best(env, 1, WRAP - 1)[2] == "your ride"
    assert best(env, 5, WRAP - 1)[2] == "ForeverTransport"
    assert best(env, 1, WRAP + 1)[2] == "server clock"
    assert best(env, 5, WRAP + 1)[2] == "server clock"


def test_unknown_route(env):
    assert best(env, 99) is None


def test_ride_sets_the_start(env):
    ride(env, 1, T0 - 150, T0)
    assert best(env) == (T0 - 150, 300, "your ride", False)


def test_heard_used_when_no_ride(env):
    assert heard(env, 1, T0 - 20) is True
    assert best(env) == (T0 - 20, 300, "Nauticus", False)


def test_ride_beats_newer_heard(env):
    ride(env, 1, T0)
    heard(env, 1, T0 + 5, observed=T0 + 5, now=T0 + 5)
    assert best(env, now=T0 + 5) == (T0, 300, "your ride", False)


def test_newer_heard_replaces_older(env):
    heard(env, 1, T0 - 50, observed=T0 - 50)
    assert heard(env, 1, T0 - 20, observed=T0 - 20, source="ForeverTransport") is True
    assert best(env) == (T0 - 20, 300, "ForeverTransport", False)


def test_older_heard_refused(env):
    heard(env, 1, T0 - 20, observed=T0 - 20)
    assert heard(env, 1, T0 - 50, observed=T0 - 50) is False
    assert heard(env, 1, T0 - 40, observed=T0 - 20) is False
    assert best(env)[0] == T0 - 20


@pytest.mark.parametrize("shift,disputed", [(10, False), (11, True), (298, False), (600, False), (150, True)])
def test_disputed_over_10s_around_the_loop(env, shift, disputed):
    ride(env, 1, T0)
    heard(env, 1, T0 - shift, observed=T0)
    assert best(env)[3] is disputed


def test_heard_expires_after_7_days(env):
    heard(env, 1, T0)
    assert best(env, now=T0 + 7 * DAY)[2] == "Nauticus"
    assert best(env, now=T0 + 7 * DAY + 1) == CLOCK


def test_unverified_heard_expires_after_1_hour(env):
    heard(env, 11, T0)
    assert best(env, 11, now=T0 + 3600)[2] == "Nauticus"
    assert best(env, 11, now=T0 + 3601) == CLOCK


def test_expired_heard_does_not_dispute(env):
    ride(env, 1, T0)
    heard(env, 1, T0 + 100, observed=T0)
    assert best(env, now=T0 + 8 * DAY)[3] is False


def test_already_expired_sighting_refused(env):
    assert heard(env, 11, T0 - 4000, observed=T0 - 4000) is False


def test_disallowed_source_refused(env):
    assert heard(env, 5, T0, source="Nauticus") is False
    assert heard(env, 5, T0, source="ForeverTransport") is True
    assert heard(env, 12, T0, source="Nauticus") is False
    assert heard(env, 12, T0, source="ForeverTransport") is False
    assert heard(env, 1, T0, source="Someone") is False
    assert heard(env, 99, T0) is False


def test_future_sighting_refused(env):
    assert heard(env, 1, T0 + 31, observed=T0 + 31) is False
    assert heard(env, 1, T0 + 30, observed=T0 + 30) is True


def test_second_ride_replaces_first(env):
    ride(env, 1, T0)
    ride(env, 1, T0 + 100)
    assert best(env, now=T0 + 100)[:3] == (T0 + 100, 300, "your ride")


@pytest.mark.parametrize("route", [1, 11])
@pytest.mark.parametrize("error", [2, 5, 25, 45])
def test_rides_never_change_the_loop(env, route, error):
    ride(env, route, T0)
    ride(env, route, T0 + 300 * 1000 + error)
    assert best(env, route)[:2] == (T0 + 300 * 1000 + error, 300)


def test_new_route_data_applies_to_saved_rides(env):
    env.saved[1] = env.table({"ride": {"start": T0, "observed": T0, "loop": 299.99}})
    env.ns.ROUTES[1].loop = 340
    assert best(env)[:2] == (T0, 340)


def test_bad_saved_data_ignored(env):
    saved = env.table({
        1: {"ride": {"start": "soon", "observed": 5}, "heard": {"start": T0, "source": "Nauticus"}},
        5: "nonsense", 99: {"ride": {"start": T0, "observed": T0}},
        11: {"ride": {"start": float("nan"), "observed": T0}}})
    store = env.ns.Anchors.New(saved)
    assert [store.Best(store, r, T0).source for r in (1, 5, 11)] == ["server clock"] * 3
    assert store.Best(store, 99, T0) is None
    store.SetRide(store, 5, T0, T0)
    store.SetRide(store, 1, T0, T0)
    store.SetRide(store, 99, T0, T0)
    assert store.Best(store, 5, T0).start == T0
    assert store.Best(store, 1, T0).start == T0
    assert saved[99] is not None


def test_saved_data_is_reloaded(env):
    ride(env, 1, T0)
    store = env.ns.Anchors.New(env.saved)
    assert store.Best(store, 1, T0).start == T0


def test_clicks_saved_by_older_versions_are_dropped(env):
    env.saved[1] = env.table({"own": {"start": T0, "observed": T0}})
    assert best(env) == CLOCK
    ride(env, 1, T0)
    assert env.saved[1].own is None
