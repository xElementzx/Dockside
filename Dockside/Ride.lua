-- Works out which boat is carrying you, and where it is on its path, from your
-- last few positions. No game calls.
local _, ns = ...

local Ride = {}
Ride.__index = Ride
ns.Ride = Ride

local SAMPLES = 6
local MAX_GAP = 2.5      -- seconds between samples
local MIN_SPEED = 15     -- yards a second; the fastest mounts do about 14
local MAX_SPEED = 70     -- faster is a teleport; the tram does 47, and readings can be a quarter high
local ON_DECK = { boat = 40, zeppelin = 40, tram = 24 } -- yards from its centre; the tracks are 50 apart
local SAME_PLACE = 5     -- seconds between fits that are really the same one
local STEP = 0.25

function Ride.New()
    return setmetatable({ samples = {}, speed = nil }, Ride)
end

function Ride:Reset()
    self.samples, self.speed = {}, nil
end

-- Adds a position. Anything but being carried at boat speed starts again. `speed` is
-- nil when it can't be known: the first position, or after a teleport or loading screen.
function Ride:Add(time, x, y, map)
    local samples = self.samples
    local last = samples[#samples]
    self.speed = nil
    if last then
        local gap = time - last.time
        local speed = gap > 0 and math.sqrt((x - last.x) ^ 2 + (y - last.y) ^ 2) / gap or 0
        local known = map == last.map and gap <= MAX_GAP and speed <= MAX_SPEED
        self.speed = known and speed or nil
        if not known or speed < MIN_SPEED then
            samples = {}
            self.samples = samples
        end
    end
    samples[#samples + 1] = { time = time, x = x, y = y, map = map }
    if #samples > SAMPLES then table.remove(samples, 1) end
end

local function positionAt(piece, time)
    local at = time - piece.from + 1
    local i = math.floor(at)
    if i < 1 or i >= #piece.x then return end
    local f = at - i
    return piece.x[i] + (piece.x[i + 1] - piece.x[i]) * f, piece.y[i] + (piece.y[i + 1] - piece.y[i]) * f
end

local function pathTime(route, start, now, loop)
    return (now - start + route.clockOffset) % (loop or route.loop)
end

-- The piece of its path the boat is on; it teleports from one to the next.
local function pieceAt(route, time)
    local track = ns.TRACKS[route.id]
    for i = #track, 1, -1 do
        if time >= track[i].from then return track[i] end
    end
end

-- How far from the boat's centre you can be and still be on it.
function Ride.OnDeck(route)
    return ON_DECK[route.kind]
end

-- Where the boat is, or nil in the moment it teleports.
function Ride.Where(route, start, now, loop)
    local time = pathTime(route, start, now, loop)
    local piece = pieceAt(route, time)
    local x, y = positionAt(piece, time)
    if x then return x, y, piece.map end
end

-- Whether the boat has left this stop and hasn't teleported or reached the next one yet.
function Ride.HasLeft(route, stopIndex, start, now, loop)
    local progress = ns.Schedule.Progress(route, start, now, loop)
    if progress.docked or progress.from ~= stopIndex then return false end
    local left = start + route.stops[stopIndex].depart
    return pieceAt(route, pathTime(route, start, now, loop)) == pieceAt(route, pathTime(route, start, left, loop))
end

-- Mean distance from the boat if it was at `time` on its path at the last sample.
local function misfit(piece, samples, time, onDeck)
    local last, total = samples[#samples], 0
    for i = #samples, 1, -1 do
        local x, y = positionAt(piece, time - (last.time - samples[i].time))
        if not x then return end
        total = total + math.sqrt((x - samples[i].x) ^ 2 + (y - samples[i].y) ^ 2)
        if total > onDeck * #samples then return end
    end
    return total / #samples
end

-- The route, the server time its path started and your average speed, or nil if you aren't being
-- carried or more than one place fits.
function Ride:Match()
    local samples = self.samples
    if #samples < SAMPLES then return end
    local last = samples[#samples]
    local bestRoute, bestTime, bestMisfit
    local fits = {}
    for routeId, track in pairs(ns.TRACKS) do
        local onDeck = Ride.OnDeck(ns.ROUTES[routeId])
        for _, piece in ipairs(track) do
            if piece.map == last.map then
                for time = piece.from, piece.from + #piece.x, STEP do
                    local off = misfit(piece, samples, time, onDeck)
                    if off then
                        fits[#fits + 1] = { routeId = routeId, time = time }
                        if not bestMisfit or off < bestMisfit then
                            bestRoute, bestTime, bestMisfit = routeId, time, off
                        end
                    end
                end
            end
        end
    end
    for _, fit in ipairs(fits) do
        if fit.routeId ~= bestRoute or math.abs(fit.time - bestTime) > SAME_PLACE then return end
    end
    if not bestRoute then return end
    local yards = 0
    for i = 2, #samples do
        yards = yards + math.sqrt((samples[i].x - samples[i - 1].x) ^ 2 + (samples[i].y - samples[i - 1].y) ^ 2)
    end
    return bestRoute, last.time - bestTime, yards / (last.time - samples[1].time)
end
