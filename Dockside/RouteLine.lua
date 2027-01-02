-- The line under a boat's name: where it left, where it's going, and a little
-- boat that sails between them. Above each port is when the boat next gets there. A boat with more than two stops gets its whole
-- circuit, starting and ending at the same dock.
local addonName, ns = ...

local RouteLine = {}
RouteLine.__index = RouteLine
ns.RouteLine = RouteLine

local MEDIA = "Interface\\AddOns\\" .. addonName .. "\\Media\\"
local ART = { boat = MEDIA .. "Boat", zeppelin = MEDIA .. "Zeppelin", tram = MEDIA .. "Tram" }
local BOAT_SIZE = 24
local WATER = -38        -- the line's distance from the top
local FLYING_HEIGHT = 3  -- zeppelins float above the line
local DOCK_WIDTH = 4
local WAKE = { 5, 11, 18 } -- each fleck's distance behind the boat

function RouteLine.New(parent)
    local self = setmetatable({ frame = CreateFrame("Frame", nil, parent), wake = {}, docks = {}, names = {}, times = {} }, RouteLine)
    local frame = self.frame

    local function strip(layer, r, g, b, a)
        local texture = frame:CreateTexture(nil, layer)
        texture:SetColorTexture(r, g, b, a)
        return texture
    end
    self.ahead = strip("BACKGROUND", 0.6, 0.6, 0.6, 0.35)
    self.ahead:SetHeight(2)
    self.ahead:SetPoint("TOPLEFT", 0, WATER)
    self.ahead:SetPoint("TOPRIGHT", 0, WATER)
    self.sailed = strip("BORDER", 1, 0.82, 0, 0.8)
    self.sailed:SetHeight(2)
    self.sailed:SetPoint("TOPLEFT", 0, WATER)
    for i in ipairs(WAKE) do
        self.wake[i] = strip("ARTWORK", 0.8, 0.9, 1, 1)
        self.wake[i]:SetSize(4 - i + 1, 2)
    end
    self.boat = frame:CreateTexture(nil, "OVERLAY")
    self.boat:SetSize(BOAT_SIZE, BOAT_SIZE)
    return self
end

-- The line and dock marks in the theme's own colour.
function RouteLine:ApplyLook(look)
    self.look = look
    local r, g, b = unpack(look.accent)
    self.sailed:SetColorTexture(r, g, b, 0.8)
    for _, dock in ipairs(self.docks) do dock:SetColorTexture(r, g, b, 1) end
end

