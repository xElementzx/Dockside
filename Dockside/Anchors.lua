-- Where each boat's loop starts: from your ride, else another addon, else the server clock.
-- `saved` is one realm's part of the saved variables. No game calls.
local _, ns = ...

local Anchors = {}
Anchors.__index = Anchors
ns.Anchors = Anchors

local DISPUTE_SECONDS = 10
local FUTURE_SLACK = 30
local HEARD_LIFETIME = 7 * 24 * 60 * 60
local UNVERIFIED_HEARD_LIFETIME = 60 * 60

-- The route flag each addon needs, or true for any route.
local ALLOWED_BY = { Dockside = true, Nauticus = "nauticus", ForeverTransport = "forevertransport" }

local function isNumber(v)
    return type(v) == "number" and v == v and v > -math.huge and v < math.huge
end

local function isValid(entry)
    return type(entry) == "table" and isNumber(entry.start) and isNumber(entry.observed)
end

local function isFresh(route, observed, now)
    return now - observed <= (route.unverified and UNVERIFIED_HEARD_LIFETIME or HEARD_LIFETIME)
end

-- The boats jump when the server's counter starts again, so older sightings are useless.
local function sameCounter(observed, now)
    return ns.Schedule.CounterStart(observed) == ns.Schedule.CounterStart(now)
end

function Anchors.New(saved)
    return setmetatable({ saved = saved }, Anchors)
end

function Anchors:Ride(routeId, now)
    local entry = self.saved[routeId]
    local ride = type(entry) == "table" and entry.ride
    return isValid(ride) and sameCounter(ride.observed, now) and ride or nil
end

function Anchors:Heard(routeId, now)
    local entry = self.saved[routeId]
    local heard = type(entry) == "table" and entry.heard
    if isValid(heard) and ALLOWED_BY[heard.source] and sameCounter(heard.observed, now)
        and isFresh(ns.ROUTES[routeId], heard.observed, now) then
        return heard
    end
end

function Anchors:Entry(routeId)
    if type(self.saved[routeId]) ~= "table" then self.saved[routeId] = {} end
    return self.saved[routeId]
end

function Anchors:SetRide(routeId, start, now)
    if not ns.ROUTES[routeId] then return end
    local entry = self:Entry(routeId)
    entry.ride = { start = start, observed = now }
    entry.own = nil -- a "Docked now" click from before 0.3.0
end

-- `channel` is the chat channel the message came over.
function Anchors:SetHeard(routeId, start, observed, source, now, channel)
    local route = ns.ROUTES[routeId]
    local allowed = ALLOWED_BY[source]
    if not route or route.kind == "tram" or not allowed or not (allowed == true or route[allowed]) then return false end
    if not isNumber(start) or not isNumber(observed) then return false end
    if observed > now + FUTURE_SLACK or not isFresh(route, observed, now) then return false end
    local current = self:Heard(routeId, now)
    if current and observed <= current.observed then return false end
    self:Entry(routeId).heard = { start = start, observed = observed, source = source, channel = channel }
    return true
end

-- How far apart two starting points are, going the short way round the loop.
local function gap(a, b, loop)
    local d = (a - b) % loop
    return math.min(d, loop - d)
end

function Anchors:Best(routeId, now)
    local route = ns.ROUTES[routeId]
    if not route then return nil end
    local ride, heard = self:Ride(routeId, now), self:Heard(routeId, now)
    if ride then
        local disputed = heard ~= nil and gap(ride.start, heard.start, route.loop) > DISPUTE_SECONDS
        return { start = ride.start, loop = route.loop, source = "your ride", disputed = disputed }
    elseif heard then
        return { start = heard.start, loop = route.loop, source = heard.source, channel = heard.channel, disputed = false }
    end
    return {
        start = ns.Schedule.ClockStart(route, now), loop = route.loop,
        source = "server clock", disputed = false, estimated = true,
    }
end
