-- Decides when to answer other Dockside users who ask for boat times. No game calls.
local _, ns = ...

local Share = {}
Share.__index = Share
ns.Share = Share

local AGAIN_AFTER = 60    -- seconds before answering for the same boat over the same channel
local SOONEST, LATEST = 1, 4 -- seconds to wait, so everyone doesn't answer at once

function Share.New()
    return setmetatable({ waiting = {}, answered = {} }, Share)
end

local function key(channel, routeId)
    return channel .. ":" .. routeId
end

-- Someone wants to know about these boats.
function Share:Asked(channel, routeIds, now)
    for _, routeId in ipairs(routeIds) do
        local k = key(channel, routeId)
        local last = self.answered[k]
        if not self.waiting[k] and not (last and now - last < AGAIN_AFTER) then
            self.waiting[k] = {
                channel = channel, routeId = routeId,
                due = now + SOONEST + math.random() * (LATEST - SOONEST),
            }
        end
    end
end

-- Someone, maybe you, has told this channel about this boat.
function Share:Answered(channel, routeId, now)
    self.waiting[key(channel, routeId)] = nil
    self.answered[key(channel, routeId)] = now
end

-- The boats to answer about now, by channel.
function Share:Due(now)
    local due = {}
    for _, item in pairs(self.waiting) do
        if now >= item.due then
            due[item.channel] = due[item.channel] or {}
            table.insert(due[item.channel], item.routeId)
        end
    end
    for channel, routeIds in pairs(due) do
        table.sort(routeIds)
        for _, routeId in ipairs(routeIds) do self:Answered(channel, routeId, now) end
    end
    return due
end
