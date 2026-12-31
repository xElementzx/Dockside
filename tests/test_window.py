import pytest

FILES = ["Routes.lua", "Tracks.lua", "Schedule.lua", "Anchors.lua", "Messages.lua", "Ride.lua", "Core.lua", "Themes.lua", "Window.lua"]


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
    (dict(docked=False, seconds=134.2, source="your ride"), ("Theramore", "arrives in 2:14", "your ride")),
    (dict(docked=True, seconds=38, source="Nauticus"), ("Theramore", "docked, leaves in 0:38", "Nauticus")),
    (dict(docked=False, seconds=134, source="server clock", estimated=True),
     ("Theramore", "arrives in ~2:14", "server clock")),
    (dict(docked=False, seconds=134, source="your ride", unverified=True), ("Theramore", "arrives in ~2:14", "your ride")),
    (dict(docked=True, seconds=38, source="ForeverTransport", unverified=True),
     ("Theramore", "docked, leaves in ~0:38", "ForeverTransport")),
    (dict(docked=False, seconds=5, source="your ride", disputed=True), ("Theramore", "arrives in 0:05", "your ride ?")),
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


def test_ride_updates_only_that_boat(env):
    go(env, -3800, -580, 0)
    theramore = visible_rows(env)[1]
    assert theramore.source.text == "server clock"
    env.ns.SetRide(6, env.wow.time)
    assert theramore.time.text == "docked, leaves in 1:00"
    assert theramore.source.text == "your ride"
    assert visible_rows(env)[0].source.text == "server clock"


def test_rows_have_no_button(env):
    go(env, -3800, -580, 0)
    assert all(r.button is None for r in visible_rows(env))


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


MENETHIL = (-3800, -580, 0)
THEMES = ["forever", "classic", "tooltip", "minimal"]


def slash(env, text=""):
    env.lua.globals().SlashCmdList.DOCKSIDE(text)


def printed(env):
    return list(env.wow.printed.values())


def shown_chromes(env):
    return [name for name, c in env.ns.window.chromes.items() if c.frame.shown]


def test_default_theme_is_the_games_own_window(env):
    go(env, *MENETHIL)
    assert env.ns.settings.theme == "forever"
    assert shown_chromes(env) == ["forever"]
    assert env.ns.window.chromes.forever.frame.template == "DefaultPanelTemplate"


def test_close_button_hides_until_the_next_dock(env):
    window = env.ns.window
    go(env, *MENETHIL)
    close = window.chromes.forever.close
    close.scripts.OnClick(close)
    assert window.frame.shown is False
    go(env, *MENETHIL)
    assert window.frame.shown is False
    go(env, -1100, -555, 0)
    assert window.frame.shown is True


@pytest.mark.parametrize("theme", THEMES)
def test_every_theme_shows_rows_and_closes(env, theme):
    window = env.ns.window
    go(env, *MENETHIL)
    slash(env, "theme " + theme)
    assert env.lua.globals().DocksideDB.settings.theme == theme
    assert shown_chromes(env) == [theme]
    assert [r.destination.text for r in visible_rows(env)] == ["Southshore, Auberdine", "Theramore"]
    close = window.chromes[theme].close
    close.scripts.OnClick(close)
    assert window.frame.shown is False


def test_theme_command_without_a_name_lists_them(env):
    slash(env, "theme")
    slash(env, "theme purple")
    line = "Dockside: themes are forever, classic, tooltip and minimal. Type /dock theme and a name."
    assert printed(env) == [line, line]
    assert env.ns.settings.theme == "forever"


@pytest.mark.parametrize("theme", ["purple", 5, {}])
def test_damaged_saved_theme_uses_default(addon, theme):
    a = addon(FILES, fake_wow=True)
    a.lua.globals().DocksideDB = a.table({"settings": {"theme": theme}})
    a.lua.globals().wow.event("PLAYER_LOGIN")
    assert a.ns.settings.theme == "forever"


def test_saved_theme_is_used_after_a_reload(addon):
    a = addon(FILES, fake_wow=True)
    a.wow = a.lua.globals().wow
    a.lua.globals().DocksideDB = a.table({"settings": {"theme": "minimal"}})
    a.wow.event("PLAYER_LOGIN")
    go(a, *MENETHIL)
    assert shown_chromes(a) == ["minimal"]


def test_missing_game_templates_fall_back(env):
    env.wow.missingTemplates.DefaultPanelTemplate = True
    go(env, *MENETHIL)
    assert env.ns.window.chromes.forever.frame.template == "BasicFrameTemplateWithInset"


def test_no_game_templates_at_all_still_shows_a_window(env):
    env.wow.missingTemplates.DefaultPanelTemplate = True
    env.wow.missingTemplates.BasicFrameTemplateWithInset = True
    go(env, *MENETHIL)
    assert env.ns.window.frame.shown is True
    assert env.ns.window.chromes.forever.frame.template == "BackdropTemplate"


def test_right_click_menu(env):
    go(env, *MENETHIL)
    frame = env.ns.window.frame
    frame.scripts.OnMouseUp(frame, "LeftButton")
    assert env.wow.menu is None
    frame.scripts.OnMouseUp(frame, "RightButton")
    menu = list(env.wow.menu.values())
    radios = [m for m in menu if m.kind == "radio"]
    assert [m.text for m in radios] == ["WoW: Forever", "Classic", "Tooltip", "Minimal"]
    assert [m.a(m.data) for m in radios] == [True, False, False, False]
    radios[3].b(radios[3].data)
    assert shown_chromes(env) == ["minimal"]
    alert = next(m for m in menu if m.kind == "checkbox")
    assert alert.a() is True
    alert.b()
    assert env.ns.settings.alert is False
    next(m for m in menu if m.kind == "button").a()
    assert frame.shown is False


def test_right_click_without_the_menu_api(env):
    env.lua.globals().MenuUtil = None
    frame = env.ns.window.frame
    frame.scripts.OnMouseUp(frame, "RightButton")
    assert "themes are" in printed(env)[0]


def test_one_boat_window_is_tall_enough_for_the_games_corners(env):
    """The bottom corners are about 90 tall and stick out of the top of a shorter window."""
    window = env.ns.window
    go(env, -1100, -555, 0)
    assert len(visible_rows(env)) == 1
    assert window.frame.height == 110
    assert visible_rows(env)[0].frame.point[3] == -32 - 17  # centred in the spare 34
    go(env, *MENETHIL)
    assert window.frame.height == 110
    assert [r.frame.point[3] for r in visible_rows(env)] == [-32, -66]
    slash(env, "theme minimal")
    go(env, -1100, -555, 0)
    assert window.frame.height == 64
    assert visible_rows(env)[0].frame.point[3] == -26
