import re
from pathlib import Path

import pytest

import nauticus

ADDON = Path(__file__).resolve().parent.parent / "Dockside"
FILES = ["Routes.lua", "Tracks.lua", "Schedule.lua", "Anchors.lua", "Messages.lua", "Share.lua", "Ride.lua", "Core.lua"]
MENETHIL = (-3800, -580, 0)
THERAMORE = (-4016, -4740, 1)
FAR_AWAY = (0, 0, 0)
T0 = 1_000_000


class Game:
    def __init__(self, addon, saved=None):
        self.a = addon(FILES, fake_wow=True)
        self.wow, self.ns = self.a.lua.globals().wow, self.a.ns
        self.a.lua.globals().DocksideDB = self.a.table(saved) if saved is not None else None
        self.wow.event("PLAYER_LOGIN")

    def go(self, place, time=None):
        self.wow.position = self.a.table(place) if place else None
        if time is not None:
            self.wow.time = time
        self.wow.tick()

    def rows(self):
        port, rows = self.ns.GetRows()
        return port, {r.destination: r for r in rows.values()}

    def hear(self, prefix, text, sender="Someone-Realm", channel="YELL"):
        self.wow.event("CHAT_MSG_ADDON", prefix, text, channel, sender)

    def slash(self, text=""):
        self.a.lua.globals().SlashCmdList.DOCKSIDE(text)

    def sent(self):
        return [(m.prefix, m.channel) for m in self.wow.sent.values()]

    def printed(self):
        return list(self.wow.printed.values())


@pytest.fixture
def game(addon):
    return Game(addon)


def test_menethil_lists_both_boats(game):
    game.go(MENETHIL)
    port, rows = game.rows()
    assert port == "Menethil Harbor"
    assert list(rows) == ["Southshore, Auberdine", "Theramore"]
    assert all(r.status and r.estimated and r.source == "server clock" for r in rows.values())


def test_server_clock_matches_a_real_ride(game):
    """A ride on 2026-12-31 put this boat 34.3 s into its path, about 7.6 s from Rut'theran."""
    game.go((8532, 1023, 1), 1798669499)
    status = game.rows()[1]["Auberdine"].status
    assert status.docked is False
    assert status.seconds == pytest.approx(7.6, abs=3)


def test_no_port_far_away(game):
    game.go(FAR_AWAY)
    assert game.rows() == (None, {})


def test_same_coordinates_on_another_map_are_not_a_port(game):
    game.go((*MENETHIL[:2], 1))
    assert game.rows()[0] is None


def test_missing_position_gives_no_port(game):
    game.go(MENETHIL)
    game.go(None)
    assert game.rows() == (None, {})


def test_secret_position_gives_no_port(game):
    game.wow.secret[MENETHIL[0]] = True
    game.go(MENETHIL)
    assert game.rows()[0] is None


def test_ride_sets_countdown(game):
    game.go(MENETHIL)
    game.ns.SetRide(6, game.wow.time)
    row = game.rows()[1]["Theramore"]
    assert (row.status.docked, row.status.seconds, row.source) == (True, 60, "your ride")
    game.go(MENETHIL, T0 + 100)
    status = game.rows()[1]["Theramore"].status
    assert (status.docked, status.seconds) == (False, pytest.approx(229.315))


def test_ride_carries_over_to_the_other_dock(game):
    game.go(MENETHIL)
    game.ns.SetRide(6, game.wow.time)
    game.go(THERAMORE)
    assert game.rows()[1]["Menethil Harbor"].status.seconds == pytest.approx(163.685)


def test_alert_once_per_arrival(game):
    game.go(MENETHIL)
    game.ns.SetRide(6, game.wow.time)
    for t in range(1, 700):
        game.go(MENETHIL, T0 + t)
    alerts = [p for p in game.printed() if "Theramore" in p]
    assert alerts == ["Dockside: Theramore boat arrives in 30 seconds"] * 2
    assert game.wow.sounds == len(game.printed())


def test_estimated_alert_says_about(game):
    game.go(THERAMORE)
    for t in range(1, 330):
        game.go(THERAMORE, T0 + t)
    assert game.printed() == ["Dockside: Menethil Harbor boat arrives in about 30 seconds"]


def test_no_alert_from_a_rough_estimate(game):
    for t in range(0, 360):
        game.go((1952, 1017, 2991), T0 + t)
    assert game.rows()[1]["Skywatch Plateau"].status
    assert game.printed() == []


