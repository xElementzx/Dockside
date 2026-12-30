-- Where each boat's loop starts, from your clicks or from other addons.
-- `saved` is one realm's part of the saved variables. No game calls.
local _, ns = ...

local Anchors = {}
Anchors.__index = Anchors
ns.Anchors = Anchors

local DISPUTE_SECONDS = 10
local FUTURE_SLACK = 30
local HEARD_LIFETIME = 7 * 24 * 60 * 60
local UNVERIFIED_HEARD_LIFETIME = 60 * 60

local REFINE_MIN_LOOPS = 50
local REFINE_MIN_ERROR = 3 -- anything smaller is click error
local REFINE_MAX_ERROR = 60
local REFINE_MAX_CHANGE = 0.02 -- a bigger change means the server restarted
local REFINE_MAX_CHANGE_UNVERIFIED = 1

local ALLOWED_BY = { Nauticus = "nauticus", ForeverTransport = "forevertransport" }

local function isNumber(v)
    return type(v) == "number" and v == v and v > -math.huge and v < math.huge
end

local function isValid(entry)
    return type(entry) == "table" and isNumber(entry.start) and isNumber(entry.observed)
end

local function isFresh(route, observed, now)
    return now - observed <= (route.unverified and UNVERIFIED_HEARD_LIFETIME or HEARD_LIFETIME)
end

function Anchors.New(saved)
    return setmetatable({ saved = saved }, Anchors)
end

function Anchors:Own(routeId)
    local entry = self.saved[routeId]
    local own = type(entry) == "table" and entry.own
    return isValid(own) and own or nil
end

function Anchors:Heard(routeId, now)
    local entry = self.saved[routeId]
    local heard = type(entry) == "table" and entry.heard
    if isValid(heard) and ALLOWED_BY[heard.source] and isFresh(ns.ROUTES[routeId], heard.observed, now) then
        return heard
    end
end

function Anchors:Entry(routeId)
    if type(self.saved[routeId]) ~= "table" then self.saved[routeId] = {} end
    return self.saved[routeId]
end

local function ownLoop(route, own)
    return own and isNumber(own.loop) and own.loop > 0 and own.loop or route.loop
end

local function refineLoop(route, previous, start)
    local loop = ownLoop(route, previous)
    if not previous then return loop end
    local elapsed = start - previous.start
    local loops = math.floor(elapsed / loop + 0.5)
    local err = math.abs(elapsed - loops * loop)
    if loops < REFINE_MIN_LOOPS or err < REFINE_MIN_ERROR or err > REFINE_MAX_ERROR then return loop end
    local refined = elapsed / loops
    local limit = route.unverified and REFINE_MAX_CHANGE_UNVERIFIED or REFINE_MAX_CHANGE
    return math.abs(refined - loop) <= limit and refined or loop
end

function Anchors:SetOwn(routeId, stopIndex, now)
    local route = ns.ROUTES[routeId]
    if not route then return end
    local start = ns.Schedule.StartFrom(route, stopIndex, now)
    local loop = refineLoop(route, self:Own(routeId), start)
    self:Entry(routeId).own = { start = start, observed = now, loop = loop ~= route.loop and loop or nil }
end

function Anchors:SetHeard(routeId, start, observed, source, now)
    local route = ns.ROUTES[routeId]
    if not route or not ALLOWED_BY[source] or not route[ALLOWED_BY[source]] then return false end
    if not isNumber(start) or not isNumber(observed) then return false end
    if observed > now + FUTURE_SLACK or not isFresh(route, observed, now) then return false end
    local current = self:Heard(routeId, now)
    if current and observed <= current.observed then return false end
    self:Entry(routeId).heard = { start = start, observed = observed, source = source }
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
    local own, heard = self:Own(routeId), self:Heard(routeId, now)
    if own then
        local loop = ownLoop(route, own)
        local disputed = heard ~= nil and gap(own.start, heard.start, loop) > DISPUTE_SECONDS
        return { start = own.start, loop = loop, source = "yours", disputed = disputed }
    elseif heard then
        return { start = heard.start, loop = route.loop, source = heard.source, disputed = false }
    end
end
