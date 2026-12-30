# Dockside Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A small WoW: Forever addon that shows boat and zeppelin arrival and departure countdowns when you stand near a dock.

**Architecture:** A Python script turns Blizzard's route table into `Routes.lua` (loop lengths and dock offsets). Three plain-Lua modules with no game calls handle schedules, saved starting points and message decoding, so they can be tested on the PC. Two thin modules connect them to the game: `Core.lua` (events, position, messages) and `Window.lua` (display).

**Tech Stack:** Lua 5.1 (WoW client), Python 3 standard library for the generator, pytest and lupa (`lupa.lua51`) for tests.

**Spec:** `docs/2026-12-31-dockside-design.md`

## Global Constraints

- `## Interface: 16001`; saved variable is `DocksideDB`; no third-party addon libraries.
- Never call any function that joins, leaves, hides or sends to a chat channel. Nothing on the world map or minimap.
- No code or data from ForeverTransport or Tripview. Build from the spec's description only. Do not open the ForeverTransport download.
- Nauticus-derived values (measured loop lengths, message alphabet, hash) are credited in `CREDITS.md` with its MIT notice.
- Modules share the addon table: `local _, ns = ...`. `Schedule.lua`, `Anchors.lua` and `Messages.lua` make no WoW API calls; time is always a parameter.
- Times are server-time seconds. A route's `start` is the server time at which its loop offset was 0.
- Any value from the game that may be secret or nil is checked with `ns.Readable(v)` before use.

## Review Focus

1. Boat exactly at arrival, departure or loop wrap: never a negative or loop-length countdown (Task 2).
2. "Docked now" clicked twice, or on the wrong boat: the latest click replaces the earlier one (Task 3).
3. Position unavailable (instance, loading screen, secret value): window hides, no Lua error (Task 5).
4. Forged or damaged addon messages: ignored, nothing saved (Task 4).
5. Saved data from an older version or with a removed route: ignored without error (Task 3).

## Files

    Dockside/Dockside.toc   load order: Routes, Schedule, Anchors, Messages, Core, Window
    Dockside/Routes.lua     generated, never edited by hand
    Dockside/Schedule.lua   countdown maths
    Dockside/Anchors.lua    starting points and which one wins
    Dockside/Messages.lua   decode/encode Nauticus and ForeverTransport messages
    Dockside/Core.lua       events, position, asking, slash command, alert
    Dockside/Window.lua     the window
    tools/make_routes.py    generator
    tools/route_config.py   names, stop order, overrides
    tools/data/nodes.csv    rows for our 12 paths, build 1.60.1.71619
    tests/                  pytest; conftest.py loads modules through lupa.lua51

---

### Task 1: Route generator

**Files:** Create `tools/make_routes.py`, `tools/route_config.py`, `tools/data/nodes.csv`, `Dockside/Routes.lua`, `CREDITS.md`, `requirements-dev.txt` (pytest, lupa), `.gitignore`; Test `tests/test_make_routes.py`

**Interfaces:**
- Produces (Python): `build_route(nodes: list[dict], cfg: dict) -> dict` and `fetch(build: str) -> None`, which rewrites `nodes.csv` from `https://wago.tools/db2/TaxiPathNode/csv?build=<build>`.
- Produces (Lua): `ns.ROUTES[id] = { id, loop, unverified, nauticus, forevertransport, nauticusOffset, stops = { { port, name, arrive, depart, map, x, y }, ... } }`. `arrive`/`depart` are offsets in seconds. `x`,`y` are `Loc_0`,`Loc_1`; `map` is `ContinentID`. `nauticus` and `forevertransport` are booleans: may times from that addon be used?

Config, with stops as `node index: port / name`, first stop at offset 0:

| id | path | stops | flags |
|---|---|---|---|
| 1 | 302 | 7: Orgrimmar; 28: Undercity | |
| 2 | 285 | 20: Orgrimmar; 4: Grom'gol | |
| 3 | 301 | 21: Undercity; 5: Grom'gol | loop 335.298, adjust leg Grom'gol to Undercity |
| 4 | 241 | 11: Ratchet; 29: Booty Bay | |
| 5 | 11167 | 7: Menethil Harbor; 20: Southshore; 34: Auberdine | nauticus = false |
| 6 | 292 | 8: Menethil Harbor; 21: Theramore | |
| 7 | 293 | 5: Rut'theran; 17: Auberdine | loop 316.254, adjust leg Auberdine to Rut'theran |
| 8 | 303 | 20 and 1 (one 60 s stop): Feathermoon; 6: Forgotten Coast | |
| 11 | 11616 | 18: Stormwind Harbor; 6: Auberdine | unverified, nauticusOffset 17.47 |
| 12 | 11457 | 17: Zephras Isle (Windshapers Dock); 5: Skywatch Plateau | unverified, loop 347, adjust leg Zephras to Skywatch, both addons false |
| 13 | 11398 | 31: Zephras Isle (High Order Dock); 13: Dalaran | unverified, both addons false |
| 14 | 11391 | 23: Powderfuse Port; 5: Steamwheedle Port | unverified |

The two Zephras docks are separate ports. Every other repeated name is one port with several boats.

Algorithm (not determined by the tests alone):
- Sort by `NodeIndex`. Split into pieces where `Flags & 1` is set or `ContinentID` changes to the next node.
- Within a piece, join points with uniform Catmull-Rom curves in 3D. A piece's first and last nodes are control points only, unless they are stops. For a missing neighbour before the first point use `2*P0 - P1`; after the last point repeat it. Measure each curve with 200 straight steps.
- Leg length is the distance between consecutive stops, wrapping from the last piece to the first with no distance added at jumps.
- Sail time: `L/30 + 30` if `L >= 900`, else `2*sqrt(L)`. Stop time: `Delay`.
- An override changes the named leg by (override loop - calculated loop).

- [ ] **Step 1:** `git init`, create the dev files, install `requirements-dev.txt` into `.venv` (ignored by git), run `fetch("1.60.1.71619")` keeping only the 12 paths.
- [ ] **Step 2: Write failing tests**

```python
@pytest.mark.parametrize("rid,loop", [(1,356.288),(2,303.467),(4,350.823),(6,329.316),(8,317.045)])
def test_calculated_loop_matches_measured(rid, loop):
    assert route(rid)["loop"] == pytest.approx(loop, abs=0.003)

def test_three_stop_loop():        assert route(5)["loop"] == pytest.approx(486.226, abs=0.03)
def test_override_sets_loop():     assert route(3)["loop"] == pytest.approx(335.298, abs=0.001)
def test_override_keeps_good_leg():assert route(3)["stops"][1]["arrive"] == pytest.approx(156.0, abs=0.1)

@pytest.mark.parametrize("rid,arrive", [(1,190.9),(2,138.4),(4,166.9),(6,163.7),(7,164.3),(8,120.1),(5,202.1)])
def test_second_stop_arrival(rid, arrive):
    assert route(rid)["stops"][1]["arrive"] == pytest.approx(arrive, abs=0.1)

def test_first_stop_starts_loop_and_waits_60():   # every route
    for r in all_routes(): assert (r["stops"][0]["arrive"], r["stops"][0]["depart"]) == (0, 60)
```

- [ ] **Step 3:** Run `.venv/Scripts/python -m pytest tests/test_make_routes.py`; expect failures because `make_routes` is missing.
- [ ] **Step 4:** Implement `build_route` and the Lua writer (3 decimals, header comment naming the build and "generated, do not edit").
- [ ] **Step 5:** Run again; expect all pass. Run `python tools/make_routes.py`; `Routes.lua` has 12 routes.
- [ ] **Step 6:** Commit "Add route generator and route data".

### Task 2: Schedule maths

**Files:** Create `Dockside/Schedule.lua`, `tests/conftest.py`, `tests/test_schedule.py`

