-- Connects Dockside to the game: where you are, messages, the alert and /dock.
local _, ns = ...

local DOCK_RANGE = 150 -- yards
local ASK_EVERY = 180
local ALERT_AT = 30
local CLOCK_SETTLE_SECONDS = 2

local store
local ride            -- your last few positions
local ridingRoute     -- the boat this ride has already timed
local nearPort        -- the port you're standing at
local shownPort       -- the port in the window; nearPort unless /dock changed it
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
    local port, best = nil, range and range * range or math.huge
    for _, route in pairs(ns.ROUTES) do
        for _, stop in ipairs(route.stops) do
            local dx, dy = stop.x - x, stop.y - y
            local distance = dx * dx + dy * dy
            if stop.map == map and distance <= best then port, best = stop.port, distance end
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
    return table.concat(names, ", ")
end

local function rowsFor(port)
    local rows, now = {}, ns.Now()
    for id, route in pairs(ns.ROUTES) do
        for stopIndex, stop in ipairs(route.stops) do
            if stop.port == port then
                local best = store:Best(id, now)
                rows[#rows + 1] = {
                    routeId = id, stopIndex = stopIndex, destination = destination(route, stopIndex),
                    status = ns.Schedule.Status(route, stopIndex, best.start, now, best.loop),
                    source = best.source, disputed = best.disputed, estimated = best.estimated,
                    unverified = route.unverified,
                }
            end
        end
    end
    table.sort(rows, function(a, b) return a.destination < b.destination end)
    return rows
end

-- The port to show, or nil to hide the window, and its boats.
function ns.GetRows()
    if not shownPort then return nil, {} end
    return shownPort, rowsFor(shownPort)
end

local function refreshWindow()
    if ns.window then ns.window:Refresh() end
end

-- `start` is the server time when the boat's loop was at 0.
function ns.SetRide(routeId, start)
    store:SetRide(routeId, start, ns.Now())
    refreshWindow()
end

local function routeName(route)
    local names = {}
    for i, stop in ipairs(route.stops) do names[i] = stop.name end
    return table.concat(names, " - ")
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
    local routeId, pathStart = ride:Match()
    if not routeId then
        if #ride.samples < 2 then ridingRoute = nil end
        return
    end
    local route = ns.ROUTES[routeId]
    ns.SetRide(routeId, pathStart + route.clockOffset)
    if ridingRoute ~= routeId then
        ridingRoute = routeId
        say("timed the " .. routeName(route) .. " boat from your ride")
    end
end

local function updatePort()
    local port = nearestPort(DOCK_RANGE)
    if port ~= nearPort then
        nearPort, override, lastSeconds = port, nil, {}
    end
    if override == "hide" then
        shownPort = nil
    elseif override == "show" then
        shownPort = nearPort or nearestPort()
    else
        shownPort = nearPort
    end
end

local function send(request)
    local channels = {}
    if IsInRaid() then
        channels[1] = "RAID"
    elseif IsInGroup() then
        channels[1] = "PARTY"
    end
    if IsInGuild() then channels[#channels + 1] = "GUILD" end
    channels[#channels + 1] = "YELL"
    for _, channel in ipairs(channels) do
        pcall(C_ChatInfo.SendAddonMessage, request.prefix, request.text, channel)
    end
end

local function askForSightings(rows)
    if IsInInstance() then return end
    local now = GetTime()
    for _, request in ipairs(ns.Messages.Requests()) do
        local wanted = false
        for _, row in ipairs(rows) do
            if row.estimated and ns.ROUTES[row.routeId][request.flag] then wanted = true end
        end
        local last = askedAt[request.prefix]
        if wanted and (not last or now - last >= ASK_EVERY) then
            askedAt[request.prefix] = now
            send(request)
        end
    end
end

local function checkAlerts(rows)
    for _, row in ipairs(rows) do
        -- On an unconfirmed route the estimate can be too far off for a 30-second warning.
        local rough = row.estimated and row.unverified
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
    updatePort()
    if nearPort then
        local rows = rowsFor(nearPort)
        askForSightings(rows)
        checkAlerts(rows)
    end
    refreshWindow()
end

local function onAddonMessage(prefix, text, channel, sender)
    if not (ns.Readable(prefix) and ns.Readable(text) and ns.Readable(channel) and ns.Readable(sender)) then return end
    if not listening[prefix] or sender:match("^[^-]+") == UnitName("player") then return end
    local now = ns.Now()
    local sightings, used = ns.Messages.Decode(prefix, text, now), 0
    for _, s in ipairs(sightings) do
        if store:SetHeard(s.routeId, s.start, s.observed, s.source, now) then used = used + 1 end
    end
    if debugging then
        say(("%s from %s over %s: %d sightings, %d used"):format(prefix, sender, channel, #sightings, used))
    end
    if used > 0 then refreshWindow() end
end

local function onSlash(text)
    text = text:lower():match("^%s*(.-)%s*$")
    if text == "alert" then
        ns.settings.alert = not ns.settings.alert
        say("alert " .. (ns.settings.alert and "on" or "off"))
    elseif text == "debug" then
        debugging = not debugging
        say("debug " .. (debugging and "on" or "off"))
    elseif text == "" then
        override = shownPort and "hide" or "show"
        updatePort()
        if override == "show" and not shownPort then
            override = nil
            say("no dock on this map")
        end
        refreshWindow()
    else
        say("/dock shows or hides the window. /dock alert turns the alert on or off.")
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
    store = ns.Anchors.New(subtable(subtable(DocksideDB, "realms"), GetRealmName()))

    ride = ns.Ride.New()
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
