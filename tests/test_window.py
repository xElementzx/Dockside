import pytest

FILES = ["Routes.lua", "Schedule.lua", "Anchors.lua", "Messages.lua", "Core.lua", "Window.lua"]


@pytest.fixture
def env(addon):
    a = addon(FILES, fake_wow=True)
    a.wow = a.lua.globals().wow
    a.wow.event("PLAYER_LOGIN")
    return a


def go(env, *place):
    env.wow.position = env.table(place)
    env.wow.tick()


def row_text(env, docked=None, seconds=None, source=None, disputed=False, unverified=False, estimated=False):
    row = {"destination": "Theramore", "source": source, "disputed": disputed, "unverified": unverified,
           "estimated": estimated, "status": {"docked": docked, "seconds": seconds}}
    return env.ns.RowText(env.table(row))


@pytest.mark.parametrize("args,expected", [
    (dict(docked=False, seconds=134.2, source="yours"), ("Theramore", "arrives in 2:14", "yours")),
    (dict(docked=True, seconds=38, source="Nauticus"), ("Theramore", "docked, leaves in 0:38", "Nauticus")),
    (dict(docked=False, seconds=134, source="server clock", estimated=True),
     ("Theramore", "arrives in ~2:14", "server clock")),
    (dict(docked=False, seconds=134, source="yours", unverified=True), ("Theramore", "arrives in ~2:14", "yours")),
    (dict(docked=True, seconds=38, source="ForeverTransport", unverified=True),
     ("Theramore", "docked, leaves in ~0:38", "ForeverTransport")),
    (dict(docked=False, seconds=5, source="yours", disputed=True), ("Theramore", "arrives in 0:05", "yours ?")),
])
def test_row_text(env, args, expected):
    assert tuple(env.ns.RowText and row_text(env, **args)) == expected


def visible_rows(env):
    return [r for r in env.ns.window.rows.values() if r.frame.shown]


def test_window_follows_docks(env):
    window = env.ns.window
    assert window.frame.shown is False
    go(env, -3800, -580, 0)
    assert window.frame.shown is True
    assert window.title.text == "Menethil Harbor"
    assert [r.destination.text for r in visible_rows(env)] == ["Southshore, Auberdine", "Theramore"]
    go(env, 6500, 850, 1)
    assert window.title.text == "Auberdine" and len(visible_rows(env)) == 3
    go(env, -1100, -555, 0)
    assert window.title.text == "Southshore" and len(visible_rows(env)) == 1
    go(env, 0, 0, 0)
    assert window.frame.shown is False


def test_button_sets_the_boat_on_its_row(env):
    go(env, 6500, 850, 1)
    go(env, -3800, -580, 0)
    theramore = visible_rows(env)[1]
    assert theramore.source.text == "server clock"
    theramore.button.scripts.OnClick(theramore.button)
    assert theramore.time.text == "docked, leaves in 1:00"
    assert theramore.source.text == "yours"
    assert visible_rows(env)[0].source.text == "server clock"


def test_no_buttons_away_from_the_dock(env):
    go(env, -3000, -580, 0)
    env.lua.globals().SlashCmdList.DOCKSIDE("")
    assert env.ns.window.frame.shown is True
    assert not any(r.button.shown for r in visible_rows(env))


def test_position_is_saved_and_restored(env):
    window = env.ns.window
    window.frame.scripts.OnDragStop(window.frame)
    point = env.lua.globals().DocksideDB.settings.point
    assert list(point.values()) == ["CENTER", "CENTER", 12, 34]
    go(env, -3800, -580, 0)
    placed = window.frame.point
    assert [placed[i] for i in (1, 3, 4, 5)] == ["CENTER", "CENTER", 12, 34]


def test_damaged_saved_position_uses_default(env):
    env.lua.globals().DocksideDB.settings.point = env.table(["CENTER", 5])
    go(env, -3800, -580, 0)
    assert env.ns.window.frame.point[1] == "TOP"
