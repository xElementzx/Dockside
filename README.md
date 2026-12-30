# Dockside

Boat and zeppelin countdowns for World of Warcraft: Forever. Walk up to a dock and a
small window shows when each boat arrives or leaves.

## Install

Copy the `Dockside` folder into the Forever client's `Interface/AddOns` folder, then
restart the game. (`/reload` is enough for later updates, but not for a new addon.)

## Use

The first time you use a route it may say "not set". Click **Docked now** as the boat
docks. That sets the route at every dock it visits, and it's remembered for that realm.

If another player with Nauticus or ForeverTransport is nearby, or in your guild or group,
Dockside may get a time from them first. Your own click always wins.

| You see | It means |
|---|---|
| `yours`, `Nauticus`, `ForeverTransport` | where the time came from |
| `~2:14` | this route's loop time isn't confirmed yet, so it may drift |
| `?` | another player's time differs from yours by more than 10 seconds |

| Command | What it does |
|---|---|
| `/dock` | show or hide the window; away from a dock it shows the nearest one |
| `/dock alert` | turn the 30-second arrival alert on or off |
| `/dock debug` | print sightings received from other players |

Dockside never joins a chat channel or changes your channel order.

## Develop

    python -m venv .venv
    .venv/Scripts/python -m pip install -r requirements-dev.txt
    .venv/Scripts/python -m pytest

`Dockside/Routes.lua` is generated. After a game patch, find the build number on wago.tools,
set `BUILD` in `tools/make_routes.py`, and run `python tools/make_routes.py --fetch BUILD`.

See [CREDITS.md](CREDITS.md).
