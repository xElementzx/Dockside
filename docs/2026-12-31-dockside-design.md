# Dockside: boat and zeppelin timers for WoW: Forever

> **Changed in 0.2.0: no click needed.** Every boat's place on its path is Unix time in
> milliseconds, modulo 2^32, modulo its loop length. So the server clock predicts every boat,
> and a sighting or click replaces the prediction. This supersedes everything below about
> "not set", needing a first observation, and Nauticus loop overrides. Azeroth Tripview found
> the rule. We checked it against one real ride (Rut'theran - Auberdine, 2026-12-31): predicted
> 36.0 s into the path, observed 34.3 s. The counter next starts again on about 10 January
> 2027, when older sightings are dropped. Loop lengths now come from Tripview's measurements,
> because the calculated ones drift by up to about 11 s before the counter wraps, and more on
> routes 11-13.
>
> **Changed in 0.3.0: ride sync, no button.** The "Docked now" button is gone. When you're
> carried at 15-40 yd/s and not on a flight path, your last six positions are matched against
> every boat's path (`Tracks.lua`). If exactly one place fits, that times the boat, and it
> replaces the prediction and anything heard from others. Where you stand on deck can shift
> it by up to about 1.6 s. Clicks saved by older versions are ignored.
>
> **Changed in 0.4.0: the window stays open on board.** Beyond 150 yards of a dock, being carried
> at 15 yd/s or more (not a flight path) counts as on board. The window keeps the dock you left
> until the ride is matched, then lists the boat's stops, next one first. `/dock debug` also
> saves up to 20 minutes of positions in `DocksideDB.trace`.
>
> **Changed in 0.5.0: themes.** `Themes.lua` holds four looks. `forever`, the default, uses the
> game's own `DefaultPanelTemplate`, then `BasicFrameTemplateWithInset`, then a plain dialog
> border if the client has neither. The X button hides the window until the next dock.
>
> **Changed in 0.6.0: route line.** `RouteLine.lua` draws the crossing each boat is on, with our
> own boat and zeppelin art. Its place comes from the same starting point as the countdown, using
> the boat's real speeding up and slowing down. At a dock it waits at the start of its next
> crossing. On board, only the first row has a line.
>
> **Changed in 0.6.2: own menu.** `Menu.lua` draws the right-click menu. The game's shared menus
> aren't used, because an addon using them can get the game's own menu actions blocked.
>
> **Changed in 0.7.0: circuits.** A boat with more than two stops shows its whole circuit, starting
> and ending at the dock you're at. Stops are evenly spaced, whatever each crossing's length.
>
> **Changed in 0.7.2: `/dock` keeps it open.** A window opened with `/dock` stays open until it's
> closed. A closed window comes back at the next dock.
>
> **Changed in 0.8.0: "back in".** After a boat leaves your dock, its time reads "back in" until it
> teleports to the other side or reaches its next stop. If you're moving with it, faster than
> anyone can run, the window switches to "On board" without waiting for the ride to be timed.
>
> **Changed in 0.9.0: a time above each port.** The route line shows when the boat next reaches
> each port, or leaves the one it's at, so the "arrives in" wording and the list of stops on board
> only appear when the route line is off. Where a time came from is a short tag on the right, and
> times from other players show the channel they came over.
>
> **Changed in 0.10.0: sharing.** Dockside users share rides over the hidden prefix `Dockside`.
> `Q1 5,6` asks about boats 5 and 6; `R1 6:start:observed` answers with the server time the loop
> was at 0 and when it was ridden. A ride is shared on reaching the next dock, and answers go to the
> channel that asked, after 1-4 seconds, unless someone else answers first, and at most once a
> minute for each boat. Heard times are never passed on, and nothing is shared in instances.
> The Dalaran zeppelin's loop is now 358.816, from a recorded round trip. Tripview's 358.8131 had
> drifted 26 s early and the calculated 358.8171 11 s late.
> Rides on six routes (4, 5, 6, 8, 13, 14) each gave a loop within about 0.1 ms of a whole
> millisecond, so those loops are now whole. Their boats then all run 0.6-1.1 s ahead of the
> prediction; check whether that stays constant after the counter restarts on 10 January 2027.
>
> **Changed in 0.11.0: the Deeprun Tram.** Its timetable is in `TransportAnimation`: a 143.333 s
> loop that starts with the server's counter. Routes 9 and 10 are the near and far tracks, seen
> from where you walk in, timed by the middle car of three. The window opens within 150 yards of a
> platform, or 60 of the entrance in the city. The tram keeps one speed, up to 47 yd/s. To ride-match
> it you must be within 24 yards of its track, as the two are 50 apart. Its times aren't shared,
> asked for, taken from others or used for the alert. Considered: one row for the next tram only,
> but its track would swap every 72 seconds. A ride on the far track on 2027-01-02
> was timed 0.7 s from the prediction. The near and far names come from the map data.
>
> **Changed in 0.12.0: DaylightUI.** `Daylight.lua` adds a fifth theme, only when DaylightUI is
> loaded, using its public API (major version 1) for the panel, font, colours and close button. It
> takes over the first time DaylightUI is seen; after that your own pick stays. Without DaylightUI
> the earlier theme comes back. Themes can now carry their own text styles and accent (`look`).
> It copies nothing from DaylightUI, whose licence doesn't allow that.

Status: approved by the author, 2026-12-31. "Dockside" is a working name.

## What it's for

Standing at a port, know how long you have before the boat arrives or leaves.
Azeroth Tripview already does this well. This one exists because building it is
part of the fun, so it should stay small enough to understand completely.

## What you see

A small window appears when you get near a dock and hides when you leave.

    Menethil Harbor
      Theramore      arrives in 2:14
      Auberdine      docked, leaves in 0:38

- One line per boat at this dock, named by where it goes next.
- Drag to move it; the position is remembered.
- An optional alert 30 seconds before arrival. On by default.
- Each time shows where it came from: "yours", "Nauticus" or "ForeverTransport".
- A "~" marks routes whose loop time is not confirmed yet (added while planning).
- A route with no starting point yet says "not set" instead of guessing.
- Each line has a small "Docked now" button to set or correct that route.
- `/dock` shows or hides the window anywhere. `/dock alert` toggles the alert.

## What it won't do

- Join or send to any chat channel.
- Put anything on the world map or minimap.
- Share its own times with other players (possible later). It only listens and asks.
- Cover the Deeprun Tram, which is stored in a different table (added in 0.11.0).
- Detect rides automatically (possible later; the button comes first).

## Approaches considered

1. Own engine with loop lengths from Nauticus: small, but some routes are missing.
2. Modify Tripview: quickest, but a larger codebase and GPL-3.0.
3. **Chosen by the author: calculate times from Blizzard's data tables.** Covers every
   route and can be regenerated after a patch. More maths up front.

## How it works

**Before release (a script on the PC).** It reads Blizzard's `TaxiPathNode` table,
exported by wago.tools, works out each route's schedule, and writes `Routes.lua`:
loop length, plus arrival and departure offsets for each dock. The addon ships
only these numbers, not the paths.

The calculation: smooth curves through the path points; top speed 30 yards/s;
acceleration 1 yard/s^2 leaving and approaching docks; dock waits from the table.
The points on either side of a map change only shape the curve. A point flagged as a jump
within one map is different: the boat sails to it first (found while building; it fixed
Undercity - Grom'gol). Mulgore's boat waits 30 s at Zephras, not the table's 60.

**In the game.** Position in the loop = (server time - starting point) mod loop
length. Everything on screen comes from that.

**The starting point.** The tables say how long a loop is, not where a boat is
right now. Each route needs one observed docking, from the "Docked now" button.
It is saved per realm. If you haven't set one, a time heard from another addon is
used instead (next section). Once the author's observations are proven stable, they can ship
as built-in defaults, so that new users don't need the button.

## Listening to other addons

Requested by the author, to fill in routes you haven't seen.

**Nauticus.** It sends hidden addon messages (prefix `NauticSync`) over party, raid,
guild and yell. Each gives a route number and the time since that route's cycle began,
in a compact encoding we decode with our own code. On most routes the cycle begins when the
boat docks at Nauticus's first platform, so it converts directly to our starting point.
Stormwind - Auberdine begins 17.5 s before docking.

Dock-to-dock times, first platform to second, in seconds:

| Route | Calculated | Nauticus |
|---|---|---|
| Orgrimmar - Undercity | 190.9 | 191.1 |
| Orgrimmar - Grom'gol | 138.4 | 138.3 |
| Undercity - Grom'gol | 156.0 | 156.0 |
| Ratchet - Booty Bay | 166.9 | 166.8 |
| Menethil - Theramore | 163.7 | 164.0 |
| Rut'theran - Auberdine | 164.3 | 164.5 |
| Feathermoon - Forgotten Coast | 120.1 | 119.9 |
| Menethil - Southshore | 202.1 | 202.3 |
| Stormwind - Auberdine | 119.8 | 117.6 |
| Dalaran and Mulgore - Zephras Isle | don't agree | don't agree |

**ForeverTransport.** Format learned by reading v1.1.16 with the author's OK. Its license is
All Rights Reserved, so this description is all we build from: no code or data is copied.

- Hidden addon messages, prefix `FTrans2`, over party, raid, guild, yell and whisper.
- Fields are separated by `|`. A sighting is `A`, route, dock, arrival time, time it was
  observed, quality score. Both times are server time in seconds, so an arrival converts
  directly to our starting point.
- A request is `Q` and a data revision number (currently 5). Users answer by hidden whisper
  with sightings they made themselves, never ones they heard from others.
- Route numbers 1 to 14 and dock order are the same as Nauticus's.

**Routes to ignore.** Nauticus route 5 (Menethil - Southshore - Auberdine), because the older
Nauticus uses the same number for the old two-stop route and the messages look identical.
ForeverTransport's route 5 is fine. Both Zephras Isle routes (12, 13) from either addon, until
their timing is checked in the game. The tram (9, 10), which we don't cover.

**Asking.** Listening alone could take a long time to hear anything. When you reach a dock
with a route that isn't set, Dockside sends one hidden request in each addon's format, at most
once every few minutes. Nearby, guild and group players running either addon reply on their own.

**Which time wins.**
- Your own click always wins. A heard time never replaces it.
- Between heard times, the most recent sighting wins.
- If a heard time differs from yours by more than 10 seconds, the line shows a "?".
- Badly formed, impossible or unknown-route messages are ignored. Any player can send
  these messages, so they are never trusted further than that.

**Not used.** Nauticus's realm-wide chat channel. Joining it can take the General slot,
and Forever hides some channel messages from addons.

## Tested so far

Build 1.60.1.71619, loop length in seconds, compared with NauticusClassicResurrected's
measurements:

| Route | Path | Calculated | Measured | Difference |
|---|---|---|---|---|
| Menethil - Theramore | 292 | 329.316 | 329.316 | 0.000 |
| Ratchet - Booty Bay | 241 | 350.822 | 350.823 | -0.001 |
| Orgrimmar - Grom'gol | 285 | 303.466 | 303.467 | -0.001 |
| Orgrimmar - Undercity | 302 | 356.287 | 356.288 | -0.002 |
| Feathermoon - Forgotten Coast | 303 | 317.043 | 317.045 | -0.002 |
| Menethil - Auberdine (old route) | 295 | 295.581 | 295.581 | 0.000 |
| Rut'theran - Auberdine | 293 | 316.102 | 316.254 | -0.152 |
| Undercity - Grom'gol | 301 | 335.298 | 335.298 | 0.000 |
| Menethil - Southshore - Auberdine | 11167 | 486.206 | 486.226 | -0.020 |
| Stormwind - Auberdine | 11616 | 247.071 | 246.5 (rough) | +0.6 |
| Steamwheedle - Powderfuse | 11391 | 271.035 | 271.4 (rough) | -0.4 |
| Dalaran - Zephras Isle | 11398 | 358.817 | 353 (dock announcements); Tripview says 359 | +5.8 |
| Mulgore - Zephras Isle | 11457 | 348.673 | 347 (dock announcements); Tripview agrees | +1.7 |

Path 295 has been replaced by 11167 in Forever. It is listed only as a check.

## Known risks

- **Mismatched routes.** 293, 11457 and 11398 use Nauticus's measured loop length in place
  of the calculated one. The two Zephras routes still need checking in the game. Small errors add up: 2 seconds per loop is about 9 minutes a day.
- **Few people to hear.** Heard times need someone with Nauticus or ForeverTransport
  nearby, or in your guild or group. ForeverTransport users have reported never receiving one.
- **Yell on Forever.** Untested whether addon messages over yell get through.
- **Format changes.** Either addon can change its messages in an update. Dockside then
  ignores them and keeps working from your clicks.
- **Slow drift.** Even 0.001 s per loop is about 0.3 s a day, or 8 s a month. Clicking
  again resets it. Clicks don't adjust the loop length: the review showed that could make it worse.
- **Restarts.** Starting points may not survive a server restart. Check after the
  first weekly maintenance. If they don't, built-in defaults won't work and the
  button remains necessary.
- **Layers.** Copies of a zone might have different boat times. Untested.
- **Patches.** Blizzard can change routes, which means rerunning the script.

## How it gets tested

- Message decoding is also plain Lua, tested with valid, damaged and hostile messages.
- The schedule maths is plain Lua with no game calls, so it runs in tests on the PC,
  including a check against the table above.
- In the game, only the author can test: the window at a dock, the button, the alert, and
  whether times hold after a relog and after maintenance.

## Licensing

Route numbers are computed by our own code. TrinityCore's source was read to learn how
transports move, but no code is copied. Any Nauticus loop length used as an override
is credited (MIT).