def test_no_alert_when_off_or_away(game):
    game.go(MENETHIL)
    game.ns.SetRide(6, game.wow.time)
    game.slash("alert")
    for t in range(1, 320):
        game.go(MENETHIL, T0 + t)
    game.slash("alert")
    for t in range(320, 650):
        game.go(FAR_AWAY, T0 + t)
    assert game.wow.sounds == 0
    assert game.printed() == ["Dockside: alert off", "Dockside: alert on"]


def test_asks_when_only_estimated_and_waits_180s(game):
    game.wow.guild = True
    game.go(MENETHIL)
    first = [("NauticSync", "GUILD"), ("NauticSync", "YELL"), ("FTrans2", "GUILD"), ("FTrans2", "YELL"),
             ("Dockside", "GUILD"), ("Dockside", "YELL")]
    assert game.sent() == first
    game.go(MENETHIL, T0 + 179)
    assert game.sent() == first
    game.go(MENETHIL, T0 + 180)
    assert game.sent() == first * 2


@pytest.mark.parametrize("raid,expected", [(True, "RAID"), (False, "PARTY")])
def test_asks_group(game, raid, expected):
    game.wow.raid, game.wow.group = raid, not raid
    game.go(MENETHIL)
    assert [c for _, c in game.sent()][:2] == [expected, "YELL"]


def test_does_not_ask_when_all_set(game):
    game.wow.sendFails = True
    game.go(MENETHIL)
    game.ns.SetRide(5, game.wow.time)
    game.ns.SetRide(6, game.wow.time)
    game.wow.sendFails = False
    game.go(MENETHIL, T0 + 500)
    assert game.sent() == []


def test_only_asks_addons_that_can_answer(game):
    game.wow.sendFails = True
    game.go(MENETHIL)
    game.ns.SetRide(6, game.wow.time)
    game.wow.sendFails = False
    game.go(MENETHIL, T0 + 500)
    assert {p for p, _ in game.sent()} == {"FTrans2", "Dockside"}


def test_does_not_ask_away_or_in_instance(game):
    game.go(FAR_AWAY)
    game.wow.instance = True
    game.go(MENETHIL)
    assert game.sent() == []


def test_heard_time_fills_row(game):
    game.go(MENETHIL)
    game.hear("NauticSync", nauticus.message([(6, 100_000)]))
    row = game.rows()[1]["Theramore"]
    assert (row.source, row.status.seconds) == ("Nauticus", pytest.approx(229.315))
    game.hear("FTrans2", f"A|5|1|{T0}.000|{T0}.000|3", channel="WHISPER")
    assert game.rows()[1]["Southshore, Auberdine"].source == "ForeverTransport"


def test_own_and_secret_messages_ignored(game):
    game.go(MENETHIL)
    text = nauticus.message([(6, 100_000)])
    game.hear("NauticSync", text, sender="Me-Realm")
    game.hear("NauticSync", text, sender="Me")
    game.wow.secret[text] = True
    game.hear("NauticSync", text)
    game.hear("NauticSync", None)
    assert game.rows()[1]["Theramore"].source == "server clock"


def test_registers_prefixes(game):
    assert dict(game.wow.prefixes.items()) == {"NauticSync": True, "FTrans2": True, "Dockside": True}


def test_debug_prints_messages(game):
    game.slash("debug")
    game.hear("NauticSync", nauticus.message([(6, 100_000)]))
    game.hear("Unrelated", "x")
    assert game.printed()[1:] == ["Dockside: NauticSync from Someone-Realm over YELL: 1 sightings, 1 used"]


def test_slash_hides_at_dock_until_next_visit(game):
    game.go(MENETHIL)
    game.slash()
    assert game.rows()[0] is None
    game.go(MENETHIL)
    assert game.rows()[0] is None
    game.go(FAR_AWAY)
    game.go(MENETHIL)
    assert game.rows()[0] == "Menethil Harbor"


def test_slash_away_shows_nearest(game):
    game.go((-3000, -580, 0))
    game.slash()
    port, rows = game.rows()
    assert port == "Nearest dock: Menethil Harbor"
    game.slash()
    assert game.rows()[0] is None


def test_slash_with_no_dock_on_map(game):
    game.go((0, 0, 530))
    game.slash()
    assert game.rows()[0] is None
    assert game.printed() == ["Dockside: no dock on this map"]


def test_realms_are_separate_and_saved(addon):
    game = Game(addon)
    game.go(MENETHIL)
    game.ns.SetRide(6, game.wow.time)
    start = game.a.lua.globals().DocksideDB.realms.Realm[6].ride.start
    same = Game(addon, {"realms": {"Realm": {6: {"ride": {"start": start, "observed": start}}}}})
    same.go(MENETHIL)
    assert same.rows()[1]["Theramore"].source == "your ride"
    other = Game(addon, {"realms": {"Elsewhere": {6: {"ride": {"start": start, "observed": start}}}}})
    other.go(MENETHIL)
    assert other.rows()[1]["Theramore"].source == "server clock"


