import pytest

FILES = ["Routes.lua", "Tracks.lua", "Schedule.lua", "Anchors.lua", "Messages.lua", "Share.lua", "Ride.lua", "Core.lua", "Themes.lua", "Daylight.lua", "RouteLine.lua", "Menu.lua", "Window.lua"]


@pytest.fixture
def env(addon):
    a = addon(FILES, fake_wow=True)
    a.wow = a.lua.globals().wow
    a.wow.event("PLAYER_LOGIN")
    return a


def go(env, *place):
    env.wow.position = env.table(place)
    env.wow.tick()


def row_text(env, docked=None, seconds=None, source=None, disputed=False, unverified=False, estimated=False, left=False):
    row = {"destination": "Theramore", "left": left, "source": source, "disputed": disputed, "unverified": unverified,
           "estimated": estimated, "status": {"docked": docked, "seconds": seconds}}
    return env.ns.RowText(env.table(row))


@pytest.mark.parametrize("args,expected", [
    (dict(docked=False, seconds=134.2, source="your ride"), ("Theramore", "arrives in 2:14", "[You]")),
    (dict(docked=True, seconds=38, source="Nauticus"), ("Theramore", "docked, leaves in 0:38", "[Player]")),
    (dict(docked=False, seconds=134, source="server clock", estimated=True),
     ("Theramore", "arrives in ~2:14", "[Server]")),
    (dict(docked=False, seconds=134, source="your ride", unverified=True), ("Theramore", "arrives in ~2:14", "[You]")),
    (dict(docked=True, seconds=38, source="ForeverTransport", unverified=True),
     ("Theramore", "docked, leaves in ~0:38", "[Player]")),
    (dict(docked=False, seconds=412, source="server clock", estimated=True, left=True),
     ("Theramore", "back in ~6:52", "[Server]")),
    (dict(docked=False, seconds=5, source="your ride", disputed=True), ("Theramore", "arrives in 0:05", "[You] ?")),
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
    assert theramore.source.text == "[Server]"
    env.ns.SetRide(6, env.wow.time)
    assert theramore.time.text == "docked, leaves in 1:00"
    assert theramore.source.text == "[You]"
    assert visible_rows(env)[0].source.text == "[Server]"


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


def click(env, item):
    item.button.scripts.OnClick(item.button)


def open_menu(env):
    frame = env.ns.window.frame
    frame.scripts.OnMouseUp(frame, "RightButton")
    return {i.text.text: i for i in env.ns.Menu["items"].values()}


def ticked(env):
    return [i.text.text for i in env.ns.Menu["items"].values() if i.mark.shown]


def test_right_click_menu(env):
    go(env, *MENETHIL)
    frame = env.ns.window.frame
    frame.scripts.OnMouseUp(frame, "LeftButton")
    assert env.ns.Menu.frame is None
    items = open_menu(env)
    assert list(items) == ["WoW: Forever", "Classic", "Tooltip", "Minimal", "Route line", "30-second alert", "Share my rides",
                           "Hide until the next dock"]
    assert env.ns.Menu.frame.shown is True
    assert list(env.ns.Menu.frame.point.values())[3:] == [150, 100]  # at the cursor
    assert ticked(env) == ["WoW: Forever", "Route line", "30-second alert", "Share my rides"]
    click(env, items["Minimal"])
    click(env, items["Route line"])
    click(env, items["30-second alert"])
    assert shown_chromes(env) == ["minimal"]
    assert (env.ns.settings.line, env.ns.settings.alert) == (False, False)
    assert ticked(env) == ["Minimal", "Share my rides"]
    assert env.ns.Menu.frame.shown is True
    click(env, items["Hide until the next dock"])
    assert env.ns.Menu.frame.shown is False and frame.shown is False


def test_menu_closes_when_you_click_elsewhere(env):
    go(env, *MENETHIL)
    open_menu(env)
    env.wow.mouseOver = True
    env.wow.event("GLOBAL_MOUSE_DOWN", "LeftButton")
    assert env.ns.Menu.frame.shown is True
    env.wow.mouseOver = False
    env.wow.event("GLOBAL_MOUSE_DOWN", "LeftButton")
    assert env.ns.Menu.frame.shown is False


def test_menu_opens_with_current_ticks_every_time(env):
    go(env, *MENETHIL)
    open_menu(env)
    slash(env, "theme classic")
    open_menu(env)
    assert ticked(env)[0] == "Classic"


def test_one_boat_window_is_tall_enough_for_the_games_corners(env):
    """The bottom corners are about 90 tall and stick out of the top of a shorter window."""
    window = env.ns.window
    go(env, -1100, -555, 0)
    assert len(visible_rows(env)) == 1
    assert window.frame.height == 32 + 78 + 10
    env.ns.ToggleLine()
    assert window.frame.height == 110
    assert visible_rows(env)[0].frame.point[3] == -32 - 17  # centred in the spare 34
    go(env, *MENETHIL)
    assert window.frame.height == 110
    assert [r.frame.point[3] for r in visible_rows(env)] == [-32, -66]
    env.ns.ToggleLine()
    assert [r.frame.point[3] for r in visible_rows(env)] == [-32, -110]
    env.ns.ToggleLine()
    slash(env, "theme minimal")
    go(env, -1100, -555, 0)
    assert window.frame.height == 64
    assert visible_rows(env)[0].frame.point[3] == -26


T0 = 1_000_000


def frame_update(env, time):
    env.wow.time = time
    frame = env.ns.window.frame
    frame.scripts.OnUpdate(frame, 0.01)


def test_route_line_follows_the_boat(env):
    """Route 6 leaves Menethil 60 s into its loop and reaches Theramore at 163.7 s."""
    go(env, *MENETHIL)
    env.ns.SetRide(6, T0)
    line = visible_rows(env)[1].line
    assert (line.names[1].text, line.names[2].text) == ("Menethil Harbor", "Theramore")
    assert line.boat.point[4] == 0
    xs = []
    for t in range(60, 164):
        frame_update(env, T0 + t)
        xs.append(line.boat.point[4])
    assert xs == sorted(xs) and xs[0] < 1
    assert line.width - 24 - 1 < xs[-1] <= line.width - 24
    assert xs[52] == pytest.approx((line.width - 24) / 2, abs=3)
    frame_update(env, T0 + 170)
    assert (line.names[1].text, line.names[2].text) == ("Theramore", "Menethil Harbor")
    assert line.boat.point[4] == 0


def test_wake_only_while_sailing(env):
    go(env, *MENETHIL)
    env.ns.SetRide(6, T0)
    line = visible_rows(env)[1].line
    frame_update(env, T0 + 10)
    assert not any(f.shown for f in line.wake.values())
    frame_update(env, T0 + 110)
    assert all(f.shown for f in line.wake.values())


def test_boat_or_zeppelin(env):
    go(env, *MENETHIL)
    assert visible_rows(env)[0].line.boat.texture.endswith("Boat")
    go(env, 1318, -4658, 1)
    assert all(r.line.boat.texture.endswith("Zeppelin") for r in visible_rows(env))


def test_on_board_shows_one_line(env):
    from test_ride import boat_at
    for t in range(105, 160):
        env.wow.time = T0 + t
        go(env, *boat_at(6, t))
    assert env.ns.window.title.text == "On board"
    [first] = visible_rows(env)
    assert first.line.frame.shown
    assert yours(first.line) == [2]  # the next stop
    assert (first.line.names[1].text, first.line.names[2].text) == ("Menethil Harbor", "Theramore")


def test_art_files_exist():
    from conftest import ADDON
    for name in ("Boat", "Zeppelin"):
        header = (ADDON / "Media" / f"{name}.tga").read_bytes()[:18]
        assert header[2] == 2 and header[12:17] == bytes([64, 0, 64, 0, 32])


def names(line):
    return [n.text for n in line.names.values() if n.shown]


def test_three_stop_boat_shows_its_whole_circuit(env):
    """Route 5: Menethil 0-60, Southshore 202-262, Auberdine 347-407, back at 486."""
    go(env, *MENETHIL)
    env.ns.SetRide(5, T0)
    line = visible_rows(env)[0].line
    assert names(line) == ["Menethil", "Southshore", "Auberdine", "Menethil"]
    span, xs = line.width - 24, {}
    for t in range(0, 486):
        frame_update(env, T0 + t)
        xs[t] = line.boat.point[4]
    assert list(xs.values()) == sorted(xs.values())
    assert xs[30] == 0
    assert xs[230] == pytest.approx(span / 3)
    assert xs[380] == pytest.approx(span * 2 / 3)
    assert xs[485] == pytest.approx(span, abs=1)
    assert [d.point[4] for d in line.docks.values() if d.shown] == pytest.approx(
        [0, 12 + span / 3 - 2, 12 + span * 2 / 3 - 2, line.width - 4])


def test_circuit_starts_at_the_dock_you_are_at(env):
    go(env, 6406, 823, 1)
    env.ns.SetRide(5, T0)
    line = next(r.line for r in visible_rows(env) if r.destination.text == "Menethil Harbor, Southshore")
    assert names(line) == ["Auberdine", "Menethil", "Southshore", "Auberdine"]
    frame_update(env, T0 + 30)
    assert line.boat.point[4] == pytest.approx((line.width - 24) / 3)


def test_circuit_lights_the_stop_it_is_at_or_heading_for(env):
    go(env, *MENETHIL)
    env.ns.SetRide(5, T0)
    line = visible_rows(env)[0].line
    for t, expected in ((30, [1]), (130, [2]), (230, [2]), (300, [3]), (380, [3]), (450, [4])):
        frame_update(env, T0 + t)
        assert [i for i, n in line.names.items() if n.shown and n.font == "GameFontHighlightSmall"] == expected, t


def test_two_stop_line_is_unchanged(env):
    go(env, *MENETHIL)
    env.ns.SetRide(6, T0)
    line = visible_rows(env)[1].line
    assert names(line) == ["Menethil Harbor", "Theramore"]
    assert len([d for d in line.docks.values() if d.shown]) == 2


def test_circuit_on_board_starts_at_menethil(env):
    from test_ride import boat_at
    for t in range(95, 150):
        env.wow.time = T0 + t
        go(env, *boat_at(5, t))
    assert env.ns.window.title.text == "On board"
    assert names(visible_rows(env)[0].line) == ["Menethil", "Southshore", "Auberdine", "Menethil"]
    assert len(visible_rows(env)) == 1
    env.ns.ToggleLine()
    assert len(visible_rows(env)) == 3


# How wide the names are drawn in the game, measured from a screenshot.
NAME_WIDTHS = {"Menethil": 48, "Southshore": 61, "Auberdine": 57}


@pytest.mark.parametrize("theme", ["forever", "classic", "tooltip", "minimal"])
@pytest.mark.parametrize("first", [1, 2, 3])
def test_circuit_names_have_room(env, theme, first):
    go(env, *MENETHIL)
    slash(env, "theme " + theme)
    line = visible_rows(env)[0].line
    route = env.ns.ROUTES[5]
    data = {"lineFrom": first, "stopIndex": first, "start": T0, "loop": route.loop, "estimated": True}
    line.Update(line, route, env.table(data), T0 + 10, 0)
    shown = [n.text for n in line.names.values()]
    edges = []
    for i, name in enumerate(shown):
        width = NAME_WIDTHS[name]
        middle = 12 + i / 3 * (line.width - 24)
        left = 0 if i == 0 else line.width - width if i == 3 else middle - width / 2
        edges.append((left, left + width))
    assert all(b[0] - a[1] >= 14 for a, b in zip(edges, edges[1:])), (shown, edges)


def test_only_a_circuit_widens_the_window(env):
    go(env, *MENETHIL)
    frame = env.ns.window.frame
    assert frame.width == 350
    env.ns.ToggleLine()
    assert frame.width == 290
    env.ns.ToggleLine()
    go(env, 1318, -4658, 1)
    assert frame.width == 290


def times(line):
    return [t.text for t in line.times.values() if t.shown]


def yours(line):
    return [i for i, t in line.times.items() if t.shown and t.font == "GameFontNormalSmall"]


def test_times_sit_above_the_ports(env):
    """Route 6: Menethil 0-60, Theramore 163.7-223.7, back at 329.3."""
    go(env, *MENETHIL)
    env.ns.SetRide(6, T0)
    row = visible_rows(env)[1]
    line = row.line
    assert row.time.shown is False
    frame_update(env, T0 + 20)     # docked here
    assert (names(line), times(line)) == (["Menethil Harbor", "Theramore"], ["leaves 0:40", "2:23"])
    frame_update(env, T0 + 100)    # on the way there
    assert (names(line), times(line)) == (["Menethil Harbor", "Theramore"], ["3:49", "1:03"])
    assert yours(line) == [1]
    frame_update(env, T0 + 200)    # docked over there
    assert (names(line), times(line)) == (["Theramore", "Menethil Harbor"], ["leaves 0:23", "2:09"])
    assert yours(line) == [2]
    frame_update(env, T0 + 300)    # coming back
    assert (names(line), times(line)) == (["Theramore", "Menethil Harbor"], ["3:13", "0:29"])


def test_times_above_a_circuit(env):
    """Route 5: Menethil 0-60, Southshore 202-262, Auberdine 347-407, back at 486."""
    go(env, *MENETHIL)
    env.ns.SetRide(5, T0)
    line = visible_rows(env)[0].line
    frame_update(env, T0 + 20)
    assert times(line) == ["leaves 0:40", "3:02", "5:26", "7:46"]
    assert yours(line) == [1, 4]
    frame_update(env, T0 + 100)
    assert times(line) == ["", "1:42", "4:06", "6:26"]     # the first is the same dock as the last
    frame_update(env, T0 + 230)
    assert times(line) == ["", "leaves 0:32", "1:56", "4:16"]
    frame_update(env, T0 + 300)
    assert times(line) == ["", "6:28", "0:46", "3:06"]


def test_predicted_times_are_marked(env):
    go(env, *MENETHIL)
    line = visible_rows(env)[1].line
    assert all("~" in t for t in times(line))


def test_words_come_back_without_the_line(env):
    go(env, *MENETHIL)
    env.ns.SetRide(6, T0)
    env.ns.ToggleLine()
    frame_update(env, T0 + 100)
    env.ns.window.Refresh(env.ns.window)
    row = visible_rows(env)[1]
    assert row.time.shown is True and row.time.text == "back in 3:49"
    env.ns.ToggleLine()
    assert row.time.shown is False


@pytest.mark.parametrize("channel,tag", [
    ("GUILD", "[Guild]"), ("PARTY", "[Party]"), ("RAID", "[Raid]"), ("INSTANCE_CHAT", "[Party]"),
    ("YELL", "[Local]"), ("SAY", "[Local]"), ("WHISPER", "[Player]")])
def test_heard_times_show_who_told_you(env, channel, tag):
    go(env, *MENETHIL)
    env.wow.event("CHAT_MSG_ADDON", "FTrans2", f"A|6|1|{T0}.000|{T0}.000|3", channel, "Someone-Realm")
    source = visible_rows(env)[1].source
    assert source.text == tag
    assert list(source.point.values())[0] == "TOPRIGHT"


def test_times_heard_before_channels_were_saved(addon):
    a = addon(FILES, fake_wow=True)
    a.lua.globals().DocksideDB = a.table({"realms": {"Realm": {
        6: {"heard": {"start": T0, "observed": T0, "source": "Nauticus"}}}}})
    a.wow = a.lua.globals().wow
    a.wow.event("PLAYER_LOGIN")
    go(a, *MENETHIL)
    assert visible_rows(a)[1].source.text == "[Player]"