**Interfaces:**
- Produces: `ns.Schedule.Status(route, stopIndex, start, now, loop) -> { docked = bool, seconds = number }`, where `seconds` is time to departure if docked, else time to arrival; `loop` is optional and defaults to `route.loop`.
- Produces: `ns.Schedule.StartFrom(route, stopIndex, arrivedAt) -> start`.
- Produces: `ns.Schedule.NextStop(route, stopIndex) -> stop` and `ns.Schedule.Format(seconds) -> "m:ss"`, rounding down and never below `0:00`.
- `conftest.py` provides `load(*files) -> ns`, which runs addon files in one Lua 5.1 state with a shared `ns`.

- [ ] **Step 1: Write failing tests** using a route with loop 300 and stops 0-60 and 150-210, `start = 1000`:

```python
@pytest.mark.parametrize("now,stop,docked,secs", [
    (1000,1,True,60), (1059,1,True,1), (1060,1,False,240), (1299,1,False,1), (1300,1,True,60),
    (1000,2,False,150), (1150,2,True,60), (1000+300*5000,1,True,60), (999,1,False,1)])
def test_status(now, stop, docked, secs): ...
def test_start_from_second_stop():  assert start_from(2, 1150) == 1000
def test_next_stop_wraps():         assert next_stop(2).name == "First"
def test_format():                  assert [fmt(134.9), fmt(59), fmt(0), fmt(-3)] == ["2:14","0:59","0:00","0:00"]
```

- [ ] **Step 2:** Run; expect failure. **Step 3:** Implement. **Step 4:** Run; expect pass. **Step 5:** Commit "Add schedule maths".

### Task 3: Starting points

**Files:** Create `Dockside/Anchors.lua`, `tests/test_anchors.py`

**Interfaces:**
- Consumes: `ns.ROUTES`, `ns.Schedule.StartFrom`.
- Produces: `ns.Anchors.New(saved) -> store`, where `saved` is one realm's table: `saved[routeId] = { own = {start, observed, loop?}, heard = {start, observed, source} }`.
- Produces: `store:SetOwn(routeId, stopIndex, now)`; `store:SetHeard(routeId, start, observed, source, now) -> bool`, with `source` `"Nauticus"` or `"ForeverTransport"`.
- Produces: `store:Best(routeId, now) -> { start, loop, source, disputed } | nil`, with `source` `"yours"` for own.

Rules:
- `Best` returns own if set, else heard. `disputed` is true when both exist and differ by more than 10 s, measured around the loop (299 and 1 on a 300 s loop differ by 2).
- `SetHeard` refuses unknown routes, sources disallowed by the route's flags, `observed` more than 30 s in the future, and anything not newer than the saved one.
- Heard times expire 7 days after `observed`, or 1 hour on `unverified` routes, because loop errors add up.
- A repeat `SetOwn` always replaces `start`. It also refines `loop` when at least 50 loops have passed and the error is 3 to 60 s: new loop = elapsed / whole loops, only if the change is at most 0.02 s (1.0 s if `unverified`). Under 3 s is click error. A larger change suggests a restart, so keep the loop.
- Entries for unknown routes or with non-number fields are skipped, not deleted.

- [ ] **Step 1: Write failing tests**, one per rule: `test_own_beats_newer_heard`, `test_heard_used_when_no_own`, `test_newer_heard_replaces_older`, `test_older_heard_refused`, `test_disputed_over_10s_only`, `test_disputed_wraps_around_loop`, `test_heard_expires_7_days`, `test_unverified_heard_expires_1_hour`, `test_disallowed_source_refused` (route 5 Nauticus refused, ForeverTransport accepted; route 12 both refused), `test_future_sighting_refused`, `test_second_click_replaces_first`, `test_loop_refined_after_many_loops`, `test_restart_shift_keeps_loop`, `test_bad_saved_data_ignored`. Assert exact `Best` results.
- [ ] **Step 2:** Run; expect failure. **Step 3:** Implement. **Step 4:** Run; expect pass. **Step 5:** Commit "Add starting points".

### Task 4: Messages from other addons

**Files:** Create `Dockside/Messages.lua`, `tests/test_messages.py`; Modify `CREDITS.md`

**Interfaces:**
- Consumes: `ns.ROUTES`, `ns.Schedule.StartFrom`.
- Produces: `ns.Messages.Decode(prefix, text, now) -> list of { routeId, start, observed, source }`, empty for anything invalid. `ns.Messages.Requests() -> { { prefix, text }, ... }`.

