import pytest

T0 = 1_000_000
DAY = 86400


def stops():
    return [{"name": "First", "arrive": 0, "depart": 60}, {"name": "Second", "arrive": 150, "depart": 210}]


@pytest.fixture
def env(addon):
    a = addon(["Schedule.lua"])
    a.ns.ROUTES = a.table({
        1: {"id": 1, "loop": 300, "unverified": False, "nauticus": True, "forevertransport": True, "stops": stops()},
        5: {"id": 5, "loop": 300, "unverified": False, "nauticus": False, "forevertransport": True, "stops": stops()},
        11: {"id": 11, "loop": 300, "unverified": True, "nauticus": True, "forevertransport": True, "stops": stops()},
        12: {"id": 12, "loop": 300, "unverified": True, "nauticus": False, "forevertransport": False, "stops": stops()}})
    a.load("Anchors.lua")
    a.saved = a.table({})
    a.store = a.ns.Anchors.New(a.saved)
    return a


def own(env, route, stop, now):
    env.store.SetOwn(env.store, route, stop, now)


def heard(env, route, start, observed=T0, source="Nauticus", now=T0):
    return env.store.SetHeard(env.store, route, start, observed, source, now)


def best(env, route=1, now=T0):
    b = env.store.Best(env.store, route, now)
    return b and (b.start, b.loop, b.source, b.disputed)


def test_nothing_known(env):
    assert best(env) is None


def test_own_click_at_second_stop(env):
    own(env, 1, 2, T0)
    assert best(env) == (T0 - 150, 300, "yours", False)


def test_heard_used_when_no_own(env):
    assert heard(env, 1, T0 - 20) is True
    assert best(env) == (T0 - 20, 300, "Nauticus", False)


def test_own_beats_newer_heard(env):
    own(env, 1, 1, T0)
    heard(env, 1, T0 + 5, observed=T0 + 5, now=T0 + 5)
    assert best(env, now=T0 + 5) == (T0, 300, "yours", False)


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
    own(env, 1, 1, T0)
    heard(env, 1, T0 - shift, observed=T0)
    assert best(env)[3] is disputed


def test_heard_expires_after_7_days(env):
    heard(env, 1, T0)
    assert best(env, now=T0 + 7 * DAY) is not None
    assert best(env, now=T0 + 7 * DAY + 1) is None


def test_unverified_heard_expires_after_1_hour(env):
    heard(env, 11, T0)
    assert best(env, 11, now=T0 + 3600) is not None
    assert best(env, 11, now=T0 + 3601) is None


def test_expired_heard_does_not_dispute(env):
    own(env, 1, 1, T0)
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


def test_second_click_replaces_first(env):
    own(env, 1, 1, T0)
    own(env, 1, 1, T0 + 100)
    assert best(env, now=T0 + 100)[:3] == (T0 + 100, 300, "yours")


def test_loop_refined_after_many_loops(env):
    own(env, 1, 1, T0)
    own(env, 1, 1, T0 + 300 * 1000 + 5)
    assert best(env)[1] == pytest.approx(300.005)


def test_small_error_is_click_error(env):
    own(env, 1, 1, T0)
    own(env, 1, 1, T0 + 300 * 1000 + 2)
    assert best(env)[1] == 300


def test_too_few_loops_to_refine(env):
    own(env, 11, 1, T0)
    own(env, 11, 1, T0 + 300 * 49 + 10)
    assert best(env, 11)[1] == 300


def test_unverified_loop_allows_bigger_change(env):
    own(env, 11, 1, T0)
    own(env, 11, 1, T0 + 300 * 50 + 25)
    assert best(env, 11)[1] == pytest.approx(300.5)


def test_restart_shift_keeps_loop(env):
    own(env, 1, 1, T0)
    own(env, 1, 1, T0 + 300 * 1000 + 40)
    assert best(env)[:2] == (T0 + 300 * 1000 + 40, 300)


def test_refined_loop_survives_later_clicks(env):
    own(env, 1, 1, T0)
    own(env, 1, 1, T0 + 300 * 1000 + 5)
    own(env, 1, 1, T0 + 300 * 1000 + 5 + 300)
    assert best(env)[1] == pytest.approx(300.005)


def test_bad_saved_data_ignored(env):
    saved = env.table({
        1: {"own": {"start": "soon", "observed": 5}, "heard": {"start": T0, "source": "Nauticus"}},
        5: "nonsense", 99: {"own": {"start": T0, "observed": T0}},
        11: {"own": {"start": float("nan"), "observed": T0}}})
    store = env.ns.Anchors.New(saved)
    assert [store.Best(store, r, T0) for r in (1, 5, 99, 11)] == [None] * 4
    store.SetOwn(store, 5, 1, T0)
    store.SetOwn(store, 1, 1, T0)
    store.SetOwn(store, 99, 1, T0)
    assert store.Best(store, 5, T0).start == T0
    assert store.Best(store, 1, T0).start == T0
    assert saved[99] is not None


def test_saved_data_is_reloaded(env):
    own(env, 1, 1, T0)
    store = env.ns.Anchors.New(env.saved)
    assert store.Best(store, 1, T0).start == T0
