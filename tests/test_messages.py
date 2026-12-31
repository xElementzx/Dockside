import pytest

import nauticus


@pytest.fixture
def env(addon):
    return addon(["Routes.lua", "Schedule.lua", "Messages.lua"])


def decode(env, prefix, text, now):
    found = env.ns.Messages.Decode(prefix, text, now)
    return [(r.routeId, r.start, r.observed, r.source) for r in found.values()]


def decode_nauticus(env, entries, now=5000):
    return decode(env, "NauticSync", nauticus.message(entries), now)


def test_checksum_matches_hand_calculation():
    assert nauticus.checksum("1") == 3971965458


def test_nauticus_sighting(env):
    assert decode_nauticus(env, [(6, 100_000)]) == [(6, 4900, 4900, "Nauticus")]


def test_nauticus_several_routes_and_optional_fields(env):
    found = decode_nauticus(env, [(1, 0), (2, 1500, "2"), (3, 90_000, "", "1"), (4, None)])
    assert found == [(1, 5000, 5000, "Nauticus"), (2, 4998.5, 4998.5, "Nauticus"), (3, 4910, 4910, "Nauticus")]


def test_nauticus_stormwind_cycle_starts_before_docking(env):
    [(_, start, observed, _)] = decode_nauticus(env, [(11, 100_000)])
    assert (start, observed) == (pytest.approx(4917.47), 4900)


@pytest.mark.parametrize("since", [0, 1, 116, 117, 13689, 123_456_789, 604_800_000])
def test_nauticus_numbers(env, since):
    [(_, start, _, _)] = decode_nauticus(env, [(1, since)], now=1_000_000)
    assert start == pytest.approx(1_000_000 - since / 1000)


def test_nauticus_too_old(env):
    assert decode_nauticus(env, [(1, 604_801_000)], now=1_000_000) == []


def test_nauticus_unknown_route_skipped(env):
    assert [r[0] for r in decode_nauticus(env, [(99, 1000), (6, 1000)])] == [6]


def test_nauticus_wrong_version(env):
    assert decode(env, "NauticSync", nauticus.message([(6, 1000)], version=3), 5000) == []


def test_nauticus_bad_checksum(env):
    good = nauticus.message([(6, 1000)])
    assert decode(env, "NauticSync", good.replace("6:", "4:"), 5000) == []


def test_nauticus_overlong_number(env):
    assert decode_nauticus(env, [(6, 117 ** 8)]) == []


def test_forevertransport_first_dock(env):
    assert decode(env, "FTrans2", "A|1|1|4990.500|4995.000|3", 5000) == [(1, 4990.5, 4995, "ForeverTransport")]


def test_forevertransport_second_dock(env):
    [(_, start, _, _)] = decode(env, "FTrans2", "A|1|2|5000.000|5000.000|3", 5010)
    assert start == pytest.approx(5000 - 190.9, abs=0.1)


def test_forevertransport_predicted_arrival(env):
    assert len(decode(env, "FTrans2", "A|1|2|5300|5000|3", 5010)) == 1
    assert decode(env, "FTrans2", "A|1|2|5400|5000|3", 5010) == []


@pytest.mark.parametrize("prefix,text", [
    ("NauticSync", ""), ("NauticSync", "KWN4 4 6:1 0"), ("NauticSync", "VER 156"), ("NauticSync", "KWN4 4  "),
    ("NauticSync", "KWN4 4 6:1 0 extra"), ("NauticSync", "\x01\x02\x03"),
    ("FTrans2", "A|1|2|nan|5000|3"), ("FTrans2", "A|1|2|1e999|5000|3"), ("FTrans2", "A|1|2|0x10|5000|3"),
    ("FTrans2", "A|99|1|5000|5000|3"), ("FTrans2", "A|1|9|5000|5000|3"), ("FTrans2", "A|1|1.5|5000|5000|3"),
    ("FTrans2", "A|1|0|5000|5000|3"), ("FTrans2", "A|1|1"), ("FTrans2", "A|1|1|5000|5000|3|9"),
    ("FTrans2", "A|1|1|5000|6000|3"), ("FTrans2", "A|1|1|" + "9" * 200 + "|5000|3"),
    ("FTrans2", "Q|5"), ("FTrans2", "A" * 300), ("Other", "A|1|1|5000|5000|3")])
def test_bad_messages_give_nothing(env, prefix, text):
    assert decode(env, prefix, text, 5010) == []


def test_requests(env):
    requests = {r.prefix: r.text for r in env.ns.Messages.Requests().values() if r.text}
    assert requests == {
        "NauticSync": nauticus.message([(i, None) for i in (1, 2, 3, 4, 6, 7, 8, 11, 14)]),
        "FTrans2": "Q|5"}
