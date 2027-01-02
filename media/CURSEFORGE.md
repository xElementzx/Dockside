![Dockside](https://raw.githubusercontent.com/xElementzx/Dockside/main/media/header.png)

# Dockside

**Know when your boat comes in.**

Walk up to a dock and a small window shows when each boat or zeppelin arrives or leaves, and roughly where it is right now. It works from the moment you log in, with nothing to click or set up.

Built for **WoW Forever**.

---

## Features

### Countdowns at every dock
- See when each boat **arrives**, or how long until it **leaves** if it's docked.
- **Every port has its own time** above it, so you can see when you'll arrive as well as when the boat gets to you. Your own dock's time is in gold.
- Covers the **Deeprun Tram**, showing which track the next one leaves from.
- Covers **12 boat and zeppelin routes**, including the three-stop Menethil Harbor, Southshore and Auberdine boat.

### Watch your boat sail in
- A little ship or zeppelin **sails along a line** between the two docks, showing about where it is.
- The three-stop boat shows its **whole circuit**, with the stop it's at or heading for lit up.

### Times that correct themselves
- Boats follow the server's clock, so Dockside can **predict them all** without seeing them first. Predictions start with `~`.
- **Ride a boat** and Dockside times it from your position, to within about 2 seconds, and remembers it.
- It can also use times from nearby, guild or group players running **Dockside**, **Nauticus** or **ForeverTransport**.
- Your own rides are **shared with other Dockside users** in your guild, group and nearby, using hidden addon messages. Turn it off with **Share my rides** in the right-click menu.

### Stays out of the way
- Appears when you reach a dock, **stays open while you're on board**, and closes when you walk away.
- An optional **30-second alert** before a boat or zeppelin arrives.
- Four looks: **WoW: Forever, Classic, Tooltip and Minimal**.
- **Matches DaylightUI** automatically if you have it, with your font, accent colour and panels.
- Never joins a chat channel or changes your channel order.

---

## Usage

Drag the window to move it. Right-click it for themes, the route line, the alert and sharing.

| Command | What it does |
|---|---|
| `/dock` | Show or hide the window. Opened this way, it stays open until you close it |
| `/dock theme minimal` | Change the look: `forever`, `classic`, `tooltip` or `minimal`, and `daylight` if you have DaylightUI |
| `/dock alert` | Turn the 30-second alert on or off |

---

## Routes

**Boats**
- Menethil Harbor – Southshore – Auberdine
- Menethil Harbor – Theramore
- Stormwind Harbor – Auberdine
- Rut'theran – Auberdine
- Ratchet – Booty Bay
- Feathermoon – Forgotten Coast
- Powderfuse Port – Steamwheedle Port

**Zeppelins and airships**
- Orgrimmar – Undercity
- Orgrimmar – Grom'gol
- Undercity – Grom'gol
- Zephras Isle – Skywatch Plateau
- Zephras Isle – Dalaran

---

## Known issues

- **Not every route has been checked with a real ride yet.** The checked ones are Menethil Harbor – Southshore – Auberdine, Menethil Harbor – Theramore, Ratchet – Booty Bay, Feathermoon – Forgotten Coast, Zephras Isle – Dalaran, Stormwind Harbor – Auberdine, Rut'theran – Auberdine and Powderfuse Port – Steamwheedle Port. All were within about 3 seconds.
- **Sharing is new.** Rides are sent, but nobody has confirmed receiving one from another Dockside user yet. If you see `[Guild]`, `[Party]` or `[Local]`, let me know.
- **The Zephras Isle – Skywatch Plateau zeppelin could be about 25 seconds out** until you've ridden it once.

---

## Reporting issues

If a boat's time looks wrong, tell me which boat, which dock you were at, and roughly how many seconds early or late it was.

---

## AI disclosure

Dockside was built with the help of AI. The code, tests, route data tooling, this description and the artwork were written with Anthropic's Claude as a coding assistant, working under my direction. I test it in-game myself; the routes I haven't checked yet are listed under Known issues.

---

## Credits

- **Azeroth Tripview** by Cloverdev, for finding that boats follow the server's clock and measuring most of the loop times.
- **NauticusClassic** and **NauticusClassicResurrected**, for route measurements and the message format.
- Route paths come from Blizzard's game data, exported by wago.tools.

---

## Licence

Dockside is free software, licensed under **GPL-3.0-or-later**, except for Blizzard's route data, which belongs to Blizzard Entertainment. Source code: https://github.com/xElementzx/Dockside

Not affiliated with or endorsed by Blizzard Entertainment.