@pytest.mark.parametrize("saved", ["junk", {"realms": 3, "settings": "x"}, {"realms": {"Realm": 7}}])
def test_damaged_saved_variables(addon, saved):
    game = Game(addon, saved)
    game.go(MENETHIL)
    game.ns.SetRide(6, game.wow.time)
    assert game.rows()[1]["Theramore"].source == "your ride"
    assert game.ns.settings.alert is True


def test_now_has_sub_second_accuracy(game):
    for i in range(20):
        game.wow.time = T0 + 5 + i * 0.1
        now = game.ns.Now()
    assert now == pytest.approx(game.wow.time, abs=0.11)


def test_secrecy_is_checked_before_anything_else(game):
    """In the real game even comparing a secret value with nil is an error."""
    before = game.wow.secretChecks
    assert game.ns.Readable(None) is False
    assert game.wow.secretChecks == before + 1


def test_clock_recovers_from_a_bad_reading(game):
    game.wow.serverSkew = 20
    game.ns.Now()
    game.wow.serverSkew = 0
    assert game.ns.Now() == pytest.approx(game.wow.time, abs=1)


def test_no_chat_channel_calls():
    banned = r"JoinChannel|JoinTemporaryChannel|JoinPermanentChannel|LeaveChannel|SendChatMessage"
    for f in ADDON.glob("*.lua"):
        assert not re.search(banned, f.read_text(encoding="utf-8")), f.name


def test_toc_lists_every_file():
    toc = (ADDON / "Dockside.toc").read_text(encoding="utf-8")
    assert "## Interface: 16001" in toc and "## SavedVariables: DocksideDB" in toc
    listed = [l for l in toc.splitlines() if l.endswith(".lua")]
    assert listed == FILES + ["Themes.lua", "Daylight.lua", "RouteLine.lua", "Menu.lua", "Window.lua"]
    assert all((ADDON / f).exists() for f in FILES)


def test_server_clock_matches_a_real_docking(game):
    """The player clicked by hand as this boat docked at Steamwheedle Port on 2026-12-31."""
    game.go((-6932, -4950, 1), 1798679425.758)
    status = game.rows()[1]["Powderfuse Port"].status
    late = status.seconds if not status.docked else 60 - status.seconds
    assert late < 2 or late > 269


def test_leaves_the_games_shared_ui_alone():
    """Using these from an addon can get the game's own actions blocked, such as target markers."""
    banned = r"MenuUtil|UIDropDownMenu|StaticPopup|UISpecialFrames|UIPanelWindows|hooksecurefunc|ShowUIPanel"
    for f in ADDON.glob("*.lua"):
        code = re.sub(r"--.*", "", f.read_text(encoding="utf-8"))
        assert not re.search(banned, code), f.name


AWAY = (-3000, -580, 0)


def test_opened_with_slash_stays_open_past_a_dock(game):
    game.go(AWAY)
    game.slash()
    game.go(MENETHIL)
    assert game.rows()[0] == "Menethil Harbor"
    game.go(AWAY)
    assert game.rows()[0] == "Nearest dock: Menethil Harbor"


def test_opened_with_slash_comes_back_after_a_map_without_docks(game):
    game.go(AWAY)
    game.slash()
    game.go((0, 0, 530))
    assert game.rows()[0] is None
    game.go(AWAY)
    assert game.rows()[0] == "Nearest dock: Menethil Harbor"


@pytest.mark.parametrize("close", ["button", "slash"])
def test_closing_lasts_until_the_next_dock(game, close):
    game.go(AWAY)
    game.slash()
    game.ns.Close() if close == "button" else game.slash()
    assert game.rows()[0] is None
    game.go((-3010, -580, 0))
    assert game.rows()[0] is None
    game.go(MENETHIL)
    assert game.rows()[0] == "Menethil Harbor"
    game.go(AWAY)  # it opened by itself this time, so it closes by itself
    assert game.rows()[0] is None


def test_closing_at_a_dock_after_slash_unpins(game):
    game.go(AWAY)
    game.slash()
    game.go(MENETHIL)
    game.ns.Close()
    assert game.rows()[0] is None
    game.go(AWAY)
    assert game.rows()[0] is None
    game.go(MENETHIL)
    assert game.rows()[0] == "Menethil Harbor"
