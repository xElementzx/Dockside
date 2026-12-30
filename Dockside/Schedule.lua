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