Nauticus (`NauticSync`), split on literal spaces only: `KWN4 4 <list> <hash>`.
- List entries are comma-separated `id[:since[:swaps[:boots]]]`; an entry without `since` is a request and yields nothing. `since` is milliseconds.
- Numbers are base 117, least significant digit first. Digits in order: `0-9`, `A-Z` without S, `a-z` without s, ``!"#$&'()*+-./;<=>?@[\]^_`{}~``, then bytes 1-8, 11, 12, 14-31, 127. Maximum 8 characters.
- Hash: `c = 1`; for i = 1, 4, 7... up to the length: `c = (c*8161) % 4294967279 + b(i)*16776193 + b(i+1)*8372226 + b(i+2)*3932164`, where a missing byte counts as `len - i + 256`; result `c % 4294967291`. Refuse a mismatch.
- `start = now - since/1000 + (nauticusOffset or 0)`; `observed = now - since/1000`.

ForeverTransport (`FTrans2`): `A|route|dock|arrival|observed|quality`, decimal, exactly 6 fields. `start = StartFrom(route, dock, arrival)`. Refuse `arrival` more than one loop ahead of `now`.

Both: refuse text over 253 bytes, unknown routes or docks, NaN or infinity, negative ages, and sightings over 7 days old.

`Requests()` returns the Nauticus list of ids with `nauticus = true`, no `since`, with its hash; and `Q|5` for ForeverTransport.

- [ ] **Step 1: Write failing tests**

```python
def test_digits():   assert [dec("0"), dec("9"), dec("A"), dec("\x7f"), dec("01")] == [0, 9, 10, 116, 117]
def test_hash():     assert hash_("1") == 3971965458
def test_nauticus_sighting():      # route 6, 100 s ago
    assert decode_nauticus({6: 100_000}, now=5000) == [(6, 4900, 4900, "Nauticus")]
def test_nauticus_offset():        # route 11
    assert decode_nauticus({11: 100_000}, now=5000)[0].start == pytest.approx(4917.47)
def test_forevertransport_second_dock():
    assert decode("FTrans2", "A|1|2|5000.000|5000.000|3", 5010)[0].start == pytest.approx(5000 - 190.9, abs=0.1)
@pytest.mark.parametrize("prefix,text", [
    ("NauticSync",""), ("NauticSync","KWN4 4 6:1 0"), ("NauticSync","KWN4 3 6:1 0"), ("NauticSync","VER 156"),
    ("FTrans2","A|1|2|nan|5000|3"), ("FTrans2","A|1|2|1e999|5000|3"), ("FTrans2","A|99|1|5000|5000|3"),
    ("FTrans2","A|1|9|5000|5000|3"), ("FTrans2","A|1|1"), ("FTrans2","Q|5"), ("FTrans2","A"*300), ("Other","A|1|1|5000|5000|3")])
def test_bad_messages_give_nothing(prefix, text): assert decode(prefix, text, 5010) == []
def test_requests_round_trip():    # valid hash, ids 1,2,3,4,6,7,8,11,14, no times
```

- [ ] **Step 2:** Run; expect failure. **Step 3:** Implement. **Step 4:** Run; expect pass. **Step 5:** Commit "Read Nauticus and ForeverTransport messages".

### Task 5: Game connection

**Files:** Create `Dockside/Core.lua`, `Dockside/Dockside.toc`, `tests/fake_wow.lua`, `tests/test_core.py`

**Interfaces:**
- Consumes: everything above.
- Produces for `Window.lua`: `ns.GetRows() -> port | nil, rows`, with rows `{ routeId, stopIndex, destination, status | nil, source, disputed, unverified }` sorted by destination; `ns.MarkDocked(routeId, stopIndex)`; `ns.settings` = `DocksideDB.settings` (`alert` default true, `point`); `ns.window` with `:Refresh()`, `:Toggle()`.