-- The dock mark and name at each stop.
function RouteLine:PlaceStops(count)
    for i = 1, math.max(count, #self.docks) do
        if not self.docks[i] then
            local dock = self.frame:CreateTexture(nil, "ARTWORK")
            local accent = ns.Themes.look.accent
            dock:SetColorTexture(accent[1], accent[2], accent[3], 1)
            dock:SetSize(DOCK_WIDTH, 6)
            self.docks[i] = dock
            self.names[i] = self.frame:CreateFontString(nil, "OVERLAY")
            self.times[i] = self.frame:CreateFontString(nil, "OVERLAY")
            -- A text needs a font before it has words.
            self.names[i]:SetFontObject(ns.Themes.look.fonts.quiet)
            self.times[i]:SetFontObject(ns.Themes.look.fonts.time)
        end
        local dock, name, time = self.docks[i], self.names[i], self.times[i]
        dock:SetShown(i <= count)
        name:SetShown(i <= count)
        time:SetShown(i <= count)
        name:ClearAllPoints()
        time:ClearAllPoints()
        if i == 1 then
            dock:SetPoint("TOPLEFT", self.frame, "TOPLEFT", 0, WATER + 2)
            name:SetPoint("TOPLEFT", 0, WATER - 5)
            time:SetPoint("TOPLEFT")
        elseif i == count then
            dock:SetPoint("TOPLEFT", self.frame, "TOPLEFT", self.width - DOCK_WIDTH, WATER + 2)
            name:SetPoint("TOPRIGHT", 0, WATER - 5)
            time:SetPoint("TOPRIGHT")
        else
            local middle = BOAT_SIZE / 2 + (i - 1) / (count - 1) * (self.width - BOAT_SIZE)
            dock:SetPoint("TOPLEFT", self.frame, "TOPLEFT", middle - DOCK_WIDTH / 2, WATER + 2)
            name:SetPoint("TOP", self.frame, "TOPLEFT", middle, WATER - 5)
            time:SetPoint("TOP", self.frame, "TOPLEFT", middle, 0)
        end
    end
    self.placedFor, self.placedWidth = count, self.width
end

function RouteLine:SetWidth(width)
    self.width = width
    self.frame:SetSize(width, -WATER + 16)
end

-- Sets the names, and returns how far along the line the boat is, from 0 to 1.
function RouteLine:SetStops(route, first, progress)
    local stops = route.stops
    if #stops == 2 then
        if self.placedFor ~= 2 or self.placedWidth ~= self.width then self:PlaceStops(2) end
        for i, stopIndex in ipairs({ progress.from, progress.to }) do
            self.names[i]:SetText(stops[stopIndex].name)
            self.names[i]:SetFontObject(ns.Themes.look.fonts.quiet)
        end
        return progress.fraction
    end

    local count = #stops + 1
    if self.placedFor ~= count or self.placedWidth ~= self.width then self:PlaceStops(count) end
    local done = (progress.from - first) % #stops -- crossings finished since the first stop
    local lit = progress.docked and done + 1 or done + 2
    for i = 1, count do
        -- Four names only fit without the "Harbor".
        self.names[i]:SetText((stops[(first + i - 2) % #stops + 1].name:gsub(" Harbor$", "")))
        self.names[i]:SetFontObject(i == lit and ns.Themes.look.fonts.time or ns.Themes.look.fonts.quiet)
    end
    return (done + progress.fraction) / #stops
end

-- Writes above each port when the boat next gets there, or leaves if it's there now.
-- Your own dock's time stands out, in gold unless the theme has its own colour.
function RouteLine:SetTimes(route, data, progress, now)
    local circuit = #route.stops > 2
    local prefix = (data.unverified or data.estimated) and "~" or ""
    for i = 1, circuit and #route.stops + 1 or 2 do
        local stopIndex
        if circuit then
            stopIndex = (data.lineFrom + i - 2) % #route.stops + 1
        else
            stopIndex = i == 1 and progress.from or progress.to
        end
        local text
        if progress.docked and progress.from == stopIndex and not (circuit and i > #route.stops) then
            local status = ns.Schedule.Status(route, stopIndex, data.start, now, data.loop)
            text = "leaves " .. prefix .. ns.Schedule.Format(status.seconds)
        elseif circuit and i == 1 then
            text = "" -- the same dock as the last one, which has its time
        else
            text = prefix .. ns.Schedule.Format(ns.Schedule.NextArrival(route, stopIndex, data.start, now, data.loop))
        end
        self.times[i]:SetText(text)
        self.times[i]:SetFontObject(stopIndex == data.stopIndex and ns.Themes.look.fonts.own or ns.Themes.look.fonts.time)
    end
end

-- Moves everything to where the boat in this row is at `now`. A circuit starts at
-- the row's `lineFrom` stop. `clock` only drives the bobbing.
function RouteLine:Update(route, data, now, clock)
    if self.look ~= ns.Themes.look then self:ApplyLook(ns.Themes.look) end
    local progress = ns.Schedule.Progress(route, data.start, now, data.loop)
    local along = self:SetStops(route, data.lineFrom, progress)
    self:SetTimes(route, data, progress, now)
    local x = along * (self.width - BOAT_SIZE)
    local flying, onRails = route.kind == "zeppelin", route.kind == "tram"

    if self.route ~= route then
        self.route = route
        self.boat:SetTexture(ART[route.kind])
    end

    -- At the dock it only rocks a little. The tram doesn't.
    local sway = onRails and 0 or progress.docked and 0.4 or 1
    self.boat:SetPoint("BOTTOMLEFT", self.frame, "TOPLEFT", x,
        WATER - 1 + (flying and FLYING_HEIGHT or 0) + math.sin(clock * 2.2) * sway)
    self.boat:SetRotation(math.sin(clock * 1.7) * 0.07 * sway)

    self.sailed:SetWidth(math.max(0.01, x + BOAT_SIZE / 2))
    self.sailed:SetShown(along > 0)
    for i, behind in ipairs(WAKE) do
        local fleck = self.wake[i]
        fleck:SetShown(not progress.docked and not flying and not onRails and x >= behind)
        fleck:SetPoint("TOPLEFT", self.frame, "TOPLEFT", x - behind + 2, WATER + 3)
        fleck:SetAlpha((0.55 + 0.45 * math.sin(clock * 5 - i * 1.3)) * (1 - i * 0.2))
    end
end
