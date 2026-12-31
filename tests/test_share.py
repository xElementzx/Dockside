import pytest

from test_core import FAR_AWAY, Game, MENETHIL, T0, THERAMORE
from test_ride import cruising, ride


class Player(Game):
    def __init__(self, addon, name, **groups):
        super().__init__(addon)
        self.name, self.passed = name, 0
        for key, value in groups.items():
            self.wow[key] = value

    def shared(self):
        return [m.text for m in self.wow.sent.values() if m.prefix == "Dockside" and m.text.startswith("R")]


def deliver(sender, receiver, channels=("GUILD", "YELL")):
    """Pass on what `sender` has sent since the last time."""
    sent = list(sender.wow.sent.values())
    for m in sent[sender.passed:]:
        if m.channel in channels:
            receiver.hear(m.prefix, m.text, sender=sender.name + "-Realm", channel=m.channel)
    sender.passed = len(sent)


def tick(player, place, times):
    for t in times:
        player.go(place, t)


@pytest.fixture
def rider(addon):
    player = Player(addon, "Rider")
    player.go(MENETHIL, T0)
    player.ns.SetRide(6, T0)
    return player


def test_answers_someone_who_asks(addon, rider):
    asker = Player(addon, "Asker")
    asker.go(MENETHIL, T0 + 100)
    deliver(asker, rider)
    tick(rider, FAR_AWAY, range(T0 + 100, T0 + 106))
    assert len(rider.shared()) == 1
    deliver(rider, asker)
    row = asker.rows()[1]["Theramore"]
    assert (row.source, row.channel, row.estimated) == ("Dockside", "YELL", None)
    assert row.start == pytest.approx(T0, abs=0.01)


def test_answers_over_the_channel_asked_on(addon, rider):
    rider.hear("Dockside", "Q1 6", channel="GUILD")
    rider.wow.guild = True
    tick(rider, FAR_AWAY, range(T0, T0 + 6))
    assert [m.channel for m in rider.wow.sent.values() if m.text.startswith("R")] == ["GUILD"]


def test_never_passes_on_what_it_heard(addon, rider):
    middle, asker = Player(addon, "Middle"), Player(addon, "Asker")
    rider.hear("Dockside", "Q1 6")
    tick(rider, FAR_AWAY, range(T0, T0 + 6))
    deliver(rider, middle)
    middle.go(MENETHIL, T0 + 10)
    assert middle.rows()[1]["Theramore"].source == "Dockside"
    asker.go(MENETHIL, T0 + 10)
    deliver(asker, middle)
    tick(middle, FAR_AWAY, range(T0 + 10, T0 + 20))
    assert middle.shared() == []


def test_answers_each_route_at_most_once_a_minute(rider):
    for t in range(T0, T0 + 55):
        rider.hear("Dockside", "Q1 6")
        rider.go(FAR_AWAY, t)
    assert len(rider.shared()) == 1
    for t in range(T0 + 55, T0 + 100):
        rider.hear("Dockside", "Q1 6")
        rider.go(FAR_AWAY, t)
    assert len(rider.shared()) == 2


def test_stays_quiet_if_someone_answers_first(rider):
    rider.hear("Dockside", "Q1 6")
    rider.hear("Dockside", f"R1 6:{T0}.00:{T0}.00", sender="Other-Realm")
    tick(rider, FAR_AWAY, range(T0, T0 + 10))
    assert rider.shared() == []


def test_shares_a_ride_when_it_ends(addon):
    game = Player(addon, "Rider", guild=True)
    ride(game, 6, cruising(6)[20])
    assert game.shared() == []
    game.go(THERAMORE, T0 + 60)
    assert [m.channel for m in game.wow.sent.values() if m.text.startswith("R")] == ["GUILD", "YELL"]
    tick(game, THERAMORE, range(T0 + 61, T0 + 70))
    assert len(game.shared()) == 2


def test_sharing_can_be_turned_off(addon):
    game = Player(addon, "Rider")
    game.ns.ToggleShare()
    assert game.ns.settings.share is False
    ride(game, 6, cruising(6)[20])
    game.hear("Dockside", "Q1 6")
    tick(game, THERAMORE, range(T0 + 60, T0 + 70))
    assert game.shared() == []


def test_quiet_in_an_instance(rider):
    rider.hear("Dockside", "Q1 6")
    rider.wow.instance = True
    tick(rider, FAR_AWAY, range(T0, T0 + 10))
    assert rider.shared() == []


def test_only_asks_for_the_boats_here(addon):
    game = Player(addon, "Asker")
    game.go(MENETHIL)
    assert [m.text for m in game.wow.sent.values() if m.prefix == "Dockside"] == ["Q1 5,6"]


def test_own_rides_beat_shared_ones(rider):
    rider.go(MENETHIL, T0 + 1)
    rider.hear("Dockside", f"R1 6:{T0 + 40}.00:{T0 + 1}.00")
    row = rider.rows()[1]["Theramore"]
    assert (row.source, row.disputed) == ("your ride", True)


@pytest.mark.parametrize("text", [
    "R1", "R1 ", "R1 6", "R1 6:5000", "R1 99:5000:5000", "R1 6:nan:5000", "R1 6:1e999:5000", "R1 6:-5:5000",
    "R1 6:5000:9999", "R1 6:9999:5000", "R1 6:5000:5000:1", "R2 6:5000:5000", "Q1 6", "R1 6:5000:5000" * 40])
def test_bad_shares_give_nothing(game_messages, text):
    assert list(game_messages.Decode("Dockside", text, 5010).values()) == []


@pytest.mark.parametrize("text,ids", [
    ("Q1 6", [6]), ("Q1 5,6", [5, 6]), ("Q1 6,6,99,x", [6]), ("Q1", []), ("Q2 6", []), ("R1 6:1:1", []), ("Q1 " + "6," * 200, [])])
def test_requests_read(game_messages, text, ids):
    assert list(game_messages.Wanted("Dockside", text).values()) == ids


@pytest.fixture
def game_messages(addon):
    return Game(addon).ns.Messages


def test_every_ride_fits_in_one_message(game_messages, addon):
    a = Game(addon)
    rides = a.a.table([{"routeId": i, "start": 1798686207.704, "observed": 1798686377.427} for i in range(1, 7)])
    text = a.ns.Messages.Share(rides)
    assert len(text) <= 253
    [first, *_] = a.ns.Messages.Decode("Dockside", text, 1798686400).values()
    assert (first.routeId, first.start, first.observed) == (1, 1798686207.70, 1798686377.43)


def test_ignores_its_own_messages_coming_back(rider):
    # Seen in the game: the guild channel echoes them under a name we don't recognise.
    rider.hear("Dockside", "Q1 6", channel="GUILD")
    tick(rider, FAR_AWAY, range(T0, T0 + 6))
    [text] = rider.shared()
    rider.hear("Dockside", text, sender="Not My Name", channel="GUILD")
    saved = rider.a.lua.globals().DocksideDB.realms.Realm[6]
    assert saved.ride and not saved.heard
