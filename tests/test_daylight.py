import pytest

from test_window import FILES, MENETHIL, go, open_menu, printed, shown_chromes, slash, ticked, visible_rows

DAYLIGHT = """
daylight = { skins = {}, accent = { 0.2, 0.4, 0.9 }, font = "Sunny.ttf" }
DaylightUI = { API = {
    major = 1, minor = 33,
    Skin = function(frame, opts)
        if daylight.broken then error("changed") end
        daylight.skins[#daylight.skins + 1] = { frame = frame, window = opts.window }
    end,
    Text = function(parent) return parent:CreateFontString() end,
    Font = function() return daylight.font end,
    Accent = function() return unpack(daylight.accent) end,
    Colors = function() return { TITLE = { 1, 1, 1 }, VALUE = { 1, 1, 1 }, TEXT = { 0.9, 0.9, 0.9 }, LABEL = { 0.7, 0.7, 0.6 } } end,
    PaintAccent = function() end,
    Close = function(parent, onClick)
        local button = CreateFrame("Button", nil, parent)
        button.daylight = true
        button:SetScript("OnClick", onClick)
        return button
    end,
    On = function(event, fn) if event == "StyleChanged" then daylight.changed = fn end end,
} }
"""


def start(addon, daylight=True, settings=None, lua=""):
    a = addon([], fake_wow=True)
    a.wow = a.lua.globals().wow
    if daylight:
        a.lua.execute(DAYLIGHT)
    a.lua.execute(lua)
    if settings is not None:
        a.lua.globals().DocksideDB = a.table({"settings": settings})
    for name in FILES:
        a.load(name)
    a.wow.event("PLAYER_LOGIN")
    go(a, *MENETHIL)
    return a


def test_daylight_is_used_when_installed(addon):
    a = start(addon)
    assert a.ns.settings.theme == "daylight" and shown_chromes(a) == ["daylight"]
    chrome = a.ns.window.chromes.daylight
    assert a.lua.globals().daylight.skins[1].window is True
    assert chrome.close.daylight is True
    assert len(visible_rows(a)) == 2
    chrome.close.scripts.OnClick(chrome.close)
    assert a.ns.window.frame.shown is False


def test_it_takes_over_from_a_saved_theme_only_once(addon):
    a = start(addon, settings={"theme": "minimal"})
    assert shown_chromes(a) == ["daylight"]
    slash(a, "theme classic")
    saved = dict(a.ns.settings.items())
    assert shown_chromes(start(addon, settings={k: v for k, v in saved.items() if k != "point"})) == ["classic"]


def test_the_old_theme_comes_back_without_daylight_and_daylight_returns_with_it(addon):
    a = start(addon, settings={"theme": "minimal"})
    b = start(addon, daylight=False, settings=dict(a.ns.settings.items()))
    assert shown_chromes(b) == ["minimal"]
    c = start(addon, settings=dict(b.ns.settings.items()))
    assert shown_chromes(c) == ["daylight"]


def test_without_daylight_nothing_changes(addon):
    a = start(addon, daylight=False)
    assert shown_chromes(a) == ["forever"]
    assert "Daylight" not in open_menu(a)
    slash(a, "theme daylight")
    assert printed(a)[-1].startswith("Dockside: themes are forever, classic, tooltip and minimal.")


@pytest.mark.parametrize("lua", [
    "DaylightUI.API.major = 2", "DaylightUI.API = nil", "DaylightUI = 5", "DaylightUI.API.Skin = nil",
])
def test_a_daylight_we_cannot_use_is_ignored(addon, lua):
    assert shown_chromes(start(addon, lua=lua)) == ["forever"]


def test_a_failing_daylight_still_shows_a_window(addon):
    a = start(addon, lua="daylight.broken = true; DaylightUI.API.Close = error; DaylightUI.API.Colors = error")
    assert a.ns.window.frame.shown is True and len(visible_rows(a)) == 2
    close = a.ns.window.chromes.daylight.close
    close.scripts.OnClick(close)
    assert a.ns.window.frame.shown is False


def test_text_and_line_follow_daylights_font_and_accent(addon):
    a = start(addon)
    row = visible_rows(a)[0]
    fonts = a.ns.Themes.look.fonts
    same = a.lua.globals().rawequal
    assert same(row.destination.font, fonts.name) and same(a.ns.window.title.font, fonts.title)
    assert fonts.own.file == "Sunny.ttf" and list(fonts.own.color.values())[:3] == [0.2, 0.4, 0.9]
    assert list(row.line.sailed.color.values())[:3] == [0.2, 0.4, 0.9]
    assert list(row.line.docks[1].color.values())[:3] == [0.2, 0.4, 0.9]

    a.lua.execute('daylight.accent = { 1, 0, 0 }; daylight.font = "Other.ttf"; daylight.changed()')
    assert fonts.own.file == "Other.ttf" and list(fonts.own.color.values())[:3] == [1, 0, 0]
    assert list(row.line.sailed.color.values())[:3] == [1, 0, 0]


def test_changing_theme_puts_the_games_fonts_and_gold_back(addon):
    a = start(addon)
    row = visible_rows(a)[0]
    slash(a, "theme minimal")
    assert row.destination.font == "GameFontHighlight" and a.ns.window.title.font == "GameFontNormal"
    assert row.source.font == "GameFontDisableSmall"
    assert list(row.line.sailed.color.values())[:3] == [1, 0.82, 0]


def test_daylight_is_skinned_again_when_the_window_changes_size(addon):
    a = start(addon)
    skins = a.lua.globals().daylight.skins
    before = len(skins)
    a.ns.window.Refresh(a.ns.window)
    assert len(skins) == before
    a.ns.ToggleLine()
    assert len(skins) == before + 1


def test_menu_matches_and_lists_daylight(addon):
    a = start(addon)
    items = open_menu(a)
    assert list(items)[:5] == ["Daylight", "WoW: Forever", "Classic", "Tooltip", "Minimal"]
    assert ticked(a)[0] == "Daylight"
    backs = a.ns.Menu.backs
    assert backs.daylight.shown is True and backs.plain is None
    items["Minimal"].button.scripts.OnClick(items["Minimal"].button)
    assert backs.daylight.shown is False and backs.plain.shown is True
    slash(a, "theme")
    assert "themes are daylight, forever, classic, tooltip and minimal" in printed(a)[-1]


# Widths at our size in DaylightUI's own font, with its outline.
NAME_WIDTHS = {"Menethil": 42, "Southshore": 57, "Auberdine": 51}


@pytest.mark.parametrize("first", [1, 2, 3])
def test_circuit_names_have_room_in_daylights_font(addon, first):
    a = start(addon)
    assert a.ns.Themes.look.fonts.quiet.size == 12
    line = visible_rows(a)[0].line
    route = a.ns.ROUTES[5]
    line.Update(line, route, a.table({"lineFrom": first, "stopIndex": first, "start": 1_000_000, "loop": route.loop}), 1_000_010, 0)
    edges = []
    for i, name in enumerate(line.names.values()):
        width = NAME_WIDTHS[name.text]
        left = (0, 12 + i / 3 * (line.width - 24) - width / 2, line.width - width)[0 if i == 0 else 2 if i == 3 else 1]
        edges.append((left, left + width))
    assert len(edges) == 4 and all(b[0] - a_[1] >= 14 for a_, b in zip(edges, edges[1:])), edges
