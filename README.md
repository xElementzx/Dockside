![Dockside](media/header.png)

# Dockside

Boat, zeppelin and Deeprun Tram countdowns for World of Warcraft: Forever. Walk up to a dock and a
small window shows when each boat arrives or leaves.

## Install

Download the zip from the [latest release](https://github.com/xElementzx/Dockside/releases/latest)
and unzip it. Copy the `Dockside` folder into the Forever client's `Interface/AddOns` folder, then
type `/reload`, or start the game if it isn't running.

## Use

The window stays open while you're on a boat, showing when you reach each stop.

Under each boat's time, a little ship sails along a line from where it left to where it's
going, showing roughly where it is now. Above each port is
when the boat next gets there, with your own dock's time in gold. The three-stop boat (Menethil Harbor, Southshore,
Auberdine) shows its whole circuit, with the stop it's at or heading for lit up.

In the Deeprun Tram's stations, and by the way down to them in Ironforge and Stormwind, it shows
both tracks. The **near track** is the one closest to where you walk in. Tram times come from the
server clock or your own ride, are never shared, and don't set off the alert.

Drag the window to move it. Its **X** hides it until the next dock. Right-click it to pick a
theme, or to turn the route line, the alert or sharing on or off.

If you use [DaylightUI](https://www.curseforge.com/wow/addons/daylightui), Dockside switches to a
**Daylight** theme by itself, with your Daylight font, accent colour and panels. You can still pick another theme.

It works as soon as you log in. Every boat follows the server's clock, so Dockside can
predict them all. Predictions start with `~` and are usually within a few seconds, or
possibly about 25 on the Zephras Isle to Skywatch Plateau zeppelin, which hasn't been checked yet.

An actual sighting replaces the prediction. Ride a boat and Dockside times it from your
position, to within about 2 seconds, and remembers it for that realm. If another player with Dockside, Nauticus or ForeverTransport is nearby, or in your guild
or group, Dockside may get a time from them. Your own ride always wins.

Dockside also shares your rides with other Dockside users in your guild and group and nearby, in
hidden messages: when you reach the next dock, and when someone asks. It sends which boat you rode
and when, and never passes on times it got from others. Right-click the window and untick
**Share my rides** to stop.

| You see | It means |
|---|---|
| `[Server]` | predicted from the server's clock |
| `[You]` | timed from your own ride |
| `[Guild]`, `[Party]`, `[Raid]`, `[Local]` | sent by a guild member, your group or someone nearby |
| `[Player]` | whispered by another player's addon |
| `~2:14` | a prediction, or a route whose loop time isn't confirmed yet |
| `?` | another player's time differs from yours by more than 10 seconds |

| Command | What it does |
|---|---|
| `/dock` | show or hide the window; away from a dock it shows the nearest one. Opened this way, it stays open until you close it. Closed, it comes back at the next dock |
| `/dock theme minimal` | change the look: `forever`, `classic`, `tooltip` or `minimal`, and `daylight` if you have DaylightUI |
| `/dock alert` | turn the 30-second arrival alert on or off |
| `/dock debug` | print sightings received from other players, and record your positions for fixing ride problems |

Dockside never joins a chat channel or changes your channel order.

## Develop

    python -m venv .venv
    .venv/Scripts/python -m pip install -r requirements-dev.txt
    .venv/Scripts/python -m pytest

`Dockside/Routes.lua` and `Dockside/Tracks.lua` are generated. After a game patch, find the build
number on wago.tools, set `BUILD` in `tools/make_routes.py`, and run
`python tools/make_routes.py --fetch BUILD`.

The pictures in `Dockside/Media` are drawn by `python tools/make_art.py`.

Each change gets its own branch and pull request, which runs the tests. To release, raise the
version in `Dockside/Dockside.toc`, then tag that commit on `main` with the same version, such as
`v1.2.0`. GitHub builds the zip and publishes the release.

## Licence

GPL-3.0-or-later, see [LICENSE](LICENSE), except for two things:

- **Blizzard's route data.** `tools/data/nodes.csv`, and the paths, positions and place names made
  from it in `Dockside/Routes.lua` and `Dockside/Tracks.lua`, belong to Blizzard Entertainment.
  They aren't ours to license.
- **Nauticus's message format.** The number alphabet and checksum in `Dockside/Messages.lua` come
  from Nauticus, under the MIT licence in [CREDITS.md](CREDITS.md).

Dockside is not affiliated with or endorsed by Blizzard Entertainment.
