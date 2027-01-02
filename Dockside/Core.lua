-- Connects Dockside to the game: where you are, messages, the alert and /dock.
local _, ns = ...

local DOCK_RANGE = 150 -- yards
local ENTRANCE_RANGE = 60 -- from the way down to the tram
local ASK_EVERY = 180
local ALERT_AT = 30
local CLOCK_SETTLE_SECONDS = 2
local BOAT_SPEED = 15      -- a boat is always faster than this once it's out of dock range
local OFF_AFTER_TICKS = 5  -- slower than that for this long means you got off
local CLOCK_ERROR = 2       -- seconds the boat's time can be out
local PULLING_OUT = 10      -- yards a second; slower, you could be running along the dock
local MOVING_TOGETHER = 2.5 -- the most yards a second you and the boat can differ by
local LOST_AFTER = 60      -- seconds without a speed, for loading screens
local TRACE_LENGTH = 1200

local ANSWER_ON = { RAID = true, PARTY = true, GUILD = true, YELL = true }

local store
local ride            -- your last few positions
local ridingRoute     -- the boat this ride has already timed
local sharing         -- answers to other Dockside users
local justRode        -- a boat timed by this ride and not shared yet
local ridingSpeed     -- how fast it was going then
local aboard = false  -- being carried at boat speed, away from any dock
local boarded         -- the boat you were seen moving off with, before a ride is timed
local lastPlace       -- your position at the last check
local lastFast        -- when you were last carried that fast
local slowTicks = 0
local nearPort        -- the port you're standing at
local lastPort        -- the port you just left by boat
local shownPort       -- the port in the window; nearPort unless /dock changed it
local shownRoute      -- the boat in the window while you're on it
local override        -- "show" or "hide" after /dock, until you reach or leave a dock
local debugging = false
local listening = {}  -- message prefixes we handle
local askedAt = {}    -- prefix -> when we last asked
local lastSeconds = {} -- boat -> seconds to arrival at the last check

local function say(text)
    print("Dockside: " .. text)
end

-- The game can hand addons "secret" values that error when used, even in a
-- comparison with nil, so secrecy has to be checked first.
function ns.Readable(value)
    if issecretvalue and issecretvalue(value) then return false end
    return value ~= nil
end

-- Server time only comes in whole seconds. The largest gap to GetTime() is seen
-- just after it ticks over, which gives the fraction. A gap smaller by a second
-- or more can't be rounding, so the earlier reading was wrong.
local clockOffset
function ns.Now()
    local offset = GetServerTime() - GetTime()
    if not clockOffset or offset > clockOffset or offset <= clockOffset - 1 then clockOffset = offset end
    return GetTime() + clockOffset
end

local function position()
    if not UnitPosition then return end
    local x, y, _, map = UnitPosition("player")
    if ns.Readable(x) and ns.Readable(y) and ns.Readable(map) then return x, y, map end
end

local function nearestPort(range)
    local x, y, map = position()
    if not x then return end
    local port, best = nil, math.huge
    local function consider(place, stop, limit)
        if place.map ~= map then return end
        local distance = math.sqrt((place.x - x) ^ 2 + (place.y - y) ^ 2)
        if distance < best and (not range or distance <= limit) then port, best = stop.port, distance end
    end
    for _, route in pairs(ns.ROUTES) do
        for _, stop in ipairs(route.stops) do
            consider(stop, stop, range)
            if stop.entrance then consider(stop.entrance, stop, ENTRANCE_RANGE) end
        end
    end
    return port
end

-- Every later stop, so a three-stop boat shows both places it goes.
local function destination(route, stopIndex)
    local names = {}
    for i = 1, #route.stops - 1 do
        names[i] = ns.Schedule.NextStop(route, stopIndex + i - 1).name
    end
    return table.concat(names, ", ") .. (route.track and " (" .. route.track .. ")" or "")
end

local function makeRow(id, stopIndex, name, now)
    local route, best = ns.ROUTES[id], store:Best(id, now)
    return {
        routeId = id, stopIndex = stopIndex, destination = name, start = best.start, loop = best.loop,
        status = ns.Schedule.Status(route, stopIndex, best.start, now, best.loop),
        source = best.source, channel = best.channel, disputed = best.disputed, estimated = best.estimated,
        unverified = route.unverified, lineFrom = stopIndex,
    }
end

