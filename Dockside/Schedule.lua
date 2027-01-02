-- Countdown maths. No game calls: the current time is always passed in.
local _, ns = ...

local Schedule = {}
ns.Schedule = Schedule

-- `start` is the server time when the loop was at 0. Lua's % is never negative.
function Schedule.Status(route, stopIndex, start, now, loop)
    loop = loop or route.loop
    local stop = route.stops[stopIndex]
    local sinceArrival = (now - start - stop.arrive) % loop
    local wait = stop.depart - stop.arrive
    if sinceArrival < wait then
        return { docked = true, seconds = wait - sinceArrival }
    end
    return { docked = false, seconds = loop - sinceArrival }
end

-- Seconds until the boat next pulls in, a whole loop on if it's there now.
function Schedule.NextArrival(route, stopIndex, start, now, loop)
    loop = loop or route.loop
    return loop - (now - start - route.stops[stopIndex].arrive) % loop
end

-- Every boat's place on its path is the server's millisecond counter modulo its
-- loop. The counter is Unix time kept in 32 bits, so it starts again every 49.7 days.
local COUNTER_SECONDS = 2 ^ 32 / 1000

function Schedule.CounterStart(now)
    return math.floor(now / COUNTER_SECONDS) * COUNTER_SECONDS
end

function Schedule.ClockStart(route, now)
    return Schedule.CounterStart(now) + route.clockOffset
end

-- Top speed 30 yards a second, reached and lost at 1 yard a second each second.
local TOP_SPEED = 30

-- How much of a crossing lasting `total` seconds is done after `gone` seconds. The tram
-- runs at one speed.
local function sailed(route, gone, total)
    if route.kind == "tram" then return gone / total end
    local ramp = math.min(TOP_SPEED, total / 2)
    local length = ramp * (total - ramp)
    if gone < ramp then return gone * gone / 2 / length end
    if gone > total - ramp then return 1 - (total - gone) ^ 2 / 2 / length end
    return (ramp * ramp / 2 + ramp * (gone - ramp)) / length
end

-- The crossing the boat is on: the stops it's between and how far along it is.
-- At a dock, that's the next crossing, not yet begun.
function Schedule.Progress(route, start, now, loop)
    loop = loop or route.loop
    local time = (now - start) % loop
    for i, stop in ipairs(route.stops) do
        local nextIndex = i % #route.stops + 1
        if time >= stop.arrive and time < stop.depart then
            return { from = i, to = nextIndex, fraction = 0, docked = true }
        end
        local arrive = nextIndex == 1 and loop or route.stops[nextIndex].arrive
        if time >= stop.depart and time < arrive then
            return {
                from = i, to = nextIndex, docked = false,
                fraction = sailed(route, time - stop.depart, arrive - stop.depart),
            }
        end
    end
end

function Schedule.StartFrom(route, stopIndex, arrivedAt)
    return arrivedAt - route.stops[stopIndex].arrive
end

function Schedule.NextStop(route, stopIndex)
    return route.stops[stopIndex % #route.stops + 1]
end

function Schedule.Format(seconds)
    seconds = math.max(0, math.floor(seconds))
    return string.format("%d:%02d", math.floor(seconds / 60), seconds % 60)
end