Behaviour:
- `ns.Readable(v)`: false for nil, or when `issecretvalue` exists and returns true.
- `ns.Now()`: `GetTime()` plus the largest `GetServerTime() - GetTime()` seen, for sub-second accuracy.
- Position: `UnitPosition("player")` returns x, y, z, map, matching `Loc_0`, `Loc_1` and `ContinentID`. Any unreadable value means no position.
- Port: nearest stop on the same map within 150 yards; rows are every stop of that port. Checked once a second.
- `/dock` toggles the window. Away from a dock it shows the nearest port on this map, until toggled off or you reach a dock. `/dock alert` toggles the alert and prints the new state. `/dock debug` toggles printing each received message's prefix, channel and result.
- Alert: at a port, when a set route crosses 30 s to arrival, print "Dockside: <destination> boat arrives in 30 seconds" and play one sound, once per arrival.
- Messages: register both prefixes and `CHAT_MSG_ADDON`. Check every argument with `Readable`, skip your own name, then `Decode` and `SetHeard`.
- Asking: at a port with an unset route that allows an addon's times, send that addon's request over raid or party, guild, and yell. At most once per 180 s; never in an instance. Wrap sends in `pcall`.
- Saved per realm at `DocksideDB.realms[GetRealmName()]`.

- [ ] **Step 1: Write failing tests** against `fake_wow.lua`, which supplies settable time, position and secret values, and records sends and prints: `test_menethil_lists_both_boats`, `test_no_port_far_away`, `test_nil_or_secret_position_gives_no_port`, `test_mark_docked_sets_countdown`, `test_alert_once_per_arrival`, `test_alert_off`, `test_asks_when_unset_and_waits_180s`, `test_does_not_ask_when_all_set`, `test_does_not_ask_in_instance`, `test_secret_message_ignored`, `test_own_message_ignored`, `test_heard_time_fills_row`, `test_realms_are_separate`, and `test_no_chat_channel_calls` (no addon file contains `JoinChannel`, `JoinTemporaryChannel`, `LeaveChannel` or `SendChatMessage`).
- [ ] **Step 2:** Run; expect failure. **Step 3:** Implement. **Step 4:** Run the whole suite; expect pass. **Step 5:** Commit "Connect Dockside to the game".

### Task 6: Window

**Files:** Create `Dockside/Window.lua`, `README.md`; Test `tests/test_window.py`

**Interfaces:**
- Consumes: `ns.GetRows`, `ns.MarkDocked`, `ns.Schedule.Format`, `ns.settings`.
- Produces: `ns.RowText(row) -> destination, text, sourceText` (no frame calls) and `ns.window`.

Exact text: `arrives in 2:14`; `docked, leaves in 0:38`; `not set`. Unverified routes put `~` before the time (`arrives in ~2:14`). Source: `yours`, `Nauticus`, `ForeverTransport`, with ` ?` added when disputed.

- [ ] **Step 1: Write failing tests** for `RowText` covering each text above, plus loading `Window.lua` under `fake_wow.lua` and calling `Refresh` with 0, 1 and 3 rows.
- [ ] **Step 2:** Run; expect failure.
- [ ] **Step 3:** Implement: port title, one row per boat with a "Docked now" button (tooltip: "Click as the boat docks"), dark backdrop, draggable with position saved, kept on screen, refreshed twice a second only while shown.
- [ ] **Step 4:** Run the whole suite; expect pass.
- [ ] **Step 5:** Write `README.md`: install, use, commands, what `~` and `?` mean, credits. Commit "Add dock window".

### Task 7: In-game check (the author)

- [ ] Copy the `Dockside` folder to the Forever client's `Interface/AddOns`, turn on `/console scriptErrors 1`, and log in.
- [ ] At a dock the window appears; walking away hides it; no Lua errors; General is still `/1`.
- [ ] Click "Docked now" as a boat docks. The next arrival is within 2 s, and still is after a relog.
- [ ] The alert fires once, 30 s before arrival.
- [ ] With `/dock debug` on at a busy dock, note whether any message arrives, and over which channel. This answers whether yell works on Forever.
- [ ] On routes marked `~`, click twice at least two loops apart and note the difference from the countdown.
- [ ] After weekly maintenance, check whether a set route is still right. Record the results in the design's "Known risks".