local function rowsFor(port)
    local rows, now = {}, ns.Now()
    for id, route in pairs(ns.ROUTES) do
        for stopIndex, stop in ipairs(route.stops) do
            if stop.port == port then
                local row = makeRow(id, stopIndex, destination(route, stopIndex), now)
                row.left = not aboard and ns.Ride.HasLeft(route, stopIndex, row.start, now, row.loop)
                rows[#rows + 1] = row
            end
        end
    end
    table.sort(rows, function(a, b)
        if ns.ROUTES[a.routeId].track and ns.ROUTES[b.routeId].track then return a.routeId < b.routeId end
        return a.destination < b.destination
    end)
    return rows
end

-- Every stop of the boat you're on, the next one first.
local function rowsOnBoard(id)
    local rows, now = {}, ns.Now()
    for stopIndex, stop in ipairs(ns.ROUTES[id].stops) do
        rows[stopIndex] = makeRow(id, stopIndex, stop.name, now)
    end
    table.sort(rows, function(a, b) return a.status.seconds < b.status.seconds end)
    rows[1].lineFrom = 1 -- the same all the way round
    if ns.settings.line then return { rows[1] } end -- its line has every stop's time
    return rows
end

-- The window's title, or nil to hide it, and its rows.
function ns.GetRows()
    if shownRoute then return "On board", rowsOnBoard(shownRoute) end
    if not shownPort then return nil, {} end
    -- /dock away from a dock shows the nearest one. Just after leaving, it's the one you left.
    local away = shownPort ~= nearPort and shownPort ~= lastPort
    local rows = rowsFor(shownPort)
    local nearest = ns.ROUTES[rows[1].routeId].kind == "tram" and "Nearest station: " or "Nearest dock: "
    return (away and nearest or "") .. shownPort, rows
end

local function refreshWindow()
    if ns.window then ns.window:Refresh() end
end

-- `start` is the server time when the boat's loop was at 0.
function ns.SetRide(routeId, start)
    store:SetRide(routeId, start, ns.Now())
    refreshWindow()
end

-- When a boat carries you, your position shows exactly where it is.
local function checkRide()
    local x, y, map = position()
    local onTaxi = UnitOnTaxi("player")
    if not x or (ns.Readable(onTaxi) and onTaxi) then
        ride:Reset()
    else
        ride:Add(ns.Now(), x, y, map)
    end
    if debugging then
        local trace = DocksideDB.trace
        trace[#trace + 1] = { time = ns.Now(), x = x, y = y, map = map }
        if #trace > TRACE_LENGTH then table.remove(trace, 1) end
    end
    local routeId, pathStart, speed = ride:Match()
    if not routeId then return end
    -- Where you stand on deck shifts the time less the faster the boat goes.
    if ridingRoute == routeId and speed < ridingSpeed then return end
    ridingSpeed = speed
    local route = ns.ROUTES[routeId]
    ns.SetRide(routeId, pathStart + route.clockOffset)
    if route.kind ~= "tram" then justRode = routeId end
    ridingRoute = routeId
end

-- Whether a boat is carrying you between docks.
local function updateAboard()
    local now, speed = GetTime(), ride.speed
    if speed and speed >= BOAT_SPEED then
        lastFast, slowTicks = now, 0
        aboard = not nearPort
    elseif speed then
        slowTicks = slowTicks + 1
    end
    local gotOff = slowTicks >= OFF_AFTER_TICKS or not lastFast or now - lastFast > LOST_AFTER
    if nearPort or gotOff then aboard = false end
    if gotOff then ridingRoute = nil end
end

local function apart(x1, y1, x2, y2)
    return math.sqrt((x1 - x2) ^ 2 + (y1 - y2) ^ 2)
end

-- Whether you're moving along with this boat, or would be if its time is a little out.
local function movingWith(route, place)
    local gap = lastPlace and place.time - lastPlace.time or 0
    if gap <= 0 or gap > 2.5 or lastPlace.map ~= place.map then return false end
    local onIt = boarded == route.id
    if not onIt and apart(place.x, place.y, lastPlace.x, lastPlace.y) / gap < PULLING_OUT then return false end

    local best = store:Best(route.id, place.time)
    for shift = -CLOCK_ERROR, CLOCK_ERROR, 0.5 do
        local x, y, map = ns.Ride.Where(route, best.start + shift, place.time, best.loop)
        local x0, y0, map0 = ns.Ride.Where(route, best.start + shift, lastPlace.time, best.loop)
        if map == place.map and map0 == map and apart(x, y, place.x, place.y) <= ns.Ride.OnDeck(route)
            and (onIt or apart(x - x0, y - y0, place.x - lastPlace.x, place.y - lastPlace.y) / gap <= MOVING_TOGETHER) then
            return true
        end
    end
    return false
end

-- Finds the boat you're leaving a dock on. Your ride can only be timed once it's faster.
local function updateBoarded()
    local x, y, map = position()
    local place = x and { x = x, y = y, map = map, time = ns.Now() }
    local port, found = nearPort or lastPort, nil
    if place and port then
        for id, route in pairs(ns.ROUTES) do
            for stopIndex, stop in ipairs(route.stops) do
                local best = store:Best(id, place.time)
                if stop.port == port and ns.Ride.HasLeft(route, stopIndex, best.start, place.time, best.loop)
                    and movingWith(route, place) then
                    found = id
                end
            end
        end
    end
    boarded, lastPlace = found, place
end

local function updateView()
    local port, wasAboard = nearestPort(DOCK_RANGE), aboard
    local moved = port ~= nearPort
    nearPort = port
    updateAboard()
    if moved then lastSeconds = {} end
    -- Opened with /dock, the window stays until it's closed. Closed, it stays hidden until
    -- you reach a dock, or leave one or a boat other than by boat.
    if override == "hide" and ((moved and (port or not aboard)) or (wasAboard and not aboard)) then
        override = nil
    end
    lastPort = port or (aboard and lastPort) or nil

    updateBoarded()

    shownPort, shownRoute = nil, nil
    if override == "hide" then return end
    if boarded then
        shownRoute = boarded
    elseif nearPort then
        shownPort = nearPort
    elseif aboard and ridingRoute then
        shownRoute = ridingRoute
    else
        shownPort = lastPort or (override == "show" and nearestPort()) or nil
    end
end

-- Everyone who might be running Dockside or the others: your group, guild and people nearby.
local function channelsToUse()
    local channels = {}
    if IsInRaid() then
        channels[1] = "RAID"
    elseif IsInGroup() then
        channels[1] = "PARTY"
    end
    if IsInGuild() then channels[#channels + 1] = "GUILD" end
    channels[#channels + 1] = "YELL"
    return channels
end

local sentRides = {} -- rides we've sent, to know them if they come back

local function send(prefix, text, channel)
    pcall(C_ChatInfo.SendAddonMessage, prefix, text, channel)
end

-- Tells a channel about boats you've ridden yourself, never ones you heard about.
local function shareRides(channel, routeIds)
    local rides, now = {}, ns.Now()
    for _, routeId in ipairs(routeIds) do
        local r = store:Ride(routeId, now)
        if r then rides[#rides + 1] = { routeId = routeId, start = r.start, observed = r.observed } end
    end
    if #rides > 0 then
        local text = ns.Messages.Share(rides)
        sentRides[text] = true
        send("Dockside", text, channel)
    end
end

local function shareTimes()
    local due = sharing:Due(GetTime())
    if not ns.settings.share or IsInInstance() then return end
    for channel, routeIds in pairs(due) do shareRides(channel, routeIds) end
    if justRode and nearPort then
        for _, channel in ipairs(channelsToUse()) do
            shareRides(channel, { justRode })
            sharing:Answered(channel, justRode, GetTime())
        end
        justRode = nil
    end
end

local function askForSightings(rows)
    if IsInInstance() then return end
    local now = GetTime()
    for _, request in ipairs(ns.Messages.Requests()) do
        local wanted = {}
        for _, row in ipairs(rows) do
            local route = ns.ROUTES[row.routeId]
            -- The tram always keeps to the server clock, so there's nothing to ask.
            if row.estimated and route.kind ~= "tram" and (not request.flag or route[request.flag]) then
                wanted[#wanted + 1] = row.routeId
            end
        end
        table.sort(wanted)
        local last = askedAt[request.prefix]
        if #wanted > 0 and (not last or now - last >= ASK_EVERY) then
            askedAt[request.prefix] = now
            local text = request.build and request.build(wanted) or request.text
            for _, channel in ipairs(channelsToUse()) do send(request.prefix, text, channel) end
        end
    end
end

local function checkAlerts(rows)
    for _, row in ipairs(rows) do
        -- On an unconfirmed route the estimate can be too far off for a 30-second warning.
        local rough = row.estimated and row.unverified
        -- A tram comes every minute or so, too often to warn about.
        if ns.ROUTES[row.routeId].kind == "tram" then rough = true end
        local seconds = not rough and not row.status.docked and row.status.seconds or nil
        local key = row.routeId .. ":" .. row.stopIndex
        local before = lastSeconds[key]
        if ns.settings.alert and seconds and before and before > ALERT_AT and seconds <= ALERT_AT then
            say(row.destination .. " boat arrives in " .. (row.estimated and "about " or "") .. "30 seconds")
            PlaySound(SOUNDKIT.ALARM_CLOCK_WARNING_3 or 12889)
        end
        lastSeconds[key] = seconds
    end
end

local function tick()
    checkRide()
    updateView()
    if nearPort then
        local rows = rowsFor(nearPort)
        askForSightings(rows)
        checkAlerts(rows)
    end
    shareTimes()
    refreshWindow()
end

local function onAddonMessage(prefix, text, channel, sender)
    if not (ns.Readable(prefix) and ns.Readable(text) and ns.Readable(channel) and ns.Readable(sender)) then return end
    if not listening[prefix] or sender:match("^[^-]+") == UnitName("player") then return end
    -- The guild channel can send our own messages back under a name that doesn't match.
    if prefix == "Dockside" and sentRides[text] then return end
    local now = ns.Now()
    local sightings, used = ns.Messages.Decode(prefix, text, now), 0
    for _, s in ipairs(sightings) do
        if store:SetHeard(s.routeId, s.start, s.observed, s.source, now, channel) then used = used + 1 end
        if prefix == "Dockside" then sharing:Answered(channel, s.routeId, GetTime()) end
    end
    -- A whisper or say has no channel to answer on.
    if ANSWER_ON[channel] and ns.settings.share then
        sharing:Asked(channel, ns.Messages.Wanted(prefix, text), GetTime())
    end
    if debugging then
        say(("%s from %s over %s: %d sightings, %d used"):format(prefix, sender, channel, #sightings, used))
    end
    if used > 0 then refreshWindow() end
end

-- Hides the window until you reach the next dock.
function ns.Close()
    override = "hide"
    updateView()
    refreshWindow()
end

function ns.SetTheme(name)
    ns.settings.theme = name
    refreshWindow()
end

function ns.ListThemes()
    local names = table.concat(ns.Themes.order, ", "):gsub(", (%a+)$", " and %1")
    say("themes are " .. names .. ". Type /dock theme and a name.")
end

function ns.ToggleAlert()
    ns.settings.alert = not ns.settings.alert
    say("alert " .. (ns.settings.alert and "on" or "off"))
end

function ns.ToggleShare()
    ns.settings.share = not ns.settings.share
end

function ns.ToggleLine()
    ns.settings.line = not ns.settings.line
    refreshWindow()
end

local function onSlash(text)
    text = text:lower():match("^%s*(.-)%s*$")
    if text == "alert" then
        ns.ToggleAlert()
    elseif text:match("^theme") then
        local name = text:match("^theme%s+(%a+)$")
        if ns.Themes.Find(name) then ns.SetTheme(name) else ns.ListThemes() end
    elseif text == "debug" then
        debugging = not debugging
        if debugging then DocksideDB.trace = {} end
        say("debug " .. (debugging and "on" or "off"))
    elseif text == "" then
        override = (shownPort or shownRoute) and "hide" or "show"
        updateView()
        if override == "show" and not shownPort and not shownRoute then
            override = nil
            say("no dock on this map")
        end
        refreshWindow()
    else
        say("/dock shows or hides the window. /dock theme changes how it looks. /dock alert turns the alert on or off.")
    end
end

local function subtable(parent, key)
    if type(parent[key]) ~= "table" then parent[key] = {} end
    return parent[key]
end

local function login(frame)
    if type(DocksideDB) ~= "table" then DocksideDB = {} end
    ns.settings = subtable(DocksideDB, "settings")
    if type(ns.settings.alert) ~= "boolean" then ns.settings.alert = true end
    if type(ns.settings.line) ~= "boolean" then ns.settings.line = true end
    if type(ns.settings.share) ~= "boolean" then ns.settings.share = true end
    if ns.Themes and not ns.Themes.Find(ns.settings.theme) then ns.settings.theme = ns.Themes.default end
    store = ns.Anchors.New(subtable(subtable(DocksideDB, "realms"), GetRealmName()))

    ride, sharing = ns.Ride.New(), ns.Share.New()
    for _, request in ipairs(ns.Messages.Requests()) do
        C_ChatInfo.RegisterAddonMessagePrefix(request.prefix)
        listening[request.prefix] = true
    end
    frame:RegisterEvent("CHAT_MSG_ADDON")

    SLASH_DOCKSIDE1 = "/dock"
    SlashCmdList.DOCKSIDE = onSlash

    local settleUntil = GetTime() + CLOCK_SETTLE_SECONDS
    frame:SetScript("OnUpdate", function(self)
        ns.Now()
        if GetTime() > settleUntil then self:SetScript("OnUpdate", nil) end
    end)
    C_Timer.NewTicker(1, tick)
end

local events = CreateFrame("Frame")
events:RegisterEvent("PLAYER_LOGIN")
events:SetScript("OnEvent", function(self, event, ...)
    if event == "PLAYER_LOGIN" then
        login(self)
    elseif event == "CHAT_MSG_ADDON" then
        onAddonMessage(...)
    end
end)
