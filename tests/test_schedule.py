import pytest


@pytest.fixture
def env(addon):
    a = addon(["Schedule.lua"])
    a.route = a.table({"loop": 300, "stops": [
        {"name": "First", "arrive": 0, "depart": 60},
        {"name": "Second", "arrive": 150, "depart": 210}]})
    return a


@pytest.mark.parametrize("now,stop,docked,secs", [
    (1000, 1, True, 60), (1059, 1, True, 1), (1060, 1, False, 240), (1299, 1, False, 1), (1300, 1, True, 60),
    (1000, 2, False, 150), (1150, 2, True, 60), (1210, 2, False, 240),
    (1000 + 300 * 5000, 1, True, 60), (999, 1, False, 1)])
def test_status(env, now, stop, docked, secs):
    status = env.ns.Schedule.Status(env.route, stop, 1000, now)
    assert (status.docked, status.seconds) == (docked, secs)


def test_status_uses_a_refined_loop(env):
    assert env.ns.Schedule.Status(env.route, 1, 1000, 1301, 301).docked is True
    assert env.ns.Schedule.Status(env.route, 1, 1000, 1300, 301).docked is False


def test_start_from_second_stop(env):
    assert env.ns.Schedule.StartFrom(env.route, 2, 1150) == 1000


def test_next_stop_wraps(env):
    assert env.ns.Schedule.NextStop(env.route, 1).name == "Second"
    assert env.ns.Schedule.NextStop(env.route, 2).name == "First"


def test_format(env):
    assert [env.ns.Schedule.Format(s) for s in (134.9, 59, 0, -3)] == ["2:14", "0:59", "0:00", "0:00"]
