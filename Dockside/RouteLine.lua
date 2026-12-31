-- The line under a boat's times: where it left, where it's going, and a little
-- boat that sails between them.
local addonName, ns = ...

local RouteLine = {}
RouteLine.__index = RouteLine
ns.RouteLine = RouteLine

local MEDIA = "Interface\\AddOns\\" .. addonName .. "\\Media\\"
local ART = { boat = MEDIA .. "Boat", zeppelin = MEDIA .. "Zeppelin" }
local BOAT_SIZE = 24
local WATER = -24        -- the line's distance from the top
local FLYING_HEIGHT = 3  -- zeppelins float above the line
local WAKE = { 5, 11, 18 } -- each fleck's distance behind the boat

function RouteLine.New(parent)
    local self = setmetatable({ frame = CreateFrame("Frame", nil, parent), wake = {} }, RouteLine)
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
    for _, side in ipairs({ "TOPLEFT", "TOPRIGHT" }) do
        local dock = strip("ARTWORK", 1, 0.82, 0, 1)
        dock:SetSize(4, 6)
        dock:SetPoint(side, 0, WATER + 2)
    end
    for i in ipairs(WAKE) do
        self.wake[i] = strip("ARTWORK", 0.8, 0.9, 1, 1)
        self.wake[i]:SetSize(4 - i + 1, 2)
    end
    self.boat = frame:CreateTexture(nil, "OVERLAY")
    self.boat:SetSize(BOAT_SIZE, BOAT_SIZE)

    self.from_ = frame:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
    self.from_:SetPoint("TOPLEFT", 0, WATER - 5)
    self.to = frame:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
    self.to:SetPoint("TOPRIGHT", 0, WATER - 5)
    return self
end

function RouteLine:SetWidth(width)
    self.width = width
    self.frame:SetSize(width, -WATER + 16)
end

-- Moves everything to where the boat is at `now`. `clock` only drives the bobbing.
function RouteLine:Update(route, start, now, loop, clock)
    local progress = ns.Schedule.Progress(route, start, now, loop)
    local x = progress.fraction * (self.width - BOAT_SIZE)
    local flying = route.kind == "zeppelin"

    if self.route ~= route then
        self.route = route
        self.boat:SetTexture(ART[route.kind])
    end
    self.from_:SetText(route.stops[progress.from].name)
    self.to:SetText(route.stops[progress.to].name)

    -- At the dock it only rocks a little.
    local sway = progress.docked and 0.4 or 1
    self.boat:SetPoint("BOTTOMLEFT", self.frame, "TOPLEFT", x,
        WATER - 1 + (flying and FLYING_HEIGHT or 0) + math.sin(clock * 2.2) * sway)
    self.boat:SetRotation(math.sin(clock * 1.7) * 0.07 * sway)

    self.sailed:SetWidth(math.max(0.01, x + BOAT_SIZE / 2))
    self.sailed:SetShown(not progress.docked)
    for i, behind in ipairs(WAKE) do
        local fleck = self.wake[i]
        fleck:SetShown(not progress.docked and not flying and x >= behind)
        fleck:SetPoint("TOPLEFT", self.frame, "TOPLEFT", x - behind + 2, WATER + 3)
        fleck:SetAlpha((0.55 + 0.45 * math.sin(clock * 5 - i * 1.3)) * (1 - i * 0.2))
    end
end
