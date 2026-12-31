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

-- Every boat's place on its path is the server's millisecond counter modulo its
-- loop. The counter is Unix time kept in 32 bits, so it starts again every 49.7 days.
local COUNTER_SECONDS = 2 ^ 32 / 1000

function Schedule.CounterStart(now)
    return math.floor(now / COUNTER_SECONDS) * COUNTER_SECONDS
end

function Schedule.ClockStart(route, now)
    return Schedule.CounterStart(now) + route.clockOffset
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
